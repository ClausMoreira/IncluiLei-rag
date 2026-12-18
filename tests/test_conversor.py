"""Testes do conversor para OKF e da base que vai para o GitHub."""

from datetime import date, datetime

import pytest

from incluilei import okf
from incluilei.coletor import Registro
from incluilei.conversor import converter
from incluilei.estrutura import ErroDeEstrutura
from incluilei.normas import Norma, carregar_normas
from incluilei.okf import PASTA_OKF, ler_arquivo

PAGINA = """<p>LEI Nº 8.899, DE 29 DE JUNHO DE 1994</p><p>Concede passe livre.</p>
<p>Art. 1º É concedido passe livre.</p><p>Art. 2º Regulamento.</p><p>Art. 3º Vigência.</p>"""
NORMA = Norma(
    tipo="lei",
    numero="8.899",
    data=date(1994, 6, 29),
    nome="Passe livre",
    assunto="transporte",
    url="https://www.planalto.gov.br/ccivil_03/leis/l8899.htm",
    conferida_em=date(2026, 12, 16),
)
REGISTRO = Registro(
    citacao=NORMA.citacao,
    origem="Congresso, original",
    endereco="https://normas.leg.br/texto",
    arquivo="lei-8899-1994.html",
    obtido_em=datetime.fromisoformat("2026-12-16T21:50:00-03:00"),
    sha256="abc",
)


@pytest.fixture
def rodar(tmp_path, monkeypatch):
    """Converte a norma em uma pasta de teste, com um relógio que anda uma hora por vez."""
    horas = iter(range(1, 24))
    monkeypatch.setattr(okf, "agora", lambda: datetime(2026, 12, 17, next(horas)).astimezone())

    def converter_pagina(pagina=PAGINA, norma=NORMA, revisei=False):
        (tmp_path / REGISTRO.arquivo).write_text(pagina, encoding="utf-8")
        situacao = converter(norma, REGISTRO, tmp_path, tmp_path, revisei)
        return situacao, *ler_arquivo(tmp_path / f"{norma.id}.md")

    return converter_pagina


def test_escreve_cabecalho_e_texto(rodar):
    situacao, cabecalho, corpo = rodar()
    assert situacao == "NOVA"
    assert cabecalho["type"] == "Norma"
    assert cabecalho["description"] == "Concede passe livre."
    assert cabecalho["status"] == "draft"
    assert cabecalho["stale_after"].startswith("2027-03-16")
    assert cabecalho["sources"][0]["resource"] == REGISTRO.endereco
    assert "### Art. 1º\n\nÉ concedido passe livre." in corpo


def test_prazo_da_norma_vale_antes_da_conferencia(rodar):
    norma = NORMA.model_copy(update={"valida_ate": date(2026, 12, 31)})
    assert rodar(norma=norma)[1]["stale_after"].startswith("2027-01-01")


def test_converter_de_novo_nao_muda_nada(rodar):
    _, antes, _ = rodar()
    situacao, depois, _ = rodar()
    assert situacao == "IGUAL"
    assert depois == antes


def test_revisao_deixa_de_valer_quando_o_texto_muda(rodar):
    assert rodar(revisei=True)[1]["status"] == "stable"
    assert rodar()[1]["status"] == "stable"
    situacao, cabecalho, _ = rodar(PAGINA.replace("passe livre.", "passe livre a todos."))
    assert situacao == "MUDOU"
    assert cabecalho["status"] == "draft"
    assert len(cabecalho["verified"]) == 1  # a revisão antiga continua no histórico


def test_artigo_perdido_e_percebido(rodar):
    with pytest.raises(ErroDeEstrutura, match="depois do art. 1 veio o Art. 3º"):
        rodar(PAGINA.replace("Art. 2º", "Artigo segundo"))


def test_recorte_exige_todos_os_artigos(rodar):
    assert "### Art. 1º" not in rodar(norma=NORMA.model_copy(update={"artigos": ["2"]}))[2]
    with pytest.raises(ErroDeEstrutura, match="esperávamos"):
        rodar(norma=NORMA.model_copy(update={"artigos": ["2", "9"]}))


def test_alerta_entra_no_artigo_certo(rodar):
    alerta = {"artigos": ["2"], "texto": "O STF decidiu.", "fonte": "https://portal.stf.jus.br/"}
    norma = Norma(**NORMA.model_dump(exclude={"alertas"}), alertas=[alerta])
    artigo_2 = rodar(norma=norma)[2].split("### Art. 2º")[1].split("### Art. 3º")[0]
    assert "> **Alerta do IncluiLei.** O STF decidiu." in artigo_2


def test_alerta_diz_a_parte_e_o_paragrafo(rodar):
    pagina = PAGINA + "<p>Brasília, 29 de junho de 1994</p><p>ANEXO</p><p>REGULAMENTO</p>"
    pagina += "<p>Art. 1º Do anexo.</p><p>Art. 2º Do anexo também.</p>"
    alerta = {"artigos": ["2"], "texto": "O TST decidiu.", "fonte": "https://www.tst.jus.br/"}
    campos = NORMA.model_dump(exclude={"alertas"})
    with pytest.raises(ErroDeEstrutura, match="foi parar em"):  # há dois artigos 2
        rodar(pagina, Norma(**campos, alertas=[alerta]))
    alerta |= {"parte": "ANEXO", "paragrafo": "§ 1º"}
    corpo = rodar(pagina, Norma(**campos, alertas=[alerta]))[2]
    assert corpo.count("> **Alerta do IncluiLei, sobre o § 1º.** O TST decidiu.") == 1
    assert "O TST" in corpo.split("## ANEXO")[1]


def test_alerta_sem_artigo_e_recusado(rodar):
    alerta = {"artigos": ["9"], "texto": "Sumiu.", "fonte": "https://portal.stf.jus.br/"}
    norma = Norma(**NORMA.model_dump(exclude={"alertas"}), alertas=[alerta])
    with pytest.raises(ErroDeEstrutura, match="foi parar em"):
        rodar(norma=norma)


def test_correcao_fica_registrada_e_avisa_quando_nao_serve_mais(rodar):
    correcao = {
        "artigo": "2",
        "de": "Regulamento",
        "para": "O regulamento",
        "motivo": "Erro de digitação.",
        "fonte": "https://www.planalto.gov.br/",
    }
    norma = Norma(**NORMA.model_dump(exclude={"correcoes"}), correcoes=[correcao])
    _, cabecalho, corpo = rodar(norma=norma)
    assert "O regulamento." in corpo
    assert cabecalho["x-incluilei-correcoes"][0]["de"] == "Regulamento"
    with pytest.raises(ErroDeEstrutura, match="não serve mais"):
        rodar(PAGINA.replace("Regulamento", "O regulamento"), norma)


# ---------- A base de verdade ----------


@pytest.mark.skipif(not (PASTA_OKF / "index.md").is_file(), reason="rode o conversor antes")
def test_base_publicada_segue_o_okf():
    indice, lista = ler_arquivo(PASTA_OKF / "index.md")
    assert indice["okf_version"] == "0.3"
    for norma in carregar_normas():
        cabecalho, corpo = ler_arquivo(PASTA_OKF / "normas" / f"{norma.id}.md")
        assert cabecalho["type"] == "Norma"
        assert cabecalho["x-incluilei-urn"] == norma.urn
        assert f"](normas/{norma.id}.md)" in lista
        assert "<" not in corpo, f"sobrou marcação em {norma.id}"
        for artigo in norma.artigos:
            assert f"### Art. {artigo}" in corpo.replace("º", "")
