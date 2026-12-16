"""Mede se o modelo local responde rápido o bastante neste computador.

Uso: uv run python -m incluilei.diagnostico
"""

import argparse
import platform
import shutil
import sys
from dataclasses import dataclass
from datetime import date
from statistics import median

import httpx
import psutil

from incluilei.config import RAIZ, Config

GB = 1024**3
NANOSSEGUNDOS = 1e9
RELATORIO = RAIZ / "docs" / "diagnostico.md"

# Tamanho típico de uma pergunta no nosso RAG: 5 trechos de 512 tokens e uma resposta curta.
TOKENS_LIDOS = 2500
TOKENS_ESCRITOS = 250

# Limites propostos por nós, em segundos, para a resposta completa.
LIMITE_BOM = 30
LIMITE_ACEITAVEL = 90


@dataclass
class Medicao:
    """Velocidades de uma rodada, em tokens por segundo."""

    leitura: float
    escrita: float

    @property
    def segundos_por_resposta(self) -> float:
        return TOKENS_LIDOS / self.leitura + TOKENS_ESCRITOS / self.escrita


def texto_de_exemplo(rodada: int) -> str:
    """Cria um contexto do tamanho que o RAG usará. O conteúdo é inventado e só serve para medir."""
    # O número da rodada vem no início para o Ollama não reaproveitar a leitura anterior.
    linhas = [f"Rodada {rodada}. Regulamento fictício, criado apenas para medir velocidade."]
    linhas += [
        f"Art. {n}. A pessoa interessada deverá apresentar o requerimento número {n} no balcão "
        f"de atendimento, com documento de identificação, e receberá resposta em até {n + 5} dias."
        for n in range(1, 56)
    ]
    return "\n".join(linhas)


def medir(cliente: httpx.Client, modelo: str, rodada: int) -> Medicao:
    """Faz uma pergunta ao modelo e calcula as velocidades com os tempos que o Ollama informa."""
    pergunta = "Explique em um parágrafo, citando os artigos, o que a pessoa precisa apresentar."
    resposta = cliente.post(
        "/api/chat",
        json={
            "model": modelo,
            "messages": [{"role": "user", "content": f"{texto_de_exemplo(rodada)}\n\n{pergunta}"}],
            "stream": False,
            "think": False,
            "options": {"num_ctx": 8192, "num_predict": TOKENS_ESCRITOS, "temperature": 0},
        },
    )
    resposta.raise_for_status()
    dados = resposta.json()
    # Tokens em cache não são lidos de novo, então não entram no cálculo da leitura.
    lidos = dados["prompt_eval_count"] - dados.get("prompt_eval_cached_count", 0)
    return Medicao(
        leitura=lidos / (dados["prompt_eval_duration"] / NANOSSEGUNDOS),
        escrita=dados["eval_count"] / (dados["eval_duration"] / NANOSSEGUNDOS),
    )


def avaliar(segundos: float) -> str:
    if segundos <= LIMITE_BOM:
        return "bom para uso ao vivo"
    if segundos <= LIMITE_ACEITAVEL:
        return "aceitável para demonstração"
    return "lento demais para uso ao vivo"


def numero(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",")


def montar_relatorio(modelo: str, medicoes: list[Medicao], memoria_livre_gb: float) -> str:
    """Monta o relatório em Markdown com a mediana, que sofre menos com uma rodada fora do comum."""
    segundos = median(m.segundos_por_resposta for m in medicoes)
    memoria = psutil.virtual_memory()
    disco = shutil.disk_usage(RAIZ)
    linhas = [
        "# Diagnóstico do computador",
        "",
        f"Medição de {date.today():%d/%m/%Y}, com {len(medicoes)} rodadas.",
        "",
        "| Item | Resultado |",
        "| --- | --- |",
        f"| Sistema | {platform.system()} {platform.release()} |",
        f"| Processador | {platform.processor() or platform.machine()} |",
        f"| Núcleos | {psutil.cpu_count(logical=False)} físicos, {psutil.cpu_count()} lógicos |",
        f"| Memória total | {numero(memoria.total / GB)} GB |",
        f"| Memória livre com o modelo carregado | {numero(memoria_livre_gb)} GB |",
        f"| Disco livre | {numero(disco.free / GB)} GB |",
        f"| Modelo | {modelo} |",
        f"| Leitura | {numero(median(m.leitura for m in medicoes))} tokens por segundo |",
        f"| Escrita | {numero(median(m.escrita for m in medicoes))} tokens por segundo |",
        f"| Tempo estimado por resposta | {numero(segundos)} s |",
        f"| Avaliação | {avaliar(segundos)} |",
        "",
        f"A estimativa supõe {TOKENS_LIDOS} tokens de contexto e {TOKENS_ESCRITOS} de resposta. "
        f"Consideramos bom até {LIMITE_BOM} s e aceitável até {LIMITE_ACEITAVEL} s.",
        "",
    ]
    return "\n".join(linhas)


def main() -> int:
    # No Git Bash, o Windows usaria outra codificação e quebraria os acentos.
    sys.stdout.reconfigure(encoding="utf-8")
    config = Config()
    parser = argparse.ArgumentParser(description="Mede a velocidade do modelo local.")
    parser.add_argument("--modelo", default=config.modelo_local)
    parser.add_argument("--rodadas", type=int, default=3)
    opcoes = parser.parse_args()
    if opcoes.rodadas < 1:
        parser.error("use pelo menos 1 rodada")

    # Em processador comum, uma resposta pode levar minutos, então o limite de espera é alto.
    with httpx.Client(base_url=config.url_ollama, timeout=900) as cliente:
        try:
            print(f"Carregando {opcoes.modelo} e fazendo uma rodada de aquecimento...", flush=True)
            medir(cliente, opcoes.modelo, rodada=0)
            medicoes = []
            for rodada in range(1, opcoes.rodadas + 1):
                medicao = medir(cliente, opcoes.modelo, rodada)
                medicoes.append(medicao)
                print(
                    f"Rodada {rodada}: leitura {numero(medicao.leitura)} tokens/s, "
                    f"escrita {numero(medicao.escrita)} tokens/s",
                    flush=True,
                )
        except httpx.ConnectError:
            print("O Ollama não respondeu. Abra o aplicativo Ollama e tente de novo.")
            return 1
        except httpx.TimeoutException:
            print("O modelo passou de 15 minutos sem responder. Ele é pesado para este computador.")
            return 1
        except httpx.HTTPStatusError as erro:
            if erro.response.status_code == 404:
                print(f"Modelo não encontrado. Baixe com: ollama pull {opcoes.modelo}")
            else:
                print(f"O Ollama devolveu um erro: {erro.response.text}")
            return 1
        memoria_livre_gb = psutil.virtual_memory().available / GB

    relatorio = montar_relatorio(opcoes.modelo, medicoes, memoria_livre_gb)
    RELATORIO.write_text(relatorio, encoding="utf-8")
    print(f"\n{relatorio}\nRelatório salvo em {RELATORIO.relative_to(RAIZ).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
