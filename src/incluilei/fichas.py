"""Monta as fichas por assunto e confere se a lei diz mesmo o que elas afirmam.

Uso: uv run python -m incluilei.fichas
     uv run python -m incluilei.fichas --revisei bpc passe-livre

As fichas são escritas em dados/fichas.toml. Cada regra traz trechos copiados da norma, e o
programa recusa a ficha se não achar o trecho. A revisão humana é o que libera o uso dela.
"""

import argparse
import re
import sys
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from incluilei.config import PASTA_DADOS
from incluilei.leitura import ROTULO
from incluilei.normas import Assunto
from incluilei.okf import PASTA_OKF, escrever_indice, foi_revisado, gravar, ler_arquivo, mostrar

ARQUIVO_FICHAS = PASTA_DADOS / "fichas.toml"
DECISAO = "decisão do STF"
ALERTA = "alerta do IncluiLei"  # o alerta é escrito por nós, não é texto oficial
# Um alerta pode valer só para um parágrafo: "> **Alerta do IncluiLei, sobre o § 1º.** ..."
SOBRE_PARAGRAFO = re.compile(r"^> \*\*Alerta do IncluiLei, sobre o (§ \d+º?)\.")
AUTOR = "claude/opus-5.5"  # quem escreveu os rascunhos

NUMEROS_POR_EXTENSO = {
    "um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "quatro": 4, "cinco": 5, "seis": 6,
    "sete": 7, "oito": 8, "nove": 9, "dez": 10, "doze": 12, "quinze": 15, "vinte": 20,
    "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70, "oitenta": 80,
    "noventa": 90, "cem": 100,
}  # fmt: skip


class ErroNaFicha(Exception):
    """A ficha afirma algo que a norma não sustenta."""


class Prova(BaseModel):
    model_config = ConfigDict(extra="forbid")

    norma: str
    artigo: str
    trecho: str = Field(min_length=10)


class Regra(BaseModel):
    model_config = ConfigDict(extra="forbid")

    texto: str
    provas: list[Prova] = Field(min_length=1)


