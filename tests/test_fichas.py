"""Testes das fichas. O mais importante: uma ficha que diz algo fora da lei não passa."""

import pytest

from incluilei.fichas import (
    ErroNaFicha,
    Ficha,
    Prova,
    Regra,
    carregar_fichas,
    conferir_numeros,
    localizar,
    montar,
    numeros,
)
from incluilei.normas import carregar_normas
from incluilei.okf import PASTA_OKF, foi_revisado, gravar, ler_arquivo, montar_arquivo

CORPO = """# Decreto

## CAPÍTULO I

### Art. 2º

O prazo é de trinta dias.

### Art. 2º-A

O benefício é garantido:

I - à pessoa com deficiência;

II - ao idoso, quando:

a) tiver 65 (sessenta e cinco) anos;

§ 1º O valor é de um salário mínimo.

I - sem desconto algum;

Parágrafo único. Nada mais se exige.

> **Decisão registrada pelo Congresso.** O STF afastou o limite.

> **Alerta do IncluiLei.** Em resumo, não há mais limite.

## ANEXO REGULAMENTO

### Art. 2º

O anexo também tem um artigo dois.
"""


@pytest.fixture
def normas(tmp_path):
    cabecalho = {"x-incluilei-citacao": "Decreto nº 1/2020", "stale_after": "2027-01-01"}
    (tmp_path / "decreto-1.md").write_text(montar_arquivo(cabecalho, CORPO), encoding="utf-8")
    return tmp_path


def prova(artigo: str, trecho: str) -> Prova:
    return Prova(norma="decreto-1", artigo=artigo, trecho=trecho)


def ficha(*regras: Regra) -> Ficha:
    return Ficha(
        id="teste",
        titulo="Teste",
        descricao="Uma ficha de teste.",
        assunto="beneficios",
        perguntas=["Funciona?"],
        regra=list(regras),
        fora=["O resto."],
    )


@pytest.mark.parametrize(
    ("artigo", "trecho", "local"),
    [
        ("2", "O prazo é de trinta dias", "art. 2º"),
        ("2-A", "O benefício é garantido", "art. 2º-A"),
        ("2-A", "à pessoa com deficiência", "art. 2º-A, inciso I"),
        ("2-A", "tiver 65 (sessenta e cinco) anos", "art. 2º-A, inciso II, alínea a"),
        ("2-A", "O valor é de um salário mínimo", "art. 2º-A, § 1º"),
        ("2-A", "sem desconto algum", "art. 2º-A, § 1º, inciso I"),
        ("2-A", "Nada mais se exige", "art. 2º-A, parágrafo único"),
        ("2-A", "O STF afastou o limite", "art. 2º-A, decisão do STF"),
        ("2-A", "não há mais limite", "art. 2º-A, alerta do IncluiLei"),
        ("2", "O anexo também tem um artigo dois", "anexo, art. 2º"),
    ],
)
def test_descobre_o_lugar_exato_do_trecho(normas, artigo, trecho, local):
    assert localizar(prova(artigo, trecho), normas).local == f"Decreto nº 1/2020, {local}"


def test_inciso_vem_com_a_frase_que_o_introduz(normas):
    assert localizar(prova("2-A", "à pessoa com deficiência"), normas).contexto == (
        "O benefício é garantido:"
    )
    assert localizar(prova("2-A", "O valor é de um salário mínimo"), normas).contexto == ""


@pytest.mark.parametrize(
    "invalida",
    [
        prova("2", "O prazo é de sessenta dias"),  # a lei não diz isso
        prova("2-A", "O prazo é de trinta dias"),  # diz, mas em outro artigo
        Prova(norma="lei-inventada", artigo="1", trecho="qualquer trecho"),
    ],
)
def test_trecho_que_nao_esta_na_lei_e_recusado(normas, invalida):
    with pytest.raises(ErroNaFicha):
        localizar(invalida, normas)


def test_entende_numeros_por_extenso():
    assert {"25", "2", "90"} <= numeros("vinte e cinco anos, dois salários e noventa dias")
    assert {"1.000", "200.000"} <= numeros("até 1.000 empregados e R$ 200.000,00")


def test_numero_que_nao_esta_no_trecho_e_recusado():
    certa = Regra(texto="O prazo é de 30 dias.", provas=[prova("2", "O prazo é de trinta dias")])
    conferir_numeros(certa)
    with pytest.raises(ErroNaFicha, match="60"):
        conferir_numeros(certa.model_copy(update={"texto": "O prazo é de 60 dias."}))


def test_ficha_nao_pode_esquecer_a_decisao_do_stf(normas):
    regra = Regra(texto="Vale para a pessoa.", provas=[prova("2-A", "à pessoa com deficiência")])
    decisao = Regra(texto="Não há limite.", provas=[prova("2-A", "O STF afastou o limite")])
    with pytest.raises(ErroNaFicha, match="decisão do STF"):
        montar(ficha(regra), normas)
    cabecalho, corpo = montar(ficha(regra, decisao), normas)
    assert "- Não há limite. [^f2]" in corpo
    assert cabecalho["sources"][1]["title"].endswith("decisão do STF")
    assert cabecalho["stale_after"] == "2027-01-01"


