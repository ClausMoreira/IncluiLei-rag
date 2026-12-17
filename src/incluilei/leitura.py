"""Lê as páginas oficiais e devolve o texto em vigor, um parágrafo por item."""

import re
import unicodedata

from selectolax.lexbor import LexborHTMLParser, LexborNode

# Elementos que começam um parágrafo novo.
BLOCOS = frozenset(
    ["article", "blockquote", "body", "br", "center", "dd", "div", "dt", "hr", "li", "ol", "p"]
    + ["h1", "h2", "h3", "h4", "h5", "h6", "table", "tbody", "td", "tr", "ul"]
)
IGNORADOS = frozenset(["head", "script", "style", "title", "-comment"])
ORDINAIS = {"o": "º", "a": "ª", "os": "ºs", "as": "ªs", "s": "s", "º": "º", "ª": "ª"}

# Começo de um dispositivo: artigo, parágrafo, inciso, alínea ou item.
ROTULO = re.compile(
    r"^(?:Art(?:igo|\.)\s*\d[\d.]*\s*[º°]?(?:-[A-Z]+)?\.?"
    r"|§\s*\d+\s*[º°]?(?:-[A-Z]+)?\.?"
    r"|Parágrafo único\.?"
    r"|[IVXLCDM]+(?:-[A-Z]+)?\s*[-–—]"
    r"|[a-z]{1,4}\)"
    r"|\d+(?:\.\d+)*[.)])"
)
# "Lei no 8.742" e "Lei n o 8.742" viram "Lei nº 8.742".
NUMERO_DA_NORMA = re.compile(r"\b(Leis?|Complementar|Decretos?|Legislativo) n ?(os?) (?=\d)")
SO_NOTAS = re.compile(r"^[\s.;*–-]*(?:\([^()]*(?:\([^()]*\)[^()]*)*\)[\s.;]*)+$")


def decodificar(conteudo: bytes) -> str:
    """O Planalto não informa a codificação, e muitas páginas antigas usam a do Windows."""
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("windows-1252", errors="replace")


def limpar(texto: str) -> str:
    """Arruma espaços, acentos e ordinais. Não troca nenhuma palavra."""
    texto = unicodedata.normalize("NFC", texto).replace("\ufeff", "")
    # Alguns textos do Congresso começam com um código interno, como ###LEI-008899-290694@@@.
    texto = re.sub(r"###.*?@@@\.?", "", texto)
    texto = " ".join(texto.split())
    texto = re.sub(r"(?<=\d)o\b", "º", texto)  # "1o" vira "1º"
    texto = re.sub(r"(?<=\d) (?=[º°])|(?<=\bn) (?=[º°])", "", texto)
    texto = re.sub(r"(?<=[º°]) (?=-[A-Z]\b)", "", texto)
    texto = NUMERO_DA_NORMA.sub(lambda m: f"{m[1]} {'nºs' if m[2] == 'os' else 'nº'} ", texto)
    texto = re.sub(r"\s+([,;:])", r"\1", texto)
    # Linhas pontilhadas: entre um item e seu valor viram ":", e no resto indicam texto omitido.
    texto = re.sub(r"\s*\.{5,}\s*(?=\d)", ": ", texto)
    texto = re.sub(r"\s*(?:\.{5,}\s*)+", " (...) ", texto)
    return texto.replace("(...) ”", "(...)”").strip()


class _Paragrafo:
    """Junta os pedaços de um parágrafo, separando o texto em vigor do riscado."""

    def __init__(self) -> None:
        self.vigente = ""
        self.riscado = ""

    def juntar(self, texto: str, riscado: bool) -> None:
        # O Planalto às vezes risca só o "º" de um número que continua valendo.
        simbolo_solto = texto.strip() in ("º", "ª") and re.search(r"(\d|\bn)\s*$", self.vigente)
        if riscado and not simbolo_solto:
            self.riscado += texto
        else:
            self.vigente += texto

    def ordinal(self, texto: str, riscado: bool) -> None:
        """O Planalto escreve 'Art. 1º' com um 'o' sobrescrito, às vezes longe do número."""
        marca = ORDINAIS.get(texto.strip())
        if marca is None:
            self.juntar(texto, riscado)
        elif riscado:
            self.riscado = self.riscado.rstrip() + marca
        else:
            self.vigente = self.vigente.rstrip() + marca

    def fechar(self) -> str:
        vigente, riscado = limpar(self.vigente), limpar(self.riscado)
        self.vigente = self.riscado = ""
        if not re.search(r"\w", vigente):
            return ""
        # Quando um artigo inteiro é revogado, o Planalto risca até o "Art. 37" e deixa só a nota.
        # Recuperamos o rótulo para saber o que foi revogado.
        rotulo = ROTULO.match(riscado)
        if rotulo and SO_NOTAS.match(vigente):
            return f"{rotulo[0].strip()} {vigente.lstrip(' .;*–-')}"
        return vigente


