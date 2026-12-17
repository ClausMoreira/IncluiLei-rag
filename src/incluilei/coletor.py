"""Coleta o texto oficial das normas e registra de onde veio e quando.

Uso: uv run python -m incluilei.coletor

Os textos ficam em dados/originais/, do jeito que a fonte entregou. O registro da coleta fica em
dados/coleta.json, com uma impressão digital (sha256) de cada texto. Se ela mudar na coleta
seguinte, é porque a fonte mudou.
"""

import hashlib
import json
import re
import ssl
import sys
import time
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel

from incluilei.config import PASTA_DADOS
from incluilei.normas import Norma, avisos, carregar_normas

PASTA_ORIGINAIS = PASTA_DADOS / "originais"
ARQUIVO_REGISTRO = PASTA_DADOS / "coleta.json"
API_CONGRESSO = "https://normas.leg.br/api/public/normas"

# Identifica o projeto para quem administra o site.
CABECALHOS = {"User-Agent": "IncluiLei-rag/0.1 (+https://github.com/ClausMoreira/IncluiLei-rag)"}
PAUSA = 1.0
TENTATIVAS = 3


class ErroDeColeta(Exception):
    """O texto não pôde ser obtido ou não é o que esperávamos."""


class Texto(BaseModel):
    """O texto de uma norma como a fonte entregou."""

    conteudo: bytes
    extensao: str
    origem: str
    endereco: str
    impressao: str


class Registro(BaseModel):
    """De onde veio cada texto. É o que vai para o GitHub no lugar dos arquivos."""

    citacao: str
    origem: str
    endereco: str
    arquivo: str
    obtido_em: datetime
    sha256: str


class Coleta(BaseModel):
    ultima_completa: datetime | None = None
    normas: dict[str, Registro] = {}


# ---------- Leitura e conferência ----------


def decodificar(conteudo: bytes) -> str:
    """O Planalto não informa a codificação, e muitas páginas antigas usam a do Windows."""
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("windows-1252", errors="replace")


def texto_visivel(html: str) -> str:
    sopa = BeautifulSoup(html, "html.parser")
    for oculto in sopa(["title", "style", "script"]):
        oculto.decompose()
    texto = " ".join(sopa.get_text().split())
    # Alguns textos do Congresso começam com um código interno, como ###LEI-008899-290694@@@.
    return re.sub(r"###.*?@@@", "", texto)


def titulo_da_pagina(texto: str) -> str:
    """Devolve a primeira norma citada, que é o título da página, como 'DECRETO 3.298'."""
    # A norma vem em maiúsculas. O início da expressão evita achar "LEI" dentro de "BRASILEIRA".
    achado = re.search(
        r"(?<![A-ZÀ-Ú])(LEI COMPLEMENTAR|LEI|DECRETO)(?![A-ZÀ-Ú])\D{0,20}?(\d[\d.]*\d)", texto
    )
    return " ".join(achado.groups()) if achado else ""


def conferir_pagina(norma: Norma, html: str) -> None:
    """Confirma que a página é da norma certa e tem todos os artigos que vamos usar."""
    texto = texto_visivel(html)
    encontrado = titulo_da_pagina(texto)
    if encontrado != norma.titulo:
        raise ErroDeColeta(f"esperávamos {norma.titulo}, mas veio {encontrado or 'outra página'}")
    # Os parágrafos podem vir grudados, como em "1991Art. 93". Por isso só barramos letras antes.
    inicio, fim = r"(?<![A-Za-zÀ-ú])Art\.\s*", r"(?:\s?[º°o])?(?![\w-])"
    exigir_artigos(norma, lambda artigo: re.search(inicio + artigo + fim, texto))


def exigir_artigos(norma: Norma, existe: Callable[[str], object]) -> None:
    ausentes = [artigo for artigo in norma.artigos if not existe(artigo)]
    if ausentes:
        raise ErroDeColeta(f"faltam no texto os arts. {', '.join(ausentes)}")


# ---------- Portal do Congresso ----------


