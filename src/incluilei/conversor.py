"""Transforma os textos coletados em uma base no formato OKF (Open Knowledge Format).

Uso: uv run python -m incluilei.conversor
     uv run python -m incluilei.conversor --revisei lei-13146-2015 lei-8742-1993

Cada norma vira um arquivo Markdown em dados/okf/normas/, com um cabeçalho que diz de onde ela
veio, quando precisa ser conferida de novo e se uma pessoa já revisou. O texto não é resumido.
"""

import argparse
import re
import sys
from datetime import date, datetime, time, timedelta
from importlib.metadata import version
from pathlib import Path
from typing import get_args

import yaml

from incluilei.coletor import (
    ARQUIVO_REGISTRO,
    PASTA_ORIGINAIS,
    Registro,
    carregar_coleta,
)
from incluilei.config import PASTA_DADOS
from incluilei.estrutura import (
    ErroDeEstrutura,
    TextoDaNorma,
    Trecho,
    estruturar_ficha,
    estruturar_paragrafos,
)
from incluilei.leitura import decodificar, ler_paragrafos
from incluilei.normas import VALIDADE_DA_CONFERENCIA, Assunto, Norma, carregar_normas

PASTA_OKF = PASTA_DADOS / "okf"
REVISOR = "human:ClausMoreira"
NOMES_DOS_ASSUNTOS = {
    "regras-gerais": "Regras gerais",
    "autismo": "Autismo",
    "beneficios": "Benefícios e aposentadoria",
    "transporte": "Transporte",
    "impostos": "Impostos",
    "trabalho": "Trabalho e concursos",
    "educacao-e-cultura": "Educação e cultura",
    "atendimento-e-acessibilidade": "Atendimento e acessibilidade",
}


def agora() -> datetime:
    return datetime.now().astimezone().replace(microsecond=0)


# ---------- Texto ----------


def ler_norma(norma: Norma, arquivo: Path) -> TextoDaNorma:
    """Lê o texto coletado e separa só os artigos que entram na base."""
    conteudo = arquivo.read_bytes()
    if arquivo.suffix == ".json":
        texto = estruturar_ficha(conteudo)
    else:
        texto = estruturar_paragrafos(ler_paragrafos(decodificar(conteudo)))
    if norma.artigos:
        texto.trechos = [t for t in texto.trechos if t.artigo in norma.artigos]
        encontrados = [t.artigo for t in texto.trechos]
        if encontrados != norma.artigos:
            raise ErroDeEstrutura(f"esperávamos os arts. {norma.artigos}, e vieram {encontrados}")
    conferir_sequencia(texto.trechos, inteira=not norma.artigos)
    corrigir(norma, texto)
    return texto


def corrigir(norma: Norma, texto: TextoDaNorma) -> None:
    """Aplica as correções registradas. Se a fonte mudou e o erro sumiu, avisa."""
    for correcao in norma.correcoes:
        achados = [
            (trecho, i)
            for trecho in texto.trechos
            for i, paragrafo in enumerate(trecho.paragrafos)
            if trecho.artigo == correcao.artigo and paragrafo.startswith(correcao.de)
        ]
        if len(achados) != 1:
            raise ErroDeEstrutura(f"a correção do art. {correcao.artigo} não serve mais: reveja")
        trecho, i = achados[0]
        trecho.paragrafos[i] = trecho.paragrafos[i].replace(correcao.de, correcao.para, 1)


def conferir_sequencia(trechos: list[Trecho], inteira: bool) -> None:
    """Em uma norma inteira, um número faltando é sinal de artigo perdido na leitura."""
    if not inteira:
        return
    anterior, parte = 0, None
    for trecho in trechos:
        if not trecho.artigo:
            continue
        numero = int(re.match(r"\d+", trecho.artigo.replace(".", ""))[0])
        atual = trecho.posicao[0] if numero == 1 and trecho.posicao else parte
        if numero == 1 and atual != parte:
            anterior, parte = 0, atual
        if numero not in (anterior, anterior + 1):
            raise ErroDeEstrutura(f"depois do art. {anterior} veio o {trecho.titulo}")
        anterior = numero


