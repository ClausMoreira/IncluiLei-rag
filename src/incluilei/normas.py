"""Lista de normas do projeto: o que entra na base, de onde vem e o que exige cuidado."""

import tomllib
from datetime import date, timedelta
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from incluilei.config import PASTA_DADOS

ARQUIVO_NORMAS = PASTA_DADOS / "normas.toml"
PLANALTO = "https://www.planalto.gov.br/"
VALIDADE_DA_CONFERENCIA = timedelta(days=90)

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
    """Aviso que muda a leitura de alguns artigos sem alterar o texto publicado.

    Pode ser uma decisão da Justiça, uma instrução do governo ou uma lei mais nova.
    """

    model_config = ConfigDict(extra="forbid")

    artigos: list[str] = Field(min_length=1)
    parte: str = ""  # como "ANEXO", quando a norma tem dois artigos com o mesmo número
    paragrafo: str = Field(default="", pattern=r"^(§ \d+º?)?$")  # quando só vale para um parágrafo
    texto: str
    fonte: HttpUrl


class Correcao(BaseModel):
    """Erro de digitação da fonte, corrigido às claras: o que mudamos, por quê e com base em quê."""

    model_config = ConfigDict(extra="forbid")

    artigo: str
    de: str
    para: str
    motivo: str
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
    conferida_em: date | None = None
    artigos: list[str] = []
    vigora_desde: date | None = None
    valida_ate: date | None = None
    alertas: list[Alerta] = []
    correcoes: list[Correcao] = []

    @field_validator("url")
    @classmethod
    def exigir_link_oficial(cls, url: str) -> str:
        if not url.startswith(PLANALTO):
            raise ValueError(f"o link precisa ser de {PLANALTO}")
        return url

    @model_validator(mode="after")
    def exigir_conferencia(self) -> Self:
        if self.fonte == "congresso" and self.conferida_em is None:
            raise ValueError("compare o texto do Congresso com o Planalto e preencha conferida_em")
        return self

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
    def titulo(self) -> str:
        """Como a norma aparece no título da página oficial, por exemplo 'LEI 13.146'."""
        if self.tipo == "constituicao":
            return "CONSTITUIÇÃO"
        return f"{NOMES_DOS_TIPOS[self.tipo].upper()} {self.numero}"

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


def avisos(norma: Norma, hoje: date) -> list[str]:
    """Reúne o que alguém precisa saber antes de confiar no texto da norma."""
    lista = [f"Arts. {', '.join(a.artigos)}: {a.texto}" for a in norma.alertas]
    if norma.vigora_desde and hoje < norma.vigora_desde:
        lista.append(f"Só vale a partir de {norma.vigora_desde:%d/%m/%Y}.")
    if norma.valida_ate is not None:
        verbo = "Valeu" if norma.valida_ate < hoje else "Vale"
        lista.append(f"{verbo} até {norma.valida_ate:%d/%m/%Y}.")
    if norma.conferida_em and hoje - norma.conferida_em > VALIDADE_DA_CONFERENCIA:
        lista.append(f"Comparada com o Planalto em {norma.conferida_em:%d/%m/%Y}. Compare de novo.")
    return lista
