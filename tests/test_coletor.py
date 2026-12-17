"""Testes do coletor. Usam um portal simulado, então rodam sem internet."""

from datetime import date

import httpx
import pytest

from incluilei import coletor
from incluilei.coletor import (
    Coleta,
    ErroDeColeta,
    baixar,
    carregar_coleta,
    coletar,
    coletar_do_congresso,
    conferir_pagina,
    decodificar,
    ler_pagina_salva,
    organizar_paginas,
    salvar_coleta,
    texto_visivel,
    titulo_da_pagina,
)
from incluilei.normas import Norma

PLANALTO = "https://www.planalto.gov.br/ccivil_03/"
COTAS = Norma(
    tipo="lei",
    numero="8.213",
    data=date(1991, 7, 24),
    nome="Cotas",
    assunto="trabalho",
    url=PLANALTO + "leis/l8213compilado.htm",
    conferida_em=date(2026, 12, 16),
    artigos=["93"],
)
DECRETO = Norma(
    tipo="decreto",
    numero="3.298",
    data=date(1999, 12, 20),
    nome="Regulamento",
    assunto="regras-gerais",
    url=PLANALTO + "decreto/d3298.htm",
    fonte="pagina-salva",
)
TEXTO_COTAS = "<p>LEI Nº 8.213, DE 24 DE JULHO DE 1991</p><p>Art. 93. A empresa...</p>"


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(coletor.time, "sleep", lambda _: None)


def arquivo_do_portal(versao: str, nome: str = "Texto") -> dict:
    url = f"https://normas.leg.br/api/binario/{versao}/texto"
    return {"version": versao, "name": nome, "contentUrl": url}


def ficha(**campos) -> dict:
    return {"legislationIdentifier": COTAS.urn, "encoding": [arquivo_do_portal("Current")]} | campos


def portal(ficha: dict, texto: str = TEXTO_COTAS) -> httpx.Client:
    """Imita o portal, inclusive o erro 404 no endereço que ele mesmo informa."""

    def responder(pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path == "/api/public/normas":
            return httpx.Response(200, json=ficha)
        if pedido.url.path.startswith("/api/public/binario/"):
            return httpx.Response(200, text=texto)
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(responder))


def arvore(*artigos: str) -> dict:
    partes = [{"legislationIdentifier": f"{COTAS.urn}!art{artigo}"} for artigo in artigos]
    return {"hasPart": {"legislationIdentifier": f"{COTAS.urn}!tit1", "hasPart": partes}}


# ---------- Leitura ----------


@pytest.mark.parametrize(
    ("html", "esperado"),
    [
        ("<b>DECRETO No 3.048, DE 6 DE MAIO DE 1999.</b>", "DECRETO 3.048"),
        ("DECRETO N<sup>o</sup> 5.296, DE 2 DE DEZEMBRO DE\r\n2004.", "DECRETO 5.296"),
        ("LEI COMPLEMENTAR Nº 142, DE 8 DE MAIO DE 2013", "LEI COMPLEMENTAR 142"),
        ("<b>REPÚBLICA BRASILEIRA</b>\n<b>LEI Nº 8.<i>742</i></b>", "LEI 8.742"),
        ("###LEI-008899-0-000-29-06-1994@@@LEI Nº 8.899, DE 1994", "LEI 8.899"),
        ("<title>LEI 1.234</title><p>Ocorreu um erro!</p>", ""),
    ],
)
def test_le_o_titulo_da_pagina(html, esperado):
    assert titulo_da_pagina(texto_visivel(html)) == esperado


def test_le_paginas_antigas_com_acentos():
    assert decodificar("isenção".encode("windows-1252")) == "isenção"
    assert decodificar("isenção".encode()) == "isenção"


@pytest.mark.parametrize("artigo", ["Art. 931.", "Art. 93-A.", "conforme o art. 93"])
def test_artigo_parecido_nao_conta(artigo):
    with pytest.raises(ErroDeColeta, match="93"):
        conferir_pagina(COTAS, f"LEI Nº 8.213, DE 1991. {artigo} Texto")


def test_aceita_artigo_com_ordinal():
    norma = COTAS.model_copy(update={"artigos": ["5"]})
    conferir_pagina(norma, "LEI Nº 8.213, DE 1991. Art. 5º Texto")


# ---------- Portal do Congresso ----------


