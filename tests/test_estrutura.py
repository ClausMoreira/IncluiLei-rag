"""Testes da estrutura das normas: cada artigo no seu lugar."""

import json

import pytest

from incluilei.estrutura import (
    ErroDeEstrutura,
    estruturar_ficha,
    estruturar_paragrafos,
    numero_do_artigo,
)

TOPO = [
    "Presidência da República",
    "LEI Nº 1.234, DE 2020",
    "Mensagem de veto",
    "Dispõe sobre algo.",
]


@pytest.mark.parametrize(
    ("linha", "esperado"),
    [
        ("Art. 1º É instituída", ("1", "Art. 1º", "É instituída")),
        ("Art.2º É", ("2", "Art. 2º", "É")),
        ("Art. 2º-A. É", ("2-A", "Art. 2º-A", "É")),
        ("Art. 10. A lei", ("10", "Art. 10", "A lei")),
        ("Art. 70-J. A renda", ("70-J", "Art. 70-J", "A renda")),
        ("Artigo 24", ("24", "Artigo 24", "")),
        ("Arts. 1º e 2º", None),
        ("O art. 5º diz", None),
    ],
)
def test_le_o_numero_do_artigo(linha, esperado):
    assert numero_do_artigo(linha) == esperado


def test_link_de_producao_de_efeitos_nao_e_ementa_nem_nome_de_capitulo():
    """A Lei 15.588/2026 repete esse link no topo e embaixo de cada capítulo."""
    norma = estruturar_paragrafos(
        ["LEI Nº 15.588, DE 2026", "Produção de efeitos", "Institui algo.", "CAPÍTULO IV"]
        + ["Produção de efeitos", "DO IMPOSTO SELETIVO", "Art. 1º Texto."]
    )
    assert norma.ementa == "Institui algo."
    assert norma.trechos[0].posicao == ["CAPÍTULO IV DO IMPOSTO SELETIVO"]


def test_separa_cabecalho_ementa_e_posicao():
    norma = estruturar_paragrafos(
        [
            *TOPO,
            "O PRESIDENTE DA REPÚBLICA faço saber",
            "CAPÍTULO I",
            "DISPOSIÇÕES GERAIS",
            "Seção I",
            "Do Objeto",
            "Art. 1º Texto um:",
            "I - inciso;",
            "CAPÍTULO II",
            "DOS DIREITOS,",
            "E DOS DEVERES",
            "Art. 2º Texto dois.",
            "Brasília, 1º de janeiro de 2020",
            "FULANO DE TAL",
        ]
    )
    assert norma.ementa == "Dispõe sobre algo."
    assert [(t.titulo, t.posicao, t.paragrafos) for t in norma.trechos] == [
        (
            "Art. 1º",
            ["CAPÍTULO I DISPOSIÇÕES GERAIS", "Seção I Do Objeto"],
            ["Texto um:", "I - inciso;"],
        ),
        ("Art. 2º", ["CAPÍTULO II DOS DIREITOS, E DOS DEVERES"], ["Texto dois."]),
    ]
    assert norma.fora[-1] == "FULANO DE TAL"


def test_artigo_de_outra_lei_entre_aspas_nao_vira_artigo_desta():
    norma = estruturar_paragrafos(
        [
            *TOPO,
            "Art. 1º O Código Civil passa a vigorar com o seguinte Capítulo:",
            "“CAPÍTULO III",
            "Da Tomada de Decisão Apoiada",
            "Art. 1.783-A. A tomada de decisão apoiada é...”",
            "Art. 2º Esta Lei entra em vigor.",
        ]
    )
    assert [t.artigo for t in norma.trechos] == ["1", "2"]
    assert norma.trechos[0].paragrafos[-1].startswith("> Art. 1.783-A.")


def test_aspas_que_a_pagina_esqueceu_de_fechar():
    norma = estruturar_paragrafos(
        [*TOPO, "Art. 1º Altera:", "“Art. 50. Texto", "§ 1º Mais", "Art. 2º Fim."]
    )
    assert [t.artigo for t in norma.trechos] == ["1", "2"]


