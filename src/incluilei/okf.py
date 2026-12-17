"""O que as normas e as fichas têm em comum: ler, escrever e revisar arquivos OKF."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import yaml

from incluilei.config import PASTA_DADOS

PASTA_OKF = PASTA_DADOS / "okf"
REVISOR = "human:ClausMoreira"
# Ordem fixa dos campos, para o Git mostrar só o que mudou. Os campos próprios ficam no fim.
ORDEM = ["type", "title", "description", "resource", "tags", "status", "stale_after"]
ORDEM += ["sources", "generated", "verified"]
GRUPOS = {"fichas": "Fichas por assunto", "normas": "Normas"}


def agora() -> datetime:
    return datetime.now().astimezone().replace(microsecond=0)


def montar_arquivo(cabecalho: dict, corpo: str) -> str:
    em_ordem = sorted(cabecalho, key=lambda c: ORDEM.index(c) if c in ORDEM else len(ORDEM))
    preenchidos = {campo: cabecalho[campo] for campo in em_ordem if cabecalho[campo]}
    texto = yaml.safe_dump(preenchidos, allow_unicode=True, sort_keys=False, width=1000)
    return f"---\n{texto}---\n\n{corpo}"


def ler_arquivo(arquivo: Path) -> tuple[dict, str]:
    """Separa o cabeçalho do corpo de um arquivo OKF."""
    _, cabecalho, corpo = arquivo.read_text(encoding="utf-8").split("---\n", 2)
    return yaml.safe_load(cabecalho), corpo.removeprefix("\n")


def gravar(destino: Path, cabecalho: dict, corpo: str, autor: str, revisei: bool = False) -> str:
    """Grava o arquivo com a data de criação e as revisões. Devolve NOVA, IGUAL ou MUDOU.

    A data só anda quando o texto muda. Assim, uma revisão deixa de valer se o texto mudou
    depois dela, e o arquivo volta a ser rascunho.
    """
    gerado_em, revisoes, situacao = agora(), [], "NOVA"
    if destino.is_file():
        antes, corpo_antes = ler_arquivo(destino)
        revisoes = antes.get("verified", [])
        situacao = "IGUAL" if corpo == corpo_antes else "MUDOU"
        if situacao == "IGUAL":
            gerado_em = datetime.fromisoformat(antes["generated"]["at"])
    if revisei:
        revisoes = [*revisoes, {"by": REVISOR, "at": agora().isoformat()}]
    revisada = any(datetime.fromisoformat(r["at"]) >= gerado_em for r in revisoes)
    completo = cabecalho | {
        "status": "stable" if revisada else "draft",
        "generated": {"by": autor, "at": gerado_em.isoformat()},
        "verified": revisoes,
    }
    destino.write_text(montar_arquivo(completo, corpo), encoding="utf-8", newline="\n")
    return situacao


def foi_revisado(arquivo: Path) -> bool:
    return ler_arquivo(arquivo)[0]["status"] == "stable"


def escrever_indice(pasta: Path = PASTA_OKF) -> None:
    """O index.md apresenta a base e lista o que há nela."""
    cabecalho = {
        "okf_version": "0.3",
        "title": "IncluiLei",
        "description": "Normas federais sobre direitos da pessoa com deficiência e da pessoa com "
        "autismo. Use para perguntas sobre benefícios, transporte, impostos, trabalho, educação "
        "e acessibilidade.",
    }
    blocos = []
    for grupo, titulo in GRUPOS.items():
        linhas = []
        for arquivo in sorted((pasta / grupo).glob("*.md")):
            dados = ler_arquivo(arquivo)[0]
            linhas.append(f"* [{dados['title']}]({grupo}/{arquivo.name}) - {dados['description']}")
        if linhas:
            blocos.append("\n".join([f"# {titulo}", "", *linhas]))
    texto = montar_arquivo(cabecalho, "\n\n".join(blocos) + "\n")
    (pasta / "index.md").write_text(texto, encoding="utf-8", newline="\n")


def mostrar(
    itens: list, converter: Callable[[object], tuple[str, str]], erro: type[Exception]
) -> int:
    """Converte item por item, mostra o andamento e devolve quantos falharam."""
    falhas = 0
    for posicao, item in enumerate(itens, start=1):
        try:
            situacao, detalhe = converter(item)
        except (erro, FileNotFoundError) as problema:
            falhas += 1
            situacao, detalhe = "ERRO", str(problema)
        print(f"{posicao:>2}/{len(itens)} {situacao:<5} {item.citacao} ({detalhe})", flush=True)
    return falhas
