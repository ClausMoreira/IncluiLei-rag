"""Organiza o texto de uma norma em trechos: cada artigo com o seu conteúdo e a sua posição."""

import json
import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass, field

from selectolax.lexbor import LexborHTMLParser

from incluilei.leitura import ROTULO, limpar

ARTIGO = re.compile(r"^Art(?:igo|\.)\s*(\d[\d.]*)\s*([º°]?)(-[A-Z]+)?\s*[.–-]?\s*")
DIVISAO = re.compile(
    r"^(LIVRO|TÍTULO|CAPÍTULO|SEÇÃO|SUBSEÇÃO)\s+([IVXLC]+(?:-[A-Z])?|ÚNIC[AO])\b", re.IGNORECASE
)
NIVEIS = ["LIVRO", "TÍTULO", "CAPÍTULO", "SEÇÃO", "SUBSEÇÃO"]
DIVISOES_DA_FICHA = {"parte", "livro", "titulo", "capitulo", "secao", "subsecao"}
# Textos que vêm junto com a norma e recomeçam a numeração dos artigos.
PARTE = re.compile(r"^(ANEXO|CONVENÇÃO SOBRE|PROTOCOLO FACULTATIVO|REGULAMENTO D[AOE])\b")
ASSINATURA = re.compile(r"^((Brasília|Senado Federal|Congresso Nacional), |EM FÉ DO QUE)")
PRODUCAO_DE_EFEITOS = re.compile(r"^\(?Produção de efeitos?\)?$")  # link da página, não é texto
LINKS_DO_TOPO = re.compile(
    r"^\(?(Mensagem de [Vv]eto|Vigência|Texto compilado|Regulamento$|Vide|Produção de efeitos?$)"
)


class ErroDeEstrutura(Exception):
    """O texto não tem a forma que esperávamos."""


@dataclass
class Trecho:
    """Um artigo, ou um texto sem artigos, como um preâmbulo ou um anexo."""

    titulo: str
    artigo: str = ""
    posicao: list[str] = field(default_factory=list)
    paragrafos: list[str] = field(default_factory=list)
    decisoes: list[str] = field(default_factory=list)


@dataclass
class TextoDaNorma:
    ementa: str
    trechos: list[Trecho]
    fora: list[str] = field(default_factory=list)  # cabeçalho, assinaturas e links da página


def numero_do_artigo(linha: str) -> tuple[str, str, str] | None:
    """Separa 'Art. 2º-A. É instituído...' em '2-A', 'Art. 2º-A' e 'É instituído...'."""
    achado = ARTIGO.match(linha)
    if achado is None:
        return None
    numero = achado[1].strip(".")
    sufixo = achado[3] or ""
    palavra = "Artigo" if linha.startswith("Artigo") else "Art."
    # Pela regra da redação legal, até o nono artigo o número é ordinal.
    ordinal = "º" if palavra == "Art." and numero.isdigit() and int(numero) < 10 else ""
    return numero + sufixo, f"{palavra} {numero}{ordinal}{sufixo}", linha[achado.end() :]


# ---------- Páginas ----------


def estruturar_paragrafos(paragrafos: list[str]) -> TextoDaNorma:
    """Monta os trechos a partir dos parágrafos de uma página."""
    inicio = next(
        (i for i, p in enumerate(paragrafos) if DIVISAO.match(p) or numero_do_artigo(p)), None
    )
    if inicio is None:
        raise ErroDeEstrutura("nenhum artigo encontrado")
    cabecalho = paragrafos[:inicio]
    norma = TextoDaNorma(ementa=achar_ementa(cabecalho), trechos=[], fora=cabecalho)
    montador = _Montador(norma)
    for paragrafo in paragrafos[inicio:]:
        montador.receber(paragrafo)
    return norma


def achar_ementa(cabecalho: list[str]) -> str:
    """A ementa é o resumo oficial, logo depois do título da norma."""
    titulo = next((i for i, p in enumerate(cabecalho) if re.match(r"(LEI|DECRETO)\b", p)), -1)
    for paragrafo in cabecalho[titulo + 1 :]:
        if not LINKS_DO_TOPO.match(paragrafo):
            return paragrafo
    raise ErroDeEstrutura("ementa não encontrada")


