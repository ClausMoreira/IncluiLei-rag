"""Testes do leitor de páginas. Cada caso veio de uma página real."""

import pytest

from incluilei.leitura import decodificar, ler_paragrafos, limpar


def test_le_paginas_antigas_com_acentos():
    assert decodificar("isenção".encode("windows-1252")) == "isenção"
    assert decodificar("isenção".encode()) == "isenção"


@pytest.mark.parametrize(
    "marca", ["strike", "s", "del", 'span style="text-decoration: line-through"']
)
def test_texto_riscado_fica_de_fora(marca):
    fim = marca.split()[0]
    html = f"<p><{marca}>I - regra antiga;</{fim}></p><p>I - regra nova;</p>"
    assert ler_paragrafos(html) == ["I - regra nova;"]


def test_riscado_vale_para_tudo_o_que_esta_dentro():
    html = (
        "<strike><p>Regra <b>antiga</b></p><table><tr><td>a</td></tr></table></strike><p>Nova</p>"
    )
    assert ler_paragrafos(html) == ["Nova"]


def test_artigo_revogado_mantem_o_rotulo():
    html = (
        "<p><strike>Art. 37. Fica...</strike> <a>(Revogado pelo Decreto nº 9.508)</a></p>"
        "<p><strike>§ 1<sup>o</sup> O candidato...</strike> (Revogado pelo Decreto nº 9.508)</p>"
    )
    assert ler_paragrafos(html) == [
        "Art. 37. (Revogado pelo Decreto nº 9.508)",
        "§ 1º (Revogado pelo Decreto nº 9.508)",
    ]


def test_redacao_nova_na_mesma_linha_nao_ganha_rotulo_antigo():
    html = "<p><strike>I - antigo;</strike> II - novo; (Incluído pela Lei nº 1)</p>"
    assert ler_paragrafos(html) == ["II - novo; (Incluído pela Lei nº 1)"]


def test_ordinal_riscado_por_engano_continua_valendo():
    html = "<p>§ 2 <s> º </s> Por ocasião do Decreto n <s>º</s> 7.999</p><p><s>§ 3 º Antigo</s></p>"
    assert ler_paragrafos(html) == ["§ 2º Por ocasião do Decreto nº 7.999"]


@pytest.mark.parametrize(
    ("original", "esperado"),
    [
        ("Art. 1\n <u><sup>\n o </sup></u>&nbsp; O benefício", "Art. 1º O benefício"),
        ("Decretos n<sup>o</sup><sup>s</sup> 1.744", "Decretos nºs 1.744"),
        ("Lei n <sup>o</sup> 8.742 , de 1993", "Lei nº 8.742, de 1993"),
        ("Lei no 10.048 e Leis nos 10.048", "Lei nº 10.048 e Leis nºs 10.048"),
        ("No prazo de 1 ano, no 5.000 metros", "No prazo de 1 ano, no 5.000 metros"),
        ("até 200 empregados ..........2%;", "até 200 empregados: 2%;"),
        ("“Art. 135. .................” (NR)", "“Art. 135. (...)” (NR)"),
        ("e&#769; opcional", "é opcional"),
        ("###LEI-008899-290694@@@LEI Nº 8.899", "LEI Nº 8.899"),
    ],
)
def test_arruma_a_escrita_sem_trocar_palavras(original, esperado):
    assert ler_paragrafos(f"<p>{original}</p>") == [esperado]


def test_limpar_nao_mexe_em_texto_comum():
    texto = "§ 1º A renda mensal de 1/4 (um quarto), prevista no inciso I, é de R$ 405,25."
    assert limpar(texto) == texto


def test_tabela_mantem_cada_numero_ligado_ao_titulo():
    html = """<table>
      <tr><td colspan="3"><p>MULHER</p></td></tr>
      <tr><td rowspan="2">TEMPO</td><td colspan="2">MULTIPLICADORES</td></tr>
      <tr><td>Para 20</td><td>Para 24</td></tr>
      <tr><td>De 20 anos</td><td>1,00</td><td>1,20</td></tr>
    </table>"""
    assert ler_paragrafos(html) == [
        "MULHER\n\n"
        "| TEMPO | MULTIPLICADORES Para 20 | MULTIPLICADORES Para 24 |\n"
        "| --- | --- | --- |\n"
        "| De 20 anos | 1,00 | 1,20 |"
    ]


def test_tabela_que_so_organiza_a_pagina_vira_texto():
    html = "<table><tr><td>Texto compilado</td><td>Dispõe sobre algo.</td></tr></table>"
    assert ler_paragrafos(html) == ["Texto compilado", "Dispõe sobre algo."]