def ler_paragrafos(html: str) -> list[str]:
    """Devolve os parágrafos em vigor, na ordem da página. O que está riscado fica de fora."""
    paragrafos: list[str] = []
    atual = _Paragrafo()

    def fechar() -> None:
        if texto := atual.fechar():
            paragrafos.append(texto)

    def percorrer(no: LexborNode, riscado: bool) -> None:
        filho = no.child
        while filho is not None:
            if filho.tag == "-text":
                atual.juntar(filho.text_content or "", riscado)
            elif filho.tag == "sup":
                atual.ordinal(filho.text(), riscado or esta_riscado(filho))
            elif filho.tag == "table" and (tabela := ler_tabela(filho)):
                fechar()
                paragrafos.append(tabela)
            elif filho.tag not in IGNORADOS:
                bloco = filho.tag in BLOCOS
                if bloco:
                    fechar()
                percorrer(filho, riscado or esta_riscado(filho))
                if bloco:
                    fechar()
            filho = filho.next

    percorrer(LexborHTMLParser(html).body, riscado=False)
    fechar()
    return paragrafos


def esta_riscado(no: LexborNode) -> bool:
    return no.tag in ("strike", "s", "del") or "line-through" in (no.attributes.get("style") or "")


# ---------- Tabelas ----------


def ler_tabela(tabela: LexborNode) -> str:
    """Converte uma tabela de dados em Markdown. Devolve vazio se ela só organiza a página."""
    grade, alturas = montar_grade(tabela)
    largura = max((len(linha) for linha in grade), default=0)
    if len(grade) < 2 or largura < 2:
        return ""
    partes: list[tuple[str, list[list[str]], int]] = []
    for linha, altura in zip(grade, alturas, strict=True):
        if len(set(linha)) == 1:  # uma célula que ocupa a linha toda é o título da tabela
            partes.append((linha[0], [], 1))
            continue
        if not partes:
            partes.append(("", [], 1))
        titulo, linhas, cabecalho = partes[-1]
        if not linhas:
            cabecalho = altura
        partes[-1] = (titulo, [*linhas, linha], cabecalho)
    return "\n\n".join(tabela_em_markdown(*parte) for parte in partes)


def montar_grade(tabela: LexborNode) -> tuple[list[list[str]], list[int]]:
    """Repete o texto das células mescladas, para que cada valor continue ligado ao seu título."""
    grade: list[list[str]] = []
    alturas: list[int] = []
    pendentes: dict[int, tuple[str, int]] = {}
    for tr in tabela.css("tr"):
        linha: list[str] = []
        altura = 1
        celulas = [c for c in tr.iter() if c.tag in ("td", "th")]
        while celulas or len(linha) in pendentes:
            if len(linha) in pendentes:
                texto, resta = pendentes.pop(len(linha))
                if resta > 1:
                    pendentes[len(linha)] = (texto, resta - 1)
                linha.append(texto)
                continue
            celula = celulas.pop(0)
            texto = limpar(celula.text())
            linhas_ocupadas = int(celula.attributes.get("rowspan") or 1)
            altura = max(altura, linhas_ocupadas)
            for _ in range(int(celula.attributes.get("colspan") or 1)):
                if linhas_ocupadas > 1:
                    pendentes[len(linha)] = (texto, linhas_ocupadas - 1)
                linha.append(texto)
        if any(linha):
            grade.append(linha)
            alturas.append(altura)
    return grade, alturas


def tabela_em_markdown(titulo: str, linhas: list[list[str]], cabecalho: int) -> str:
    # Um título em duas linhas, como "MULTIPLICADORES" sobre "Para 20", vira um só.
    colunas = [" ".join(dict.fromkeys(c)) for c in zip(*linhas[:cabecalho], strict=True)]
    tabela = [colunas, ["---"] * len(colunas), *linhas[cabecalho:]]
    texto = "\n".join(f"| {' | '.join(linha)} |" for linha in tabela)
    return f"{titulo}\n\n{texto}" if titulo else texto
