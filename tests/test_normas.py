"""Testes da lista de normas."""

from datetime import date
from typing import get_args

import pytest
from pydantic import ValidationError

from incluilei.normas import Assunto, Norma, avisos, carregar_normas

LBI = {
    "tipo": "lei",
    "numero": "13.146",
    "data": date(2015, 7, 6),
    "nome": "Lei Brasileira de Inclusão",
    "assunto": "regras-gerais",
    "url": "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13146.htm",
    "conferida_em": date(2026, 12, 16),
}


def test_lista_real_cobre_todos_os_assuntos():
    assert {norma.assunto for norma in carregar_normas()} == set(get_args(Assunto))


def test_identificadores_saem_dos_campos():
    norma = Norma(**LBI)
    assert norma.id == "lei-13146-2015"
    assert norma.citacao == "Lei nº 13.146/2015"
    assert norma.titulo == "LEI 13.146"
    assert norma.urn == "urn:lex:br:federal:lei:2015-07-06;13146"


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
        {"conferida_em": None},
    ],
)
def test_norma_com_erro_e_recusada(mudanca):
    with pytest.raises(ValidationError):
        Norma(**(LBI | mudanca))


def test_norma_repetida_e_recusada(tmp_path):
    campos = LBI | {"data": "2015-07-06", "conferida_em": "2026-12-16"}
    bloco = "[[norma]]\n" + "\n".join(f"{campo} = {valor!r}" for campo, valor in campos.items())
    arquivo = tmp_path / "normas.toml"
    arquivo.write_text(f"{bloco}\n\n{bloco}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="lei-13146-2015"):
        carregar_normas(arquivo)


def test_aviso_muda_quando_o_prazo_acaba():
    norma = Norma(**LBI, valida_ate=date(2026, 12, 31))
    assert avisos(norma, date(2026, 12, 31)) == ["Vale até 31/12/2026."]
    assert avisos(norma, date(2027, 1, 1)) == ["Valeu até 31/12/2026."]


def test_avisa_quando_a_norma_ainda_nao_vale():
    norma = Norma(**LBI, vigora_desde=date(2026, 12, 26))
    assert avisos(norma, date(2026, 12, 25)) == ["Só vale a partir de 26/12/2026."]
    assert avisos(norma, date(2026, 12, 26)) == []


def test_avisa_quando_a_comparacao_com_o_planalto_fica_antiga():
    norma = Norma(**LBI)
    assert avisos(norma, date(2027, 3, 16)) == []
    assert "Compare de novo" in avisos(norma, date(2027, 3, 17))[0]


def test_lista_real_avisa_sobre_o_ipi_e_o_stf():
    normas = {norma.id: norma for norma in carregar_normas()}
    assert normas["lei-8989-1995"].valida_ate == date(2026, 12, 31)
    assert normas["lei-complementar-214-2025"].alertas[0].artigos == ["149", "150"]
    assert normas["decreto-9508-2018"].alertas[0].artigos == ["3", "4"]
    assert [a.artigos for a in normas["lei-8112-1990"].alertas] == [["5"], ["98"]]


def test_lista_real_avisa_sobre_o_que_a_quarta_revisao_achou():
    normas = {norma.id: norma for norma in carregar_normas()}
    assert normas["lei-15588-2026"].vigora_desde == date(2027, 2, 2)
    assert normas["lei-8213-1991"].alertas[0].paragrafo == "§ 1º"
    assert [a.parte for a in normas["decreto-6214-2007"].alertas] == ["ANEXO", ""]
    for antigo in ("decreto-3298-1999", "decreto-5296-2004"):
        assert "14.768/2023" in normas[antigo].alertas[0].texto


def test_paragrafo_do_alerta_segue_o_jeito_da_lei():
    alerta = {"artigos": ["93"], "texto": "Aviso.", "fonte": "https://www.tst.jus.br/"}
    Norma(**LBI, alertas=[alerta | {"paragrafo": "§ 1º"}])
    with pytest.raises(ValidationError):
        Norma(**LBI, alertas=[alerta | {"paragrafo": "par. 1"}])
