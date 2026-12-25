"""Conclusões da leitura (brief 035), com textos inventados."""

import json

import pytest

from claw_precedentes import leitura
from claw_precedentes.leitura import itens_cancelados, motivo_sem_tese, repercussao_geral_negada
from claw_precedentes.vocabulario import PASTA

LISTA_SEM = "Sem repercussão geral (lista de teses)"
LISTA_COM = "Com repercussão geral (lista de teses)"


@pytest.mark.parametrize(
    ("especie", "literal", "campos", "esperado"),
    [
        ("TEMA_RG", LISTA_SEM, None, True),
        ("TEMA_RG", LISTA_COM, {}, False),
        (
            "TEMA_RG",
            "Trânsito em Julgado - 01/01/2026",
            {"campos": {"Repercussão geral:": "Não há repercussão geral (questão inventada)"}},
            True,
        ),
        ("TEMA_RG", "Afetado", {"campos": {"Repercussão geral:": "Há repercussão geral"}}, False),
        ("TEMA_RG", None, {"campos": {"Repercussão geral:": None}}, False),
        ("SUMULA", LISTA_SEM, None, False),
    ],
)
def test_repercussao_geral_negada(
    especie: str, literal: str | None, campos: dict[str, object] | None, esperado: bool
) -> None:
    assert repercussao_geral_negada(especie, literal, campos) is esperado


def _motivo(texto: str, tipo: str = "TESE") -> str | None:
    return motivo_sem_tese("TRT99:IRDR:1", tipo, "sha256:0", texto)


def test_cada_prefixo_marca() -> None:
    tabela = json.loads((PASTA / "textos_sem_tese.json").read_text(encoding="utf-8"))
    for entrada in tabela["prefixos"]:
        texto = entrada["prefixo"].upper().replace(" ", " \n ") + " o resto inventado."
        assert _motivo(texto) is not None, entrada["prefixo"]


@pytest.mark.parametrize("texto", [".", "-", "0000000-00.2024.5.99.0000", " \n"])
def test_texto_sem_letra(texto: str) -> None:
    assert _motivo(texto) == leitura._tabela_sem_tese()["sem_conteudo"]


@pytest.mark.parametrize(
    "texto",
    [
        "O recurso prejudicado por fato inventado não gera custas.",
        "É inadmissível a prova inventada.",
        "A extinção sem resolução do mérito não impede nova ação inventada.",
        "Tese válida. Quanto ao mais, não admitido o recurso.",
    ],
)
def test_tese_legitima_nao_e_marcada(texto: str) -> None:
    assert _motivo(texto) is None


def test_so_vale_para_tese() -> None:
    assert _motivo("Não admitido.", "QUESTAO") is None
    assert _motivo("Não admitido.", "ENUNCIADO") is None
    assert motivo_sem_tese("X", None, None, None) is None


def test_registro_conferido_so_com_o_mesmo_texto(monkeypatch: pytest.MonkeyPatch) -> None:
    tabela = {
        "prefixos": (),
        "sem_conteudo": "x",
        "registros": {("TRT99:IRDR:9", "sha256:a"): "caso inventado"},
    }
    monkeypatch.setattr(leitura, "_tabela_sem_tese", lambda: tabela)
    assert motivo_sem_tese("TRT99:IRDR:9", "TESE", "sha256:a", "Texto.") == "caso inventado"
    assert motivo_sem_tese("TRT99:IRDR:9", "TESE", "sha256:b", "Texto.") is None
    assert motivo_sem_tese("TRT99:IRDR:8", "TESE", "sha256:a", "Texto.") is None


def _itens(marca: str, texto: str = "") -> list[tuple[str, str | None, bool]]:
    return [
        (i.item, i.alinea, i.no_texto_vigente)
        for i in itens_cancelados({"cabecalho": marca}, None, texto)
    ]


@pytest.mark.parametrize(
    ("marca", "esperado"),
    [
        ("(cancelado o item II em razão de lei inventada)", [("II", None)]),
        ("(cancelados os itens I e III)", [("I", None), ("III", None)]),
        ("(item I cancelado por lei inventada)", [("I", None)]),
        ("* Item IV da Súmula nº 99 cancelado por perda de objeto.", [("IV", None)]),
        (
            "(itens I, II, VI, alínea “b”, e item X cancelados por lei inventada)",
            [("I", None), ("II", None), ("VI", "b"), ("X", None)],
        ),
        (
            "(alterado o item I, atualizado o item II e cancelado o item III, modulando-se)",
            [("III", None)],
        ),
        ("(cancelado o item II e conferida nova redação)", [("II", None)]),
        ("(cancelada. Convertido o item I no item II da Súmula nº 99)", []),
        ("(item II da Súmula nº 99 cancelada)", []),
        ("(inserido o item II)", []),
        ("(cancelada)", []),
    ],
)
def test_formas_de_item_cancelado(marca: str, esperado: list[tuple[str, str | None]]) -> None:
    assert [(i, a) for i, a, _ in _itens(marca)] == esperado


def test_item_ainda_no_texto() -> None:
    texto = "I - Primeiro item.\nII - Segundo: a) uma coisa; b) outra coisa.\nIII - Terceiro."
    assert _itens("(cancelado o item I)", texto) == [("I", None, True)]
    assert _itens("(cancelado o item IV)", texto) == [("IV", None, False)]
    assert _itens("(cancelado o item II, alínea b)", texto) == [("II", "b", True)]
    assert _itens("(cancelado o item II, alínea c)", texto) == [("II", "c", False)]
    assert _itens("(cancelado o item III, alínea b)", texto) == [("III", "b", False)]
    corrido = "TÍTULO INVENTADO. I *- Primeiro item, do art. 5º, II, da lei. III – Terceiro."
    assert _itens("(cancelados os itens I e III)", corrido) == [
        ("I", None, True),
        ("III", None, True),
    ]
    assert _itens("(cancelado o item II)", corrido) == [("II", None, False)]


def test_fontes_na_ordem_e_sem_repetir() -> None:
    campos = {
        "cabecalho": "SUM-9 TÍTULO (cancelado o item I) - Res. 1/2020",
        "documento_pangea": {"observacao": "Item I cancelado; cancelado o item V."},
    }
    achados = itens_cancelados(campos, "(cancelado o item II)", None)
    assert [(i.item, i.marca) for i in achados] == [
        ("I", "cancelado o item I"),
        ("II", "cancelado o item II"),
        ("V", "cancelado o item V"),
    ]
    assert itens_cancelados(None, None, None) == []
