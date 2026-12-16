"""Testes do diagnóstico. Um Ollama simulado responde, então rodam sem baixar nenhum modelo."""

import httpx
import pytest

from incluilei import diagnostico
from incluilei.config import Config
from incluilei.diagnostico import Medicao, avaliar, medir, montar_relatorio, texto_de_exemplo


def cliente_simulado(resposta: dict, pedidos: list | None = None) -> httpx.Client:
    def responder(pedido: httpx.Request) -> httpx.Response:
        if pedidos is not None:
            pedidos.append(pedido)
        return httpx.Response(200, json=resposta)

    return httpx.Client(base_url="http://teste", transport=httpx.MockTransport(responder))


def test_calcula_tokens_por_segundo():
    resposta = {
        "prompt_eval_count": 2000,
        "prompt_eval_duration": 20_000_000_000,
        "eval_count": 100,
        "eval_duration": 10_000_000_000,
    }
    medicao = medir(cliente_simulado(resposta), "modelo", rodada=1)
    assert medicao.leitura == pytest.approx(100)
    assert medicao.escrita == pytest.approx(10)


def test_tokens_em_cache_nao_contam_como_lidos():
    resposta = {
        "prompt_eval_count": 2000,
        "prompt_eval_cached_count": 1500,
        "prompt_eval_duration": 5_000_000_000,
        "eval_count": 100,
        "eval_duration": 10_000_000_000,
    }
    assert medir(cliente_simulado(resposta), "modelo", rodada=1).leitura == pytest.approx(100)


def test_tempo_soma_leitura_e_escrita():
    # 2500 tokens a 100 por segundo e 250 a 10 por segundo: 25 s + 25 s.
    assert Medicao(leitura=100, escrita=10).segundos_por_resposta == pytest.approx(50)


@pytest.mark.parametrize(
    ("segundos", "esperado"),
    [(30, "bom"), (30.1, "aceitável"), (90, "aceitável"), (90.1, "lento")],
)
def test_avaliacao_respeita_os_limites(segundos, esperado):
    assert avaliar(segundos).startswith(esperado)


def test_cada_rodada_comeca_com_texto_diferente():
    assert texto_de_exemplo(1)[:9] != texto_de_exemplo(2)[:9]


def test_relatorio_usa_a_mediana():
    medicoes = [Medicao(100, 10), Medicao(1, 1), Medicao(100, 10)]
    relatorio = montar_relatorio("modelo", medicoes, memoria_livre_gb=5)
    assert "| Tempo estimado por resposta | 50,0 s |" in relatorio


@pytest.mark.parametrize(
    ("resultado", "mensagem"),
    [
        (httpx.ConnectError("sem conexão"), "Abra o aplicativo Ollama"),
        (httpx.Response(404, json={"error": "model not found"}), "ollama pull"),
    ],
)
def test_erros_comuns_explicam_o_que_fazer(monkeypatch, capsys, tmp_path, resultado, mensagem):
    def responder(pedido):
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    cliente = httpx.Client(base_url="http://teste", transport=httpx.MockTransport(responder))
    monkeypatch.setattr(diagnostico, "Config", lambda: Config(_env_file=None))
    monkeypatch.setattr(diagnostico.httpx, "Client", lambda **_: cliente)
    monkeypatch.setattr(diagnostico, "RELATORIO", tmp_path / "diagnostico.md")
    monkeypatch.setattr("sys.argv", ["diagnostico"])
    monkeypatch.setattr("sys.stdout.reconfigure", lambda **_: None, raising=False)

    assert diagnostico.main() == 1
    assert mensagem in capsys.readouterr().out
    assert not (tmp_path / "diagnostico.md").exists()