class Ficha(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    titulo: str
    descricao: str
    assunto: Assunto
    perguntas: list[str] = Field(min_length=1)
    regra: list[Regra] = Field(min_length=1)
    fora: list[str] = Field(min_length=1)

    @property
    def citacao(self) -> str:
        return self.titulo


def carregar_fichas(arquivo: Path = ARQUIVO_FICHAS) -> list[Ficha]:
    dados = tomllib.loads(arquivo.read_text(encoding="utf-8"))
    return [Ficha(**item) for item in dados["ficha"]]


# ---------- Conferência ----------


@dataclass
class Citacao:
    """Onde o trecho foi achado."""

    norma: str
    artigo: str
    local: str  # como "Lei nº 8.742/1993, art. 20, § 3º"
    trecho: str
    e_decisao: bool
    contexto: str = ""  # começo do artigo ou do parágrafo, quando o trecho é um inciso


def artigos_da_norma(corpo: str, artigo: str) -> list[tuple[str, list[str]]]:
    """Acha o artigo pelo número. Um decreto com anexo pode ter dois com o mesmo número."""
    achados, secao = [], ""
    for parte in re.split(r"^(?=##)", corpo, flags=re.MULTILINE)[1:]:
        titulo, *paragrafos = [p for p in parte.split("\n\n") if p.strip()]
        if titulo.startswith("## "):
            secao = titulo
        elif re.fullmatch(rf"### Art\. {artigo}", titulo.replace("º", "").strip()):
            achados.append((secao, [p.strip() for p in paragrafos]))
    return achados


def descrever_local(paragrafos: list[str], posicao: int) -> str:
    """Diz em que parágrafo, inciso e alínea está o texto, como '§ 2º, inciso I, alínea b'."""
    if paragrafos[posicao].startswith("> **Alerta"):
        return ALERTA
    if paragrafos[posicao].startswith("> **"):
        return DECISAO
    paragrafo = inciso = alinea = ""
    for texto in paragrafos[: posicao + 1]:
        rotulo = ROTULO.match(texto)
        if rotulo is None:
            continue
        marca = rotulo[0].strip(" .-–—)")
        if marca.startswith("§") or marca.startswith("Parágrafo"):
            paragrafo, inciso, alinea = marca.replace("Parágrafo", "parágrafo"), "", ""
        elif marca.isupper():
            inciso, alinea = f"inciso {marca}", ""
        else:
            alinea = f"alínea {marca}"
    return ", ".join(parte for parte in (paragrafo, inciso, alinea) if parte)


def abertura(paragrafos: list[str], posicao: int) -> str:
    """Acha a frase que introduz um inciso ou uma alínea. Sem ela, o item não faz sentido."""
    rotulo = ROTULO.match(paragrafos[posicao])
    if rotulo is None or rotulo[0].startswith(("§", "Par")):
        return ""
    for texto in reversed(paragrafos[:posicao]):
        anterior = ROTULO.match(texto)
        if (anterior is None or anterior[0].startswith(("§", "Par"))) and ":" in texto:
            return texto[: texto.rindex(":") + 1]
    return ""


def localizar(prova: Prova, pasta: Path) -> Citacao:
    """Acha o trecho na norma. Ele precisa estar lá, igual, e em um lugar só."""
    arquivo = pasta / f"{prova.norma}.md"
    if not arquivo.is_file():
        raise ErroNaFicha(f"a norma {prova.norma} não existe na base")
    cabecalho, corpo = ler_arquivo(arquivo)
    achados = [
        (secao, paragrafos, posicao)
        for secao, paragrafos in artigos_da_norma(corpo, prova.artigo)
        for posicao, paragrafo in enumerate(paragrafos)
        if prova.trecho in paragrafo
    ]
    if len(achados) != 1:
        raise ErroNaFicha(
            f"achamos {len(achados)} vezes em {prova.norma}, art. {prova.artigo}: "
            f"'{prova.trecho[:60]}'"
        )
    secao, paragrafos, posicao = achados[0]
    local = descrever_local(paragrafos, posicao)
    numero = re.sub(r"^(\d)(?=\D|$)", r"\1º", prova.artigo)  # "2-A" vira "2º-A"
    anexo = "anexo, " if secao.startswith("## ANEXO") else ""
    partes = [cabecalho["x-incluilei-citacao"], f"{anexo}art. {numero}", local]
    return Citacao(
        norma=prova.norma,
        artigo=prova.artigo,
        local=", ".join(parte for parte in partes if parte),
        trecho=prova.trecho,
        e_decisao=local in (DECISAO, ALERTA),
        contexto=abertura(paragrafos, posicao),
    )


def numeros(texto: str) -> set[str]:
    """Reúne os números de um texto, em algarismos ou por extenso."""
    algarismos = {n.strip(".,").removesuffix(",00") for n in re.findall(r"\d[\d.,]*", texto)}
    palavras = re.findall(r"\w+", texto.lower())
    soma, por_extenso = 0, set()
    for palavra, seguinte in zip(palavras, [*palavras[1:], ""], strict=True):
        if palavra in NUMEROS_POR_EXTENSO:
            soma += NUMEROS_POR_EXTENSO[palavra]
            por_extenso.add(str(soma))
        elif palavra != "e" or seguinte not in NUMEROS_POR_EXTENSO:
            soma = 0
    return algarismos | por_extenso


def conferir_numeros(regra: Regra, vigencias: Iterable[str] = ()) -> None:
    """Prazo, idade ou porcentagem que não está na lei é o erro mais grave de uma ficha.

    A data em que a norma começa a valer também conta como prova, porque vem do cabeçalho dela.
    """
    na_lei = numeros(" ".join(prova.trecho for prova in regra.provas))
    na_lei |= {numero for data in vigencias for numero in data.split("/")}
    algarismos = {n.strip(".,").removesuffix(",00") for n in re.findall(r"\d[\d.,]*", regra.texto)}
    if sem_prova := algarismos - na_lei:
        raise ErroNaFicha(
            f"número sem prova ({', '.join(sorted(sem_prova))}): '{regra.texto[:60]}'"
        )


def vigencia(cabecalho: dict) -> str:
    """Devolve a data em que a norma começa a valer, se ela foi publicada antes disso."""
    data = cabecalho.get("x-incluilei-vigora-desde")
    return f"{date.fromisoformat(data):%d/%m/%Y}" if data else ""


def conferir_vigencias(ficha: Ficha, normas: dict[str, dict]) -> None:
    """Se a norma começa a valer depois de publicada, a ficha precisa dizer a data."""
    for norma, cabecalho in normas.items():
        data = vigencia(cabecalho)
        textos = [r.texto for r in ficha.regra if any(p.norma == norma for p in r.provas)]
        if data and not any(data in texto for texto in textos):
            raise ErroNaFicha(
                f"falta dizer que a {cabecalho['x-incluilei-citacao']} vale a partir de {data}"
            )


def alcanca(aviso: str, citacao: Citacao) -> bool:
    """Um alerta sobre o § 1º não interessa a quem cita só o começo do artigo."""
    achado = SOBRE_PARAGRAFO.match(aviso)
    return achado is None or achado[1] in citacao.local.split(", ")


def conferir_decisoes(citacoes: list[Citacao], pasta: Path) -> None:
    """Se um artigo citado tem decisão do STF ou alerta, a ficha precisa citar isso também.

    Uma norma pode ter mais de um aviso, então conferimos artigo por artigo.
    """
    for citacao in citacoes:
        citadas = [c.trecho for c in citacoes if c.e_decisao and c.norma == citacao.norma]
        corpo = ler_arquivo(pasta / f"{citacao.norma}.md")[1]
        for _, paragrafos in artigos_da_norma(corpo, citacao.artigo):
            decisoes = [p for p in paragrafos if p.startswith("> **") and alcanca(p, citacao)]
            if decisoes and not any(trecho in d for trecho in citadas for d in decisoes):
                raise ErroNaFicha(f"falta citar a decisão do STF ou o alerta sobre {citacao.local}")


# ---------- Montagem ----------


def montar(ficha: Ficha, pasta: Path) -> tuple[dict, str]:
    """Devolve o cabeçalho e o corpo da ficha, com uma nota de rodapé para cada prova."""
    citacoes: list[Citacao] = []
    regras = []
    normas: dict[str, dict] = {}
    for regra in ficha.regra:
        novas = [localizar(prova, pasta) for prova in regra.provas]
        marcas = [f"[^f{len(citacoes) + n}]" for n in range(1, len(novas) + 1)]
        regras.append(f"- {regra.texto} {''.join(marcas)}")
        citacoes += novas
        normas |= {c.norma: ler_arquivo(pasta / f"{c.norma}.md")[0] for c in novas}
        conferir_numeros(regra, [vigencia(normas[c.norma]) for c in novas])
    conferir_decisoes(citacoes, pasta)
    conferir_vigencias(ficha, normas)

    cabecalho = {
        "type": "Ficha",
        "title": ficha.titulo,
        "description": ficha.descricao,
        "tags": [ficha.assunto],
        # A ficha envelhece junto com a primeira norma que ela cita.
        "stale_after": min(norma["stale_after"] for norma in normas.values()),
        "sources": [
            {"id": f"f{n}", "resource": f"/normas/{c.norma}.md", "title": c.local}
            for n, c in enumerate(citacoes, start=1)
        ],
        "x-incluilei-perguntas": ficha.perguntas,
    }
    notas = []
    for n, c in enumerate(citacoes, start=1):
        comeco = f"{c.contexto} (...) " if c.contexto and c.trecho not in c.contexto else ""
        notas.append(f'[^f{n}]: [{c.local}](../normas/{c.norma}.md): "{comeco}{c.trecho}"')
    blocos = [
        f"# {ficha.titulo}",
        ficha.descricao,
        "## Perguntas que esta ficha responde",
        "\n".join(f"- {pergunta}" for pergunta in ficha.perguntas),
        "## Regras",
        "\n".join(regras),
        "## O que esta ficha não responde",
        "\n".join(f"- {item}" for item in ficha.fora),
        "## Trechos da lei",
        "\n".join(notas),
    ]
    return cabecalho, "\n\n".join(blocos) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    fichas = carregar_fichas()
    argumentos = argparse.ArgumentParser(description="Monta e confere as fichas por assunto.")
    argumentos.add_argument(
        "--revisei",
        nargs="+",
        default=[],
        metavar="FICHA",
        choices=[ficha.id for ficha in fichas],
        help="registra que você leu estas fichas e concorda com cada regra",
    )
    revisadas = argumentos.parse_args().revisei
    pasta = PASTA_OKF / "fichas"
    pasta.mkdir(parents=True, exist_ok=True)

    def montar_e_descrever(ficha: Ficha) -> tuple[str, str]:
        destino = pasta / f"{ficha.id}.md"
        cabecalho, corpo = montar(ficha, PASTA_OKF / "normas")
        situacao = gravar(destino, cabecalho, corpo, AUTOR, ficha.id in revisadas)
        estado = "revisada" if foi_revisado(destino) else "falta revisar"
        return situacao, f"{len(ficha.regra)} regras, {estado}: {ficha.id}"

    falhas = mostrar(fichas, montar_e_descrever, ErroNaFicha)
    escrever_indice()
    prontas = sum(
        destino.is_file() and foi_revisado(destino)
        for destino in (pasta / f"{ficha.id}.md" for ficha in fichas)
    )
    print(f"\n{len(fichas) - falhas} de {len(fichas)} fichas conferidas com a lei.")
    print(f"{prontas} revisadas por uma pessoa. Só elas vão entrar na busca.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
