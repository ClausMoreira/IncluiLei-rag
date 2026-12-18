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

from incluilei.coletor import (
    ARQUIVO_REGISTRO,
    PASTA_ORIGINAIS,
    Registro,
    carregar_coleta,
)
from incluilei.estrutura import (
    ErroDeEstrutura,
    TextoDaNorma,
    Trecho,
    estruturar_ficha,
    estruturar_paragrafos,
)
from incluilei.leitura import decodificar, ler_paragrafos
from incluilei.normas import VALIDADE_DA_CONFERENCIA, Alerta, Norma, carregar_normas
from incluilei.okf import PASTA_OKF, escrever_indice, foi_revisado, gravar, ler_arquivo, mostrar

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
    conferir_alertas(norma, texto.trechos)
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
    if norma.vigora_desde:
        blocos.append(f"Esta norma vale a partir de {norma.vigora_desde:%d/%m/%Y}.")
    posicao: list[str] = []
    for trecho in texto.trechos:
        if trecho.posicao != posicao:
            posicao = trecho.posicao
            blocos.append(f"## {' > '.join(posicao)}")
        blocos += [f"### {trecho.titulo}", *trecho.paragrafos]
        blocos += [f"> **Decisão registrada pelo Congresso.** {d}" for d in trecho.decisoes]
        blocos += [
            f"> **Alerta do IncluiLei{sobre(alerta)}.** {alerta.texto} [Fonte]({alerta.fonte})"
            for alerta in norma.alertas
            if alcanca(alerta, trecho)
        ]
    return "\n\n".join(bloco for bloco in blocos if bloco) + "\n"


def alcanca(alerta: Alerta, trecho: Trecho) -> bool:
    """Um decreto com anexo pode ter dois artigos 4. O alerta diz de qual deles está falando."""
    na_parte = " > ".join(trecho.posicao).startswith(alerta.parte)
    return trecho.artigo in alerta.artigos and na_parte


def conferir_alertas(norma: Norma, trechos: list[Trecho]) -> None:
    """Um alerta que não aparece em nenhum artigo, ou aparece em dois, não protege ninguém."""
    for alerta in norma.alertas:
        achados = [trecho.artigo for trecho in trechos if alcanca(alerta, trecho)]
        if sorted(achados) != sorted(alerta.artigos):
            raise ErroDeEstrutura(
                f"o alerta dos arts. {', '.join(alerta.artigos)} foi parar em {achados}"
            )


def sobre(alerta: Alerta) -> str:
    return f", sobre o {alerta.paragrafo}" if alerta.paragrafo else ""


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


def montar_cabecalho(norma: Norma, texto: TextoDaNorma, registro: Registro) -> dict:
    return {
        "type": "Norma",
        "title": f"{norma.citacao}: {norma.nome}",
        "description": texto.ementa or norma.nome,
        "resource": norma.url,
        "tags": [norma.assunto, norma.tipo],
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
        "x-incluilei-citacao": norma.citacao,
        "x-incluilei-urn": norma.urn,
        "x-incluilei-artigos": norma.artigos,
        "x-incluilei-vigora-desde": norma.vigora_desde and norma.vigora_desde.isoformat(),
        "x-incluilei-valida-ate": norma.valida_ate and norma.valida_ate.isoformat(),
        "x-incluilei-correcoes": [c.model_dump(mode="json") for c in norma.correcoes],
    }


# ---------- Conversão ----------


def converter(norma: Norma, registro: Registro, originais: Path, pasta: Path, revisei: bool) -> str:
    """Escreve o arquivo da norma. Devolve NOVA, IGUAL ou MUDOU."""
    texto = ler_norma(norma, originais / registro.arquivo)
    return gravar(
        pasta / f"{norma.id}.md",
        montar_cabecalho(norma, texto, registro),
        escrever_corpo(norma, texto),
        autor=f"incluilei-conversor/{version('incluilei-rag')}",
        revisei=revisei,
    )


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
    pasta = PASTA_OKF / "normas"
    pasta.mkdir(parents=True, exist_ok=True)

    def converter_e_descrever(norma: Norma) -> tuple[str, str]:
        if norma.id not in coleta.normas:
            raise ErroDeEstrutura("rode o coletor antes")
        registro = coleta.normas[norma.id]
        situacao = converter(norma, registro, PASTA_ORIGINAIS, pasta, norma.id in revisadas)
        arquivo = pasta / f"{norma.id}.md"
        artigos = len(re.findall(r"^### Art", ler_arquivo(arquivo)[1], re.MULTILINE))
        return situacao, f"{artigos} artigos, " + (
            "revisada" if foi_revisado(arquivo) else "falta revisar"
        )

    falhas = mostrar(normas, converter_e_descrever, ErroDeEstrutura)
    escrever_indice()
    print(f"\n{len(normas) - falhas} de {len(normas)} normas convertidas em dados/okf/normas/.")
    print("Se alguma mudou, rode as fichas de novo: uv run python -m incluilei.fichas")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
