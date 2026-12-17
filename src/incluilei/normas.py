"""Lista de normas do projeto e conferência das fontes oficiais.

Uso: uv run python -m incluilei.normas
"""

import re
import ssl
import sys
import time
import tomllib
from datetime import date
from pathlib import Path
from typing import Literal

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from incluilei.config import PASTA_DADOS

ARQUIVO_NORMAS = PASTA_DADOS / "normas.toml"
PASTA_ORIGINAIS = PASTA_DADOS / "originais"
PLANALTO = "https://www.planalto.gov.br/"
API_CONGRESSO = "https://normas.leg.br/api/public/normas"

# Identifica o projeto para quem administra o site.
CABECALHOS = {"User-Agent": "IncluiLei-rag/0.1 (+https://github.com/ClausMoreira/IncluiLei-rag)"}
PAUSA = 1.0
TENTATIVAS = 3

Tipo = Literal["constituicao", "lei", "lei-complementar", "decreto"]
Assunto = Literal[
    "regras-gerais",
    "autismo",
    "beneficios",
    "transporte",
    "impostos",
    "trabalho",
    "educacao-e-cultura",
    "atendimento-e-acessibilidade",
]
NOMES_DOS_TIPOS = {"lei": "Lei", "lei-complementar": "Lei Complementar", "decreto": "Decreto"}


class Alerta(BaseModel):
    """Decisão que muda a aplicação de alguns artigos sem alterar o texto publicado."""

    model_config = ConfigDict(extra="forbid")

    artigos: list[str] = Field(min_length=1)
    texto: str
    fonte: HttpUrl


class Norma(BaseModel):
    """Uma norma da lista. Campo desconhecido dá erro, para um erro de digitação não passar."""

    model_config = ConfigDict(extra="forbid")

    tipo: Tipo
    numero: str
    data: date
    nome: str
    assunto: Assunto
    url: str
    fonte: Literal["congresso", "pagina-salva"] = "congresso"
    artigos: list[str] = []
    sem_alteracoes_em: date | None = None
    valida_ate: date | None = None
    alertas: list[Alerta] = []

    @field_validator("url")
    @classmethod
    def exigir_link_oficial(cls, url: str) -> str:
        if not url.startswith(PLANALTO):
            raise ValueError(f"o link precisa ser de {PLANALTO}")
        return url

    @property
    def id(self) -> str:
        if self.tipo == "constituicao":
            return "constituicao-1988"
        return f"{self.tipo}-{self.numero.replace('.', '')}-{self.data.year}"

    @property
    def citacao(self) -> str:
        if self.tipo == "constituicao":
            return "Constituição Federal"
        return f"{NOMES_DOS_TIPOS[self.tipo]} nº {self.numero}/{self.data.year}"

    @property
    def urn(self) -> str:
        """Identificador oficial da norma, usado pelo portal do Congresso."""
        tipo = self.tipo.replace("-", ".")
        return f"urn:lex:br:federal:{tipo}:{self.data.isoformat()};{self.numero.replace('.', '')}"


def carregar_normas(arquivo: Path = ARQUIVO_NORMAS) -> list[Norma]:
    dados = tomllib.loads(arquivo.read_text(encoding="utf-8"))
    normas = [Norma(**item) for item in dados["norma"]]
    ids = [norma.id for norma in normas]
    repetidas = {i for i in ids if ids.count(i) > 1}
    if repetidas:
        raise ValueError(f"normas repetidas: {', '.join(sorted(repetidas))}")
    return normas


# ---------- Normas que vêm do portal do Congresso ----------


def buscar_ficha(cliente: httpx.Client, norma: Norma, espera: float = 3.0) -> dict:
    """Pede a ficha da norma ao Congresso. Tenta de novo se a conexão falhar."""
    parametros = {"urn": norma.urn, "tipo_documento": "maior-detalhe"}
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = cliente.get(API_CONGRESSO, params=parametros)
            resposta.raise_for_status()
            return resposta.json()
        except httpx.TransportError:
            if tentativa == TENTATIVAS:
                raise
            time.sleep(espera)
    raise AssertionError("o laço sempre devolve a ficha ou repassa o erro")


def versao_do_texto(ficha: dict) -> str | None:
    """Diz qual é o melhor texto que o portal oferece para a norma."""
    if ficha.get("hasPart"):
        return "por artigo"  # cada artigo traz o histórico de mudanças
    arquivos = ficha.get("encoding") or []
    arquivos = arquivos if isinstance(arquivos, list) else [arquivos]
    versoes = {a.get("version") for a in arquivos if "Traduzida" not in a.get("name", "")}
    if "Current" in versoes:
        return "compilada"
    return "original" if "Original" in versoes else None