def test_decisao_de_um_artigo_nao_serve_para_outro(tmp_path):
    corpo = "# Lei\n\n### Art. 1º\n\nTexto do primeiro.\n\n> **Alerta do IncluiLei.** Decisão um.\n"
    corpo += "\n### Art. 2º\n\nTexto do segundo.\n\n> **Alerta do IncluiLei.** Decisão dois.\n"
    cabecalho = {"x-incluilei-citacao": "Lei nº 1/2020", "stale_after": "2027-01-01"}
    (tmp_path / "lei-1.md").write_text(montar_arquivo(cabecalho, corpo), encoding="utf-8")
    provas = [
        Prova(norma="lei-1", artigo="1", trecho="Texto do primeiro"),
        Prova(norma="lei-1", artigo="1", trecho="Decisão um."),
        Prova(norma="lei-1", artigo="2", trecho="Texto do segundo"),
    ]
    with pytest.raises(ErroNaFicha, match="art. 2º"):
        montar(ficha(Regra(texto="Vale.", provas=provas)), tmp_path)
    provas.append(Prova(norma="lei-1", artigo="2", trecho="Decisão dois."))
    montar(ficha(Regra(texto="Vale.", provas=provas)), tmp_path)


def test_alerta_de_um_paragrafo_so_obriga_quem_cita_o_paragrafo(tmp_path):
    corpo = "# Lei\n\n### Art. 93\n\nA cota vale para todos.\n\n§ 1º A dispensa tem regra.\n\n"
    corpo += "§ 10. Outro assunto aqui.\n\n"
    corpo += "> **Alerta do IncluiLei, sobre o § 1º.** O TST decidiu assim.\n"
    cabecalho = {"x-incluilei-citacao": "Lei nº 1/2020", "stale_after": "2027-01-01"}
    (tmp_path / "lei-1.md").write_text(montar_arquivo(cabecalho, corpo), encoding="utf-8")

    def com(*trechos):
        provas = [Prova(norma="lei-1", artigo="93", trecho=trecho) for trecho in trechos]
        return montar(ficha(Regra(texto="Vale.", provas=provas)), tmp_path)

    com("A cota vale para todos")
    com("Outro assunto aqui")
    with pytest.raises(ErroNaFicha, match="alerta sobre Lei nº 1/2020, art. 93, § 1º"):
        com("A dispensa tem regra")
    com("A dispensa tem regra", "O TST decidiu assim")


def test_ficha_precisa_dizer_quando_a_norma_comeca_a_valer(tmp_path):
    cabecalho = {"x-incluilei-citacao": "Lei nº 1/2020", "stale_after": "2027-01-01"}
    cabecalho["x-incluilei-vigora-desde"] = "2026-12-26"
    corpo = "# Lei\n\n### Art. 1º\n\nTodos têm direito.\n"
    (tmp_path / "lei-1.md").write_text(montar_arquivo(cabecalho, corpo), encoding="utf-8")
    provas = [Prova(norma="lei-1", artigo="1", trecho="Todos têm direito")]
    with pytest.raises(ErroNaFicha, match="26/12/2026"):
        montar(ficha(Regra(texto="Todos têm direito.", provas=provas)), tmp_path)
    montar(ficha(Regra(texto="Vale a partir de 26/12/2026.", provas=provas)), tmp_path)
    with pytest.raises(ErroNaFicha, match="número sem prova"):
        montar(ficha(Regra(texto="Vale a partir de 27/12/2026.", provas=provas)), tmp_path)


def test_mudar_o_texto_da_ficha_derruba_a_revisao(normas, tmp_path):
    destino = tmp_path / "teste.md"
    regra = Regra(texto="O prazo é de 30 dias.", provas=[prova("2", "O prazo é de trinta dias")])
    gravar(destino, *montar(ficha(regra), normas), "teste", revisei=True)
    assert foi_revisado(destino)
    dados, corpo = ler_arquivo(destino)
    dados["verified"][0]["at"] = "2020-01-01T00:00:00-03:00"  # revisão antiga
    destino.write_text(montar_arquivo(dados, corpo), encoding="utf-8")
    outra = regra.model_copy(update={"texto": "São 30 dias de prazo."})
    assert gravar(destino, *montar(ficha(outra), normas), "teste") == "MUDOU"
    assert not foi_revisado(destino)


# ---------- As fichas de verdade ----------


@pytest.mark.skipif(not (PASTA_OKF / "index.md").is_file(), reason="rode o conversor antes")
@pytest.mark.parametrize("real", carregar_fichas(), ids=lambda f: f.id)
def test_ficha_real_bate_com_a_lei(real):
    montar(real, PASTA_OKF / "normas")


def test_fichas_reais_cobrem_todos_os_assuntos():
    assert {f.assunto for f in carregar_fichas()} == {n.assunto for n in carregar_normas()}