class _Montador:
    def __init__(self, norma: TextoDaNorma) -> None:
        self.norma = norma
        self.parte = ""
        self.divisoes: dict[int, str] = {}
        self.nomeando: int | None = None  # nível da divisão que espera o nome (-1: parte)
        self.assinatura = False
        self.aspas = 0
        self.ultimo = 0  # último número de artigo nesta parte

    def receber(self, linha: str) -> None:
        if self.assinatura and not PARTE.match(linha):
            self.norma.fora.append(linha)
        elif self.esta_citando(linha):
            self.acrescentar(f"> {linha}")
        elif ASSINATURA.match(linha):
            self.assinatura = True
            self.norma.fora.append(linha)
        elif self.assinatura:
            self.abrir_parte(linha)
        elif divisao := DIVISAO.match(linha):
            self.abrir_divisao(divisao[1].upper(), linha)
        elif artigo := numero_do_artigo(linha):
            self.abrir_artigo(*artigo)
        elif self.nomeando is not None and not ROTULO.match(linha):
            self.nomear(linha)
        else:
            self.acrescentar(linha)

    def esta_citando(self, linha: str) -> bool:
        """Leis que alteram outras trazem artigos alheios entre aspas. Eles não são desta norma."""
        artigo = numero_do_artigo(linha)
        if self.aspas and artigo and artigo[0] == str(self.ultimo + 1):
            self.aspas = 0  # a sequência continuou: as aspas não foram fechadas na página
        citando = self.aspas > 0 or linha.startswith(("“", '"'))
        if citando:
            # Algumas páginas usam aspas retas, que não dizem se abrem ou fecham.
            curvas = re.sub(r'^"', "“", linha)
            curvas = re.sub(r'"(?=\s*\(NR\)|$)', "”", curvas)
            self.aspas = max(0, self.aspas + curvas.count("“") - curvas.count("”"))
        return citando

    def abrir_parte(self, linha: str) -> None:
        self.assinatura = False
        self.parte, self.divisoes, self.nomeando, self.ultimo = linha, {}, -1, 0

    def abrir_divisao(self, tipo: str, linha: str) -> None:
        nivel = NIVEIS.index(tipo)
        self.divisoes = {n: nome for n, nome in self.divisoes.items() if n < nivel}
        self.divisoes[nivel] = linha
        self.nomeando = nivel

    def nomear(self, linha: str) -> None:
        """O nome de um capítulo vem na linha de baixo, às vezes em mais de uma."""
        # Nota de alteração do capítulo ou link para o artigo que diz quando ele começa a valer.
        if linha.startswith("(") or PRODUCAO_DE_EFEITOS.match(linha):
            self.norma.fora.append(linha)
        elif self.nomeando == -1 and self.parte.startswith("ANEXO"):
            self.parte += f" {linha}"
        elif self.nomeando == -1 and linha.isupper():
            self.parte += f" {linha}"
        elif self.nomeando == -1:
            self.nomeando = None
            self.acrescentar(linha)
        else:
            self.divisoes[self.nomeando] += f" {linha}"

    def posicao(self) -> list[str]:
        divisoes = [self.divisoes[nivel] for nivel in sorted(self.divisoes)]
        return [self.parte, *divisoes] if self.parte else divisoes

    def abrir_artigo(self, numero: str, titulo: str, texto: str) -> None:
        self.nomeando = None
        self.ultimo = int(re.match(r"\d+", numero.replace(".", ""))[0])
        paragrafos = [texto] if texto else []
        self.norma.trechos.append(Trecho(titulo, numero, self.posicao(), paragrafos))

    def acrescentar(self, linha: str) -> None:
        trechos, posicao = self.norma.trechos, self.posicao()
        self.nomeando = None
        if not trechos or (self.ultimo == 0 and trechos[-1].posicao != posicao):
            titulo = linha if linha == "Preâmbulo" else "Texto"
            trechos.append(Trecho(titulo, posicao=posicao))
            if titulo == linha:
                return
        trecho = trechos[-1]
        if trecho.titulo.startswith("Artigo") and self.e_nome_de_artigo(trecho, linha):
            trecho.titulo += f" {linha}" if ":" in trecho.titulo else f": {linha}"
            return
        trecho.paragrafos.append(linha)

    @staticmethod
    def e_nome_de_artigo(trecho: Trecho, linha: str) -> bool:
        """Na Convenção, o nome do artigo vem na linha de baixo, como em 'Artigo 24 / Educação'."""
        if trecho.paragrafos or ROTULO.match(linha) or re.search(r"[.;:]$", linha):
            return False
        return ":" not in trecho.titulo or trecho.titulo.endswith(",")