def escrever_corpo(norma: Norma, texto: TextoDaNorma) -> str:
    blocos = [f"# {norma.citacao}: {norma.nome}", texto.ementa]
    if norma.artigos:
        blocos.append(f"Nesta base estão só os arts. {', '.join(norma.artigos)}.")
    posicao: list[str] = []
    for trecho in texto.trechos:
        if trecho.posicao != posicao:
            posicao = trecho.posicao
            blocos.append(f"## {' > '.join(posicao)}")
        blocos += [f"### {trecho.titulo}", *trecho.paragrafos]
        blocos += [f"> **Decisão registrada pelo Congresso.** {d}" for d in trecho.decisoes]
        blocos += [
            f"> **Alerta do IncluiLei.** {alerta.texto} [Fonte]({alerta.fonte})"
            for alerta in norma.alertas
            if trecho.artigo in alerta.artigos
        ]
    return "\n\n".join(bloco for bloco in blocos if bloco) + "\n"


# ---------- Cabeçalho ----------


def instante(dia: date) -> datetime:
    """Começo do dia, no horário do computador."""
    return datetime.combine(dia, time()).astimezone()


def conferir_de_novo_em(norma: Norma, registro: Registro) -> datetime:
    """A norma precisa ser conferida quando a comparação envelhece ou quando o prazo dela acaba."""
    conferida = norma.conferida_em or registro.obtido_em.date()
    limites = [conferida + VALIDADE_DA_CONFERENCIA]
    if norma.valida_ate:
        limites.append(norma.valida_ate + timedelta(days=1))
    return instante(min(limites))


def montar_cabecalho(
    norma: Norma, texto: TextoDaNorma, registro: Registro, gerado_em: datetime, revisoes: list[dict]
) -> dict:
    revisada = any(datetime.fromisoformat(r["at"]) >= gerado_em for r in revisoes)
    cabecalho = {
        "type": "Norma",
        "title": f"{norma.citacao}: {norma.nome}",
        "description": texto.ementa or norma.nome,
        "resource": norma.url,
        "tags": [norma.assunto, norma.tipo],
        "status": "stable" if revisada else "draft",
        "stale_after": conferir_de_novo_em(norma, registro).isoformat(),
        "sources": [
            {
                "id": "texto-oficial",
                "resource": registro.endereco,
                "title": registro.origem,
                "x-incluilei-obtido-em": registro.obtido_em.isoformat(),
                "x-incluilei-sha256": registro.sha256,
            }
        ],
        "generated": {
            "by": f"incluilei-conversor/{version('incluilei-rag')}",
            "at": gerado_em.isoformat(),
        },
        "verified": revisoes,
        "x-incluilei-citacao": norma.citacao,
        "x-incluilei-urn": norma.urn,
        "x-incluilei-artigos": norma.artigos,
        "x-incluilei-valida-ate": norma.valida_ate and norma.valida_ate.isoformat(),
        "x-incluilei-correcoes": [c.model_dump(mode="json") for c in norma.correcoes],
    }
    return {campo: valor for campo, valor in cabecalho.items() if valor}


def montar_arquivo(cabecalho: dict, corpo: str) -> str:
    texto = yaml.safe_dump(cabecalho, allow_unicode=True, sort_keys=False, width=1000)
    return f"---\n{texto}---\n\n{corpo}"


def ler_arquivo(arquivo: Path) -> tuple[dict, str]:
    """Separa o cabeçalho do corpo de um arquivo OKF."""
    _, cabecalho, corpo = arquivo.read_text(encoding="utf-8").split("---\n", 2)
    return yaml.safe_load(cabecalho), corpo.removeprefix("\n")


# ---------- Conversão ----------