def test_prefere_o_texto_compilado():
    arquivos = [arquivo_do_portal("Original"), arquivo_do_portal("Current")]
    texto = coletar_do_congresso(portal(ficha(encoding=arquivos)), COTAS)
    assert texto.origem == "Congresso, compilado"
    assert texto.endereco == "https://normas.leg.br/api/public/binario/Current/texto"


def test_traducao_nao_conta_como_texto_atual():
    arquivos = [arquivo_do_portal("Current", "Compilação Monovigente Traduzida [Inglês]")]
    with pytest.raises(ErroDeColeta, match="não tem o texto"):
        coletar_do_congresso(portal(ficha(encoding=arquivos)), COTAS)


def test_texto_por_artigo_ignora_a_data_do_dia():
    hoje = coletar_do_congresso(portal(ficha(**arvore("93"), sdDatePublished="1")), COTAS)
    amanha = coletar_do_congresso(portal(ficha(**arvore("93"), sdDatePublished="2")), COTAS)
    assert hoje.extensao == ".json"
    assert hoje.impressao == amanha.impressao


@pytest.mark.parametrize(
    ("cliente", "problema"),
    [
        (portal(ficha(legislationIdentifier="urn:outra")), "urn:outra"),
        (portal(ficha(**arvore("92"))), "faltam no texto os arts. 93"),
        (portal(ficha(), "<p>LEI Nº 8.212</p>"), "LEI 8.212"),
        (httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(503))), "503"),
        (
            httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text="<p>"))),
            "JSON",
        ),
    ],
)
def test_resposta_errada_do_portal_e_recusada(cliente, problema):
    with pytest.raises(ErroDeColeta, match=problema):
        coletar_do_congresso(cliente, COTAS)


def test_tenta_de_novo_quando_a_conexao_cai():
    pedidos = []

    def cair_uma_vez(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido)
        if len(pedidos) == 1:
            raise httpx.RemoteProtocolError("Server disconnected")
        return httpx.Response(200, text="ok")

    cliente = httpx.Client(transport=httpx.MockTransport(cair_uma_vez))
    assert baixar(cliente, "https://normas.leg.br/").text == "ok"
    assert len(pedidos) == 2


# ---------- Páginas salvas ----------


def test_renomeia_a_pagina_pelo_titulo(tmp_path):
    (tmp_path / "D3298.htm").write_text("DECRETO Nº 3.298, DE 1999", encoding="utf-8")
    (tmp_path / "receita.html").write_text("Bolo de cenoura", encoding="utf-8")
    assert organizar_paginas([COTAS, DECRETO], tmp_path) == ["receita.html"]
    assert ler_pagina_salva(DECRETO, tmp_path).origem == "Planalto, página salva"


def test_pagina_de_outra_norma_e_recusada(tmp_path):
    html = "DECRETO Nº 9.508, DE 2018. Altera o DECRETO Nº 3.298, de 1999."
    (tmp_path / "decreto-3298-1999.html").write_text(html, encoding="utf-8")
    with pytest.raises(ErroDeColeta, match="DECRETO 9.508"):
        ler_pagina_salva(DECRETO, tmp_path)


# ---------- Coleta completa ----------


def test_registra_e_percebe_quando_o_texto_muda(tmp_path, capsys):
    coleta = Coleta()
    for texto, situacao in [
        (TEXTO_COTAS, "NOVA"),
        (TEXTO_COTAS, "IGUAL"),
        (TEXTO_COTAS + "<p>Novo parágrafo</p>", "MUDOU"),
    ]:
        assert coletar(portal(ficha(), texto), [COTAS], coleta, tmp_path) == []
        assert situacao in capsys.readouterr().out
    assert "Novo parágrafo" in (tmp_path / "lei-8213-1991.html").read_text(encoding="utf-8")


def test_falha_nao_apaga_o_que_ja_tinhamos(tmp_path):
    coleta = Coleta()
    coletar(portal(ficha()), [COTAS], coleta, tmp_path)
    antes = coleta.normas[COTAS.id]
    assert coletar(portal(ficha(), "manutenção"), [COTAS, DECRETO], coleta, tmp_path) == [
        COTAS,
        DECRETO,
    ]
    assert coleta.normas[COTAS.id] == antes
    assert "Art. 93" in (tmp_path / "lei-8213-1991.html").read_text(encoding="utf-8")


def test_registro_sobrevive_a_ida_e_volta(tmp_path):
    coleta = Coleta()
    coletar(portal(ficha()), [COTAS], coleta, tmp_path)
    salvar_coleta(coleta, tmp_path / "coleta.json")
    assert carregar_coleta(tmp_path / "coleta.json") == coleta
