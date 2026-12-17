"""Testes da lista de normas. Usam respostas simuladas, então rodam sem internet."""

from datetime import date
from typing import get_args

import httpx
import pytest
from pydantic import ValidationError

from incluilei.normas import (
    Assunto,
    Norma,
    avisos,
    buscar_ficha,
    carregar_normas,
    conferir_no_congresso,
    conferir_pagina_salva,
    decodificar,
    titulo_da_pagina,
    versao_do_texto,
)

LBI = {
    "tipo": "lei",
    "numero": "13.146",
    "data": date(2015, 7, 6),
    "nome": "Lei Brasileira de Inclusão",
    "assunto": "regras-gerais",
    "url": "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13146.htm",
}
DECRETO = {
    "tipo": "decreto",
    "numero": "3.298",
    "data": date(1999, 12, 20),
    "nome": "Regulamento",
    "assunto": "regras-gerais",
    "url": "https://www.planalto.gov.br/ccivil_03/decreto/d3298.htm",
    "fonte": "pagina-salva",
}
URN_LBI = "urn:lex:br:federal:lei:2015-07-06;13146"


def ficha(*versoes: str, urn: str = URN_LBI) -> dict:
    return {
        "legislationIdentifier": urn,
        "encoding": [{"version": v, "name": "Texto"} for v in versoes],
    }


def cliente_simulado(status: int = 200, **resposta) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(status, **resposta)))


def pagina(titulo: str, ementa: str = "") -> str:
    return (
        "<html><head><title>D3298</title></head><body><p>Presidência da República</p>"
        f"<p><a href='#'><strong>{titulo}</strong></a></p><p>{ementa}</p></body></html>"
    )


# ---------- Lista ----------


def test_lista_real_cobre_todos_os_assuntos():
    assert {norma.assunto for norma in carregar_normas()} == set(get_args(Assunto))


def test_id_citacao_e_urn_saem_dos_campos():
    norma = Norma(**LBI)
    assert norma.id == "lei-13146-2015"
    assert norma.citacao == "Lei nº 13.146/2015"
    assert norma.urn == URN_LBI


def test_urn_da_lei_complementar_usa_ponto():
    urns = {norma.id: norma.urn for norma in carregar_normas()}
    esperado = "urn:lex:br:federal:lei.complementar:2013-05-08;142"
    assert urns["lei-complementar-142-2013"] == esperado


@pytest.mark.parametrize(
    "mudanca",
    [
        {"url": "https://exemplo.com/l13146.htm"},
        {"assunto": "assunto-inventado"},
        {"valida_ater": date(2026, 12, 31)},
    ],
)
def test_norma_com_erro_e_recusada(mudanca):
    with pytest.raises(ValidationError):
        Norma(**(LBI | mudanca))