def converter(norma: Norma, registro: Registro, originais: Path, pasta: Path, revisei: bool) -> str:
    """Escreve o arquivo da norma. Devolve NOVA, IGUAL ou MUDOU."""
    texto = ler_norma(norma, originais / registro.arquivo)
    corpo = escrever_corpo(norma, texto)
    destino = pasta / f"{norma.id}.md"
    gerado_em, revisoes, situacao = agora(), [], "NOVA"
    if destino.is_file():
        antes, corpo_antes = ler_arquivo(destino)
        revisoes = antes.get("verified", [])
        situacao = "IGUAL" if corpo == corpo_antes else "MUDOU"
        if situacao == "IGUAL":
            # A data só anda quando o texto muda. Assim, uma revisão antiga deixa de valer
            # se o texto mudou depois dela.
            gerado_em = datetime.fromisoformat(antes["generated"]["at"])
    if revisei:
        revisoes = [*revisoes, {"by": REVISOR, "at": agora().isoformat()}]
    cabecalho = montar_cabecalho(norma, texto, registro, gerado_em, revisoes)
    destino.write_text(montar_arquivo(cabecalho, corpo), encoding="utf-8", newline="\n")
    return situacao


def escrever_indice(normas: list[Norma], pasta: Path) -> None:
    """O index.md apresenta a base e lista as normas por assunto."""
    cabecalho = {
        "okf_version": "0.3",
        "title": "IncluiLei",
        "description": "Normas federais sobre direitos da pessoa com deficiência e da pessoa com "
        "autismo. Use para perguntas sobre benefícios, transporte, impostos, trabalho, educação "
        "e acessibilidade.",
    }
    blocos = []
    for assunto in get_args(Assunto):
        linhas = [f"# {NOMES_DOS_ASSUNTOS[assunto]}", ""]
        for norma in normas:
            if norma.assunto == assunto:
                descricao = ler_arquivo(pasta / "normas" / f"{norma.id}.md")[0]["description"]
                linhas.append(f"* [{norma.citacao}](normas/{norma.id}.md) - {descricao}")
        blocos.append("\n".join(linhas))
    texto = montar_arquivo(cabecalho, "\n\n".join(blocos) + "\n")
    (pasta / "index.md").write_text(texto, encoding="utf-8", newline="\n")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    normas = carregar_normas()
    argumentos = argparse.ArgumentParser(description="Converte as normas coletadas para OKF.")
    argumentos.add_argument(
        "--revisei",
        nargs="+",
        default=[],
        metavar="NORMA",
        choices=[norma.id for norma in normas],
        help="registra que você comparou estas normas com a página oficial",
    )
    revisadas = argumentos.parse_args().revisei

    coleta = carregar_coleta(ARQUIVO_REGISTRO)
    (PASTA_OKF / "normas").mkdir(parents=True, exist_ok=True)
    falhas = 0
    for posicao, norma in enumerate(normas, start=1):
        try:
            if norma.id not in coleta.normas:
                raise ErroDeEstrutura("rode o coletor antes")
            registro = coleta.normas[norma.id]
            situacao = converter(
                norma, registro, PASTA_ORIGINAIS, PASTA_OKF / "normas", norma.id in revisadas
            )
            cabecalho, corpo = ler_arquivo(PASTA_OKF / "normas" / f"{norma.id}.md")
            artigos = len(re.findall(r"^### Art", corpo, re.MULTILINE))
            detalhe = f"{artigos} artigos, " + (
                "revisada" if cabecalho["status"] == "stable" else "falta revisar"
            )
        except (ErroDeEstrutura, FileNotFoundError) as erro:
            falhas += 1
            situacao, detalhe = "ERRO", str(erro)
        print(f"{posicao:>2}/{len(normas)} {situacao:<5} {norma.citacao} ({detalhe})", flush=True)
    if falhas:
        print(f"\n{falhas} normas com problema. O índice não foi atualizado.")
        return 1
    escrever_indice(normas, PASTA_OKF)
    print(f"\n{len(normas)} normas convertidas em dados/okf/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