# ---------- Textos por artigo do portal do Congresso ----------


def como_lista(valor) -> list:
    """O portal manda um item sozinho quando só existe um, e uma lista quando há vários."""
    if valor is None:
        return []
    return valor if isinstance(valor, list) else [valor]


def estruturar_ficha(conteudo: bytes) -> TextoDaNorma:
    """Monta os trechos a partir da ficha, usando a versão em vigor de cada dispositivo."""
    ficha = json.loads(conteudo)
    norma = TextoDaNorma(ementa=sem_marcacao(ficha.get("abstract", "")), trechos=[])
    percorrer_divisoes(ficha["hasPart"], [], norma)
    if not norma.trechos:
        raise ErroDeEstrutura("nenhum artigo encontrado")
    return norma


def tipo_do_no(no: dict) -> str:
    """O tipo vem como endereço ('...dispositivo:artigo') ou como nome ('Artigo')."""
    tipo = no.get("legislationType") or ""
    if isinstance(tipo, dict):
        tipo = tipo.get("@id", "").rsplit(":", 1)[-1]
    sem_acento = unicodedata.normalize("NFD", tipo).encode("ascii", "ignore").decode()
    return sem_acento.lower()


def percorrer_divisoes(nos, posicao: list[str], norma: TextoDaNorma) -> None:
    for no in como_lista(nos):
        tipo, versao = tipo_do_no(no), versao_em_vigor(no)
        if tipo == "artigo" and versao:
            numero, titulo, _ = numero_do_artigo(versao["name"])
            trecho = Trecho(titulo, numero, posicao)
            for parte in dispositivos(no.get("hasPart")):
                adicionar_dispositivo(trecho, parte)
            norma.trechos.append(trecho)
        else:
            nome = rotulo_e_texto(versao) if versao and tipo in DIVISOES_DA_FICHA else ""
            percorrer_divisoes(no.get("hasPart"), [*posicao, nome] if nome else posicao, norma)


def versao_em_vigor(no: dict) -> dict | None:
    """A última versão é a atual. Se ela não está em vigor, o dispositivo deixou de existir."""
    versoes = como_lista(no.get("workExample"))
    if not versoes or versoes[-1].get("legislationLegalForce") == "NotInForce":
        return None
    return versoes[-1]


def dispositivos(nos) -> Iterator[dict]:
    """Percorre caput, parágrafos, incisos e alíneas na ordem do texto."""
    for no in como_lista(nos):
        if versao := versao_em_vigor(no):
            yield versao
            yield from dispositivos(no.get("hasPart"))


def adicionar_dispositivo(trecho: Trecho, versao: dict) -> None:
    if texto := rotulo_e_texto(versao):
        trecho.paragrafos.append(texto)
    if "Court_Decision" in versao["legislationType"] and (nota := versao.get("publisherNote")):
        for decisao in como_lista(versao.get("legislationConsolidates")):
            registro = f"{identificar_decisao(decisao.get('@id', ''))}: {sem_marcacao(nota)}"
            if registro not in trecho.decisoes:
                trecho.decisoes.append(registro)


def identificar_decisao(endereco: str) -> str:
    """Lê 'acordao;adi:2026-08-03;7779' como 'STF, ADI 7.779, 03/08/2026'."""
    achado = re.search(r"supremo\.tribunal\.federal:\w+;(\w+):(\d+)-(\d+)-(\d+);(\d+)", endereco)
    if achado is None:
        return "Decisão judicial"
    sigla, ano, mes, dia, numero = achado.groups()
    numero = f"{int(numero):,}".replace(",", ".")
    return f"STF, {sigla.upper()} {numero}, {dia}/{mes}/{ano}"


def rotulo_e_texto(versao: dict) -> str:
    return f"{versao.get('name', '')} {sem_marcacao(versao.get('text', ''))}".strip()


def sem_marcacao(texto: str) -> str:
    """Tira as marcações do XML que o portal deixa dentro dos textos."""
    corpo = LexborHTMLParser(re.sub(r"<br[^>]*>", " ", texto)).body
    return limpar(corpo.text()) if corpo else ""