def test_norma_repetida_e_recusada(tmp_path):
    campos = LBI | {"data": "2015-07-06"}
    bloco = "[[norma]]\n" + "\n".join(f"{campo} = {valor!r}" for campo, valor in campos.items())
    arquivo = tmp_path / "normas.toml"
    arquivo.write_text(f"{bloco}\n\n{bloco}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="lei-13146-2015"):
        carregar_normas(arquivo)


# ---------- Congresso ----------


def test_escolhe_o_melhor_texto_do_portal():
    assert versao_do_texto(ficha("Original") | {"hasPart": [{}]}) == "por artigo"
    assert versao_do_texto(ficha("Original", "Current")) == "compilada"
    assert versao_do_texto(ficha("Original")) == "original"
    assert versao_do_texto({}) is None


def test_traducao_nao_conta_como_texto_atual():
    traduzida = {"version": "Current", "name": "Compilação Monovigente Traduzida [Inglês]"}
    assert versao_do_texto({"encoding": [traduzida]}) is None


def test_norma_certa_passa():
    cliente = cliente_simulado(json=ficha("Original", "Current"))
    assert conferir_no_congresso(cliente, Norma(**LBI)) == ("compilada", None)


def test_texto_original_so_passa_se_confirmamos_que_nada_mudou():
    cliente = cliente_simulado(json=ficha("Original"))
    _, problema = conferir_no_congresso(cliente, Norma(**LBI))
    assert "desatualizado" in problema
    confirmada = Norma(**LBI, sem_alteracoes_em=date(2026, 12, 16))
    assert conferir_no_congresso(cliente, confirmada) == ("original", None)


@pytest.mark.parametrize(
    ("cliente", "trecho"),
    [
        (cliente_simulado(json=ficha("Current", urn="urn:outra")), "outra norma"),
        (cliente_simulado(404), "404"),
        (cliente_simulado(text="<html>manutenção</html>"), "JSON"),
    ],
)
def test_resposta_errada_do_portal_nao_passa(cliente, trecho):
    _, problema = conferir_no_congresso(cliente, Norma(**LBI))
    assert trecho in problema


def test_tenta_de_novo_quando_a_conexao_cai():
    pedidos = []

    def cair_uma_vez(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido)
        if len(pedidos) == 1:
            raise httpx.RemoteProtocolError("Server disconnected")
        return httpx.Response(200, json=ficha("Current"))

    cliente = httpx.Client(transport=httpx.MockTransport(cair_uma_vez))
    assert buscar_ficha(cliente, Norma(**LBI), espera=0)["legislationIdentifier"] == URN_LBI
    assert len(pedidos) == 2
    assert pedidos[0].url.params["urn"] == URN_LBI


# ---------- Páginas salvas ----------


@pytest.mark.parametrize(
    ("titulo", "esperado"),
    [
        ("DECRETO No 3.048, DE 6 DE MAIO DE 1999.", "DECRETO 3.048"),
        ("DECRETO N<sup>o</sup> 5.296, DE 2 DE DEZEMBRO DE\r\n2004.", "DECRETO 5.296"),
        ("LEI COMPLEMENTAR Nº 142, DE 8 DE MAIO DE 2013", "LEI COMPLEMENTAR 142"),
        ("REPÚBLICA BRASILEIRA</strong>\n<b>LEI Nº 8.<i>742</i>", "LEI 8.742"),
        ("Ocorreu um erro!", ""),
    ],
)
def test_le_o_titulo_da_pagina(titulo, esperado):
    assert titulo_da_pagina(pagina(titulo)) == esperado


@pytest.mark.parametrize("extensao", [".html", ".htm"])
def test_pagina_salva_certa_passa(tmp_path, extensao):
    html = pagina("DECRETO Nº 3.298, DE 20 DE DEZEMBRO DE 1999.")
    (tmp_path / f"decreto-3298-1999{extensao}").write_bytes(html.encode("windows-1252"))
    assert conferir_pagina_salva(Norma(**DECRETO), tmp_path) is None


def test_pagina_de_outra_norma_nao_passa(tmp_path):
    html = pagina("DECRETO Nº 9.508, DE 2018.", "Altera o DECRETO Nº 3.298, de 1999.")
    (tmp_path / "decreto-3298-1999.html").write_text(html, encoding="utf-8")
    assert "DECRETO 9.508" in conferir_pagina_salva(Norma(**DECRETO), tmp_path)


def test_avisa_quando_falta_salvar_a_pagina(tmp_path):
    assert conferir_pagina_salva(Norma(**DECRETO), tmp_path) == "falta salvar a página"


def test_le_paginas_antigas_com_acentos():
    assert decodificar("isenção".encode("windows-1252")) == "isenção"
    assert decodificar("isenção".encode()) == "isenção"


# ---------- Avisos ----------


def test_aviso_muda_quando_o_prazo_acaba():
    norma = Norma(**LBI, valida_ate=date(2026, 12, 31))
    assert avisos(norma, date(2026, 12, 31)) == ["Vale até 31/12/2026."]
    assert avisos(norma, date(2027, 1, 1)) == ["Valeu até 31/12/2026."]


def test_lista_real_avisa_sobre_o_ipi_e_o_stf():
    normas = {norma.id: norma for norma in carregar_normas()}
    assert normas["lei-8989-1995"].valida_ate == date(2026, 12, 31)
    assert normas["lei-complementar-214-2025"].alertas[0].artigos == ["149", "150"]
    assert normas["decreto-9508-2018"].alertas[0].artigos == ["3", "4"]