def conferir_no_congresso(cliente: httpx.Client, norma: Norma) -> tuple[str, str | None]:
    """Devolve a versão encontrada e o problema, ou None no lugar dele se deu certo."""
    try:
        ficha = buscar_ficha(cliente, norma)
    except httpx.HTTPStatusError as erro:
        return "", f"o portal devolveu o erro {erro.response.status_code}"
    except httpx.HTTPError as erro:
        return "", f"não foi possível abrir ({type(erro).__name__}: {erro})"
    except ValueError:
        return "", "o portal não devolveu uma ficha em JSON"
    if ficha.get("legislationIdentifier") != norma.urn:
        return "", f"o portal devolveu outra norma: {ficha.get('legislationIdentifier')}"
    versao = versao_do_texto(ficha)
    if versao is None:
        return "", "o portal não tem o texto desta norma"
    if versao == "original" and norma.sem_alteracoes_em is None:
        return versao, "o portal só tem o texto original, que pode estar desatualizado"
    return versao, None


# ---------- Normas salvas pelo navegador ----------


def decodificar(conteudo: bytes) -> str:
    """O Planalto não informa a codificação, e muitas páginas antigas usam a do Windows."""
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("windows-1252", errors="replace")


def titulo_da_pagina(html: str) -> str:
    """Devolve a primeira norma citada na página, que é o título dela, como 'DECRETO 3.298'."""
    sopa = BeautifulSoup(html, "html.parser")
    for oculto in sopa(["title", "style", "script"]):
        oculto.decompose()
    texto = " ".join(sopa.get_text().split())
    # A norma vem em maiúsculas. O início da expressão evita achar "LEI" dentro de "BRASILEIRA".
    achado = re.search(
        r"(?<![A-ZÀ-Ú])(LEI COMPLEMENTAR|LEI|DECRETO)(?![A-ZÀ-Ú])\D{0,20}?(\d[\d.]*\d)", texto
    )
    return " ".join(achado.groups()) if achado else ""


def pagina_salva(norma: Norma, pasta: Path = PASTA_ORIGINAIS) -> Path | None:
    """Acha a página salva. O navegador pode usar .html ou .htm."""
    for extensao in (".html", ".htm"):
        caminho = pasta / f"{norma.id}{extensao}"
        if caminho.is_file():
            return caminho
    return None


def conferir_pagina_salva(norma: Norma, pasta: Path = PASTA_ORIGINAIS) -> str | None:
    """Confirma que o arquivo existe e é da norma certa. Devolve o problema, ou None."""
    caminho = pagina_salva(norma, pasta)
    if caminho is None:
        return "falta salvar a página"
    esperado = f"{NOMES_DOS_TIPOS[norma.tipo].upper()} {norma.numero}"
    encontrado = titulo_da_pagina(decodificar(caminho.read_bytes()))
    if encontrado != esperado:
        return f"esperávamos {esperado}, mas {caminho.name} é {encontrado or 'outra página'}"
    return None


# ---------- Relatório ----------


def avisos(norma: Norma, hoje: date) -> list[str]:
    """Reúne o que alguém precisa saber antes de confiar no texto da norma."""
    lista = [f"Arts. {', '.join(a.artigos)}: {a.texto}" for a in norma.alertas]
    if norma.valida_ate is not None:
        verbo = "Valeu" if norma.valida_ate < hoje else "Vale"
        lista.append(f"{verbo} até {norma.valida_ate:%d/%m/%Y}.")
    return lista


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    normas = carregar_normas()
    PASTA_ORIGINAIS.mkdir(exist_ok=True)
    problemas = 0
    faltam: list[Norma] = []
    # O contexto padrão usa os certificados do próprio sistema operacional.
    with httpx.Client(
        headers=CABECALHOS, timeout=60, verify=ssl.create_default_context()
    ) as cliente:
        for posicao, norma in enumerate(normas, start=1):
            if norma.fonte == "congresso":
                versao, problema = conferir_no_congresso(cliente, norma)
                origem = f"Congresso, {versao}"
                time.sleep(PAUSA)
            else:
                problema = conferir_pagina_salva(norma)
                origem = "Planalto, página salva"
                if pagina_salva(norma) is None:
                    faltam.append(norma)
            problemas += problema is not None
            situacao = "OK  " if problema is None else "ERRO"
            detalhe = origem if problema is None else problema
            print(f"{posicao:>2}/{len(normas)} {situacao} {norma.citacao} ({detalhe})", flush=True)

    print("\nAvisos:")
    for norma in normas:
        for aviso in avisos(norma, date.today()):
            print(f"- {norma.citacao}. {aviso}")
    if faltam:
        print("\nSalve pelo navegador em dados/originais/, como 'Página da Web, somente HTML':")
        for norma in faltam:
            print(f"- {norma.id}.html  {norma.url}")
    print(f"\n{len(normas) - problemas} de {len(normas)} normas conferidas.")
    return 1 if problemas else 0


if __name__ == "__main__":
    raise SystemExit(main())