def baixar(
    cliente: httpx.Client, url: str, parametros: dict | None = None, espera: float = 3.0
) -> httpx.Response:
    """Baixa um endereço. Tenta de novo se a conexão falhar."""
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = cliente.get(url, params=parametros)
            resposta.raise_for_status()
            return resposta
        except httpx.HTTPStatusError as erro:
            raise ErroDeColeta(f"o portal devolveu o erro {erro.response.status_code}") from erro
        except httpx.TransportError as erro:
            if tentativa == TENTATIVAS:
                raise ErroDeColeta(f"sem conexão ({type(erro).__name__}: {erro})") from erro
            time.sleep(espera)
    raise AssertionError("o laço sempre devolve uma resposta ou um erro")


def como_lista(valor) -> list:
    """O portal manda um item sozinho quando só existe um, e uma lista quando há vários."""
    if valor is None:
        return []
    return valor if isinstance(valor, list) else [valor]


def artigos_da_arvore(no: dict) -> set[str]:
    """Reúne os números dos artigos de um texto que vem separado por artigo."""
    achado = re.search(r"!art(\d+)$", no.get("legislationIdentifier", ""))
    artigos = {achado[1]} if achado else set()
    for parte in como_lista(no.get("hasPart")):
        artigos |= artigos_da_arvore(parte)
    return artigos


def endereco_do_texto(ficha: dict) -> tuple[str, str]:
    """Escolhe o texto compilado, se existir, ou o original. Devolve a versão e o endereço."""
    arquivos = [a for a in como_lista(ficha.get("encoding")) if "Traduzida" not in a["name"]]
    for versao, nome in (("Current", "compilado"), ("Original", "original")):
        for arquivo in arquivos:
            if arquivo.get("version") == versao:
                # O endereço que o portal informa dá erro 404. O que funciona tem "public".
                return nome, arquivo["contentUrl"].replace("/api/binario/", "/api/public/binario/")
    raise ErroDeColeta("o portal não tem o texto desta norma")


def coletar_do_congresso(cliente: httpx.Client, norma: Norma) -> Texto:
    parametros = {"urn": norma.urn, "tipo_documento": "maior-detalhe"}
    resposta = baixar(cliente, API_CONGRESSO, parametros)
    try:
        ficha = resposta.json()
    except ValueError as erro:
        raise ErroDeColeta("o portal não devolveu uma ficha em JSON") from erro
    if ficha.get("legislationIdentifier") != norma.urn:
        raise ErroDeColeta(f"o portal devolveu {ficha.get('legislationIdentifier')}")

    if ficha.get("hasPart"):
        exigir_artigos(norma, artigos_da_arvore(ficha).__contains__)
        # A ficha traz a data do dia, então a impressão digital usa só a parte dos artigos.
        artigos = json.dumps(ficha["hasPart"], sort_keys=True, ensure_ascii=False).encode()
        return Texto(
            conteudo=resposta.content,
            extensao=".json",
            origem="Congresso, por artigo",
            endereco=str(resposta.url),
            impressao=hashlib.sha256(artigos).hexdigest(),
        )

    versao, endereco = endereco_do_texto(ficha)
    conteudo = baixar(cliente, endereco).content
    conferir_pagina(norma, decodificar(conteudo))
    return Texto(
        conteudo=conteudo,
        extensao=".html",
        origem=f"Congresso, {versao}",
        endereco=endereco,
        impressao=hashlib.sha256(conteudo).hexdigest(),
    )


# ---------- Páginas salvas pelo navegador ----------


def organizar_paginas(normas: list[Norma], pasta: Path) -> list[str]:
    """Reconhece as páginas salvas pelo título e dá a elas o nome que o projeto usa.

    O navegador sugere nomes como L13146.html. Devolve os arquivos que não reconheceu.
    """
    esperadas = {norma.titulo: norma.id for norma in normas if norma.fonte == "pagina-salva"}
    nomes_do_projeto = {norma.id for norma in normas}
    estranhos = []
    for arquivo in sorted(pasta.glob("*.htm*")):
        if arquivo.stem in nomes_do_projeto and arquivo.suffix == ".html":
            continue
        titulo = titulo_da_pagina(texto_visivel(decodificar(arquivo.read_bytes())))
        destino = pasta / f"{esperadas.get(titulo)}.html"
        if titulo in esperadas and not destino.exists():
            arquivo.rename(destino)
            print(f"Renomeado: {arquivo.name} -> {destino.name}")
        else:
            estranhos.append(arquivo.name)
    return estranhos