def test_anexo_recomeca_a_numeracao():
    norma = estruturar_paragrafos(
        [
            *TOPO,
            "Art. 1º Fica aprovado o Regulamento.",
            "Brasília, 1º de janeiro de 2020",
            "ANEXO",
            "REGULAMENTO DO BENEFÍCIO",
            "CAPÍTULO I",
            "DO BENEFÍCIO",
            "Art. 1º O benefício é...",
        ]
    )
    assert norma.trechos[1].posicao == ["ANEXO REGULAMENTO DO BENEFÍCIO", "CAPÍTULO I DO BENEFÍCIO"]


def test_convencao_tem_preambulo_e_nome_nos_artigos():
    norma = estruturar_paragrafos(
        [
            *TOPO,
            "Art. 1º Promulga a Convenção.",
            "Brasília, 1º de janeiro de 2020",
            "CONVENÇÃO SOBRE OS DIREITOS",
            "DAS PESSOAS COM DEFICIÊNCIA",
            "Preâmbulo",
            "Os Estados Partes,",
            "Artigo 15",
            "Prevenção contra tortura,",
            "desumanos ou degradantes",
            "1. Nenhuma pessoa será submetida...",
        ]
    )
    assert [t.titulo for t in norma.trechos] == [
        "Art. 1º",
        "Preâmbulo",
        "Artigo 15: Prevenção contra tortura, desumanos ou degradantes",
    ]
    assert norma.trechos[2].posicao == ["CONVENÇÃO SOBRE OS DIREITOS DAS PESSOAS COM DEFICIÊNCIA"]


def test_pagina_sem_artigos_e_recusada():
    with pytest.raises(ErroDeEstrutura, match="nenhum artigo"):
        estruturar_paragrafos(["Página em manutenção"])


# ---------- Ficha do Congresso ----------


def dispositivo(tipo: str, *versoes: dict, partes=None) -> dict:
    endereco = f"https://normas.leg.br/?urn=urn:lex:br:federal:tipo.dispositivo:{tipo}"
    no = {"legislationType": {"@id": endereco}, "workExample": list(versoes)}
    return no | ({"hasPart": partes} if partes else {})


def versao(nome: str = "", texto: str = "", tipo: str = "Original_Version", **campos) -> dict:
    return {"name": nome, "text": texto, "legislationType": tipo} | campos


def test_ficha_usa_a_versao_em_vigor_e_guarda_a_decisao_do_stf():
    antiga = {"legislationLegalForce": "NotInForce"}
    decisao = {
        "publisherNote": "Foi declarada a inconstitucionalidade de <i>severa</i>.",
        "legislationConsolidates": {
            "@id": "https://normas.leg.br/?urn=urn:lex:br:supremo.tribunal.federal:acordao;adi:2026-08-03;7779"
        },
    }
    partes = [
        dispositivo("caput", versao(texto="Ficam <b>reduzidas</b>:")),
        dispositivo(
            "inciso",
            versao("I –", "texto velho;", **antiga),
            versao("I –", "deficiência severa;", "Court_Decision_Version", **decisao),
        ),
        dispositivo("inciso", versao("II –", "deixou de existir", **antiga)),
    ]
    artigo = dispositivo("artigo", versao("Art. 149."), partes=partes)
    secao = dispositivo("secao", versao("Seção VII", "Dos Automóveis"), partes=artigo)
    norma = estruturar_ficha(json.dumps({"hasPart": secao}).encode())
    trecho = norma.trechos[0]
    assert (trecho.titulo, trecho.posicao) == ("Art. 149", ["Seção VII Dos Automóveis"])
    assert trecho.paragrafos == ["Ficam reduzidas:", "I – deficiência severa;"]
    assert trecho.decisoes == [
        "STF, ADI 7.779, 03/08/2026: Foi declarada a inconstitucionalidade de severa."
    ]


def test_ficha_com_o_tipo_escrito_por_extenso():
    artigo = {"legislationType": "Artigo", "workExample": versao("Art. 1º")}
    assert estruturar_ficha(json.dumps({"hasPart": artigo}).encode()).trechos[0].artigo == "1"


def test_ficha_sem_artigos_e_recusada():
    with pytest.raises(ErroDeEstrutura, match="nenhum artigo"):
        estruturar_ficha(b'{"hasPart": []}')