def ler_pagina_salva(norma: Norma, pasta: Path) -> Texto:
    arquivo = pasta / f"{norma.id}.html"
    if not arquivo.is_file():
        raise ErroDeColeta("falta salvar a página")
    conteudo = arquivo.read_bytes()
    conferir_pagina(norma, decodificar(conteudo))
    return Texto(
        conteudo=conteudo,
        extensao=".html",
        origem="Planalto, página salva",
        endereco=norma.url,
        impressao=hashlib.sha256(conteudo).hexdigest(),
    )


# ---------- Coleta ----------


def carregar_coleta(arquivo: Path) -> Coleta:
    if not arquivo.is_file():
        return Coleta()
    return Coleta.model_validate_json(arquivo.read_text(encoding="utf-8"))


def salvar_coleta(coleta: Coleta, arquivo: Path) -> None:
    arquivo.write_text(coleta.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")


def guardar(norma: Norma, texto: Texto, coleta: Coleta, pasta: Path) -> str:
    """Grava o texto e atualiza o registro. Devolve NOVA, IGUAL ou MUDOU."""
    arquivo = pasta / f"{norma.id}{texto.extensao}"
    anterior = coleta.normas.get(norma.id)
    if norma.fonte == "pagina-salva":
        obtido_em = datetime.fromtimestamp(arquivo.stat().st_mtime)
    else:
        arquivo.write_bytes(texto.conteudo)
        obtido_em = datetime.now()
    if anterior and anterior.sha256 == texto.impressao:
        return "IGUAL"
    coleta.normas[norma.id] = Registro(
        citacao=norma.citacao,
        origem=texto.origem,
        endereco=texto.endereco,
        arquivo=arquivo.name,
        obtido_em=obtido_em.astimezone().replace(microsecond=0),
        sha256=texto.impressao,
    )
    return "MUDOU" if anterior else "NOVA"


def coletar(
    cliente: httpx.Client, normas: list[Norma], coleta: Coleta, pasta: Path, pausa: float = PAUSA
) -> list[Norma]:
    """Coleta todas as normas. Uma falha não apaga o que já tínhamos. Devolve as que falharam."""
    falhas = []
    for posicao, norma in enumerate(normas, start=1):
        try:
            if norma.fonte == "congresso":
                texto = coletar_do_congresso(cliente, norma)
                time.sleep(pausa)
            else:
                texto = ler_pagina_salva(norma, pasta)
            situacao, detalhe = guardar(norma, texto, coleta, pasta), texto.origem
        except ErroDeColeta as erro:
            falhas.append(norma)
            situacao, detalhe = "ERRO", str(erro)
        print(f"{posicao:>2}/{len(normas)} {situacao:<5} {norma.citacao} ({detalhe})", flush=True)
    return falhas


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    normas = carregar_normas()
    coleta = carregar_coleta(ARQUIVO_REGISTRO)
    PASTA_ORIGINAIS.mkdir(exist_ok=True)
    estranhos = organizar_paginas(normas, PASTA_ORIGINAIS)

    # O contexto padrão usa os certificados do próprio sistema operacional.
    with httpx.Client(
        headers=CABECALHOS, timeout=60, verify=ssl.create_default_context()
    ) as cliente:
        falhas = coletar(cliente, normas, coleta, PASTA_ORIGINAIS)
    if not falhas:
        coleta.ultima_completa = datetime.now().astimezone().replace(microsecond=0)
    salvar_coleta(coleta, ARQUIVO_REGISTRO)

    print("\nAvisos:")
    for norma in normas:
        for aviso in avisos(norma, date.today()):
            print(f"- {norma.citacao}. {aviso}")
    faltam = [n for n in falhas if n.fonte == "pagina-salva"]
    if faltam:
        print("\nAbra no navegador, aperte Ctrl+S e salve em dados/originais/ como")
        print("'Página da Web, somente HTML'. Pode manter o nome que o navegador sugerir:")
        for norma in faltam:
            print(f"- {norma.citacao}: {norma.url}")
    if estranhos:
        print(f"\nArquivos que não reconhecemos em dados/originais/: {', '.join(estranhos)}")
    print(f"\n{len(normas) - len(falhas)} de {len(normas)} normas coletadas.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
