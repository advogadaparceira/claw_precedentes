"""Quem compara é o código: confirma, lacuna, diverge ou não serve."""

from dataclasses import replace
from pathlib import Path

import pytest

from claw_precedentes.verificacao import comparacao
from claw_precedentes.verificacao.comparacao import CONFIRMA, DIVERGE, LACUNA, NAO_SERVE, NoBanco
from claw_precedentes.verificacao.extracao import Lido
from tests.verificacao.apoio import QUESTAO, TESE, criar_banco, por_enunciado

LIDO = Lido("STF", "tema", "9001", "RE 9.900.001", "14/10/2026", True, TESE)
BANCO = NoBanco(
    "STF:TEMA_RG:9001",
    "TEMA_RG",
    TESE,
    "TESE",
    "Acórdão de mérito publicado - Publicado em: 20/11/2026",
    frozenset({"9900001"}),
    {3: "2026-11-20"},
)


def test_le_do_banco_processo_situacao_e_data(tmp_path: Path) -> None:
    conexao, exec_id = criar_banco(tmp_path)
    por_enunciado(conexao, tmp_path, exec_id, situacao=BANCO.situacao)
    banco = comparacao.procurar(conexao, tmp_path, LIDO)
    assert banco is not None and not banco.tem_tese
    assert (banco.texto, banco.processos, banco.datas) == (QUESTAO, BANCO.processos, BANCO.datas)
    conexao.close()


def test_confirma_com_diferenca_so_de_pontuacao_e_numeracao() -> None:
    sem_numeros = TESE.replace("1. ", "").replace("2. ", "").replace("papel.", "papel;")
    assert comparacao.comparar(replace(LIDO, tese=sem_numeros), BANCO).tipo == CONFIRMA
    colados = "Vale a isenção para:a) barco de papel;b) pipa."
    citada = replace(LIDO, tese="Vale a isenção para: a) barco de papel; b) pipa.")
    assert comparacao.comparar(citada, replace(BANCO, texto=colados)).tipo == CONFIRMA
    letra = "Vale a isenção para a) barco de papel e b) pipa."
    guardada = "Vale a isenção paraa) barco de papel eb) pipa.".replace("paraa)", "para a)")
    assert comparacao.diferencas_de_texto(letra, guardada)[1] == []
    primeira = TESE.split(" 2. ")[0]
    assert comparacao.comparar(replace(LIDO, tese=primeira), BANCO).tipo == CONFIRMA


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        (TESE.replace("inconstitucional", "constitucional"), "constitucional"),
        (TESE.replace("papel", "papelão"), "papelão"),
        (TESE.split(" 2. ")[0], "isenção"),
    ],
)
def test_palavra_diferente_diverge(texto: str, motivo: str) -> None:
    resultado = comparacao.comparar(LIDO, replace(BANCO, texto=texto))
    assert resultado.tipo == DIVERGE and motivo in resultado.motivos[0]


def test_lacunas() -> None:
    sem_tese = replace(BANCO, texto=QUESTAO, texto_tipo="QUESTAO")
    assert comparacao.comparar(LIDO, sem_tese).tipo == LACUNA
    assert comparacao.comparar(replace(LIDO, tese=""), sem_tese).tipo == LACUNA
    assert comparacao.comparar(replace(LIDO, tese=""), replace(BANCO, situacao="Afetado")).tipo == (
        LACUNA
    )
    assert comparacao.comparar(LIDO, None).tipo == LACUNA


def test_mesmo_numero_em_dois_tribunais_nao_serve() -> None:
    do_stj = replace(LIDO, processo="REsp 8.800.002")
    resultado = comparacao.comparar(do_stj, BANCO)
    assert resultado.tipo == NAO_SERVE and "processo" in resultado.motivos[0]
    assert comparacao.comparar(do_stj, None).tipo == NAO_SERVE
    assert comparacao.comparar(replace(LIDO, processo=""), BANCO).tipo == NAO_SERVE
    assert comparacao.comparar(replace(LIDO, tribunal=""), BANCO).tipo == NAO_SERVE


def test_situacao_e_data() -> None:
    boletim = replace(
        LIDO, situacao="Acórdão de mérito publicado", data_situacao="18/08/2026", tese=""
    )
    resultado = comparacao.comparar(boletim, BANCO)
    assert resultado.tipo == DIVERGE and "2026-08-18" in resultado.motivos[0]
    cancelado = replace(BANCO, situacao="Cancelado")
    assert comparacao.comparar(LIDO, cancelado).tipo == DIVERGE
    transito = replace(boletim, situacao="Trânsito em julgado", data_situacao="")
    assert comparacao.comparar(transito, BANCO).tipo == DIVERGE


def test_pagina_mais_antiga_que_o_banco_nao_e_divergencia() -> None:
    pendente = replace(LIDO, julgado=False, tese="")
    assert comparacao.comparar(pendente, BANCO).tipo == NAO_SERVE
    assert comparacao.comparar(pendente, replace(BANCO, situacao="Afetado")).tipo == CONFIRMA


def test_letras_trocadas_no_pdf_nao_sao_divergencia() -> None:
    trocada = replace(LIDO, tese=TESE.replace("inconstitucional", "inconsƟtucional"))
    assert comparacao.comparar(trocada, BANCO).tipo == CONFIRMA


@pytest.mark.parametrize(
    ("situacao", "ponto"),
    [
        ("Cancelado", 0),
        ("Afetado", 1),
        ("Acórdão de Repercussão Geral publicado - Publicado em: 01/02/2023", 1),
        ("Mérito julgado", 2),
        ("Acórdão Publicado - RE Pendente", 3),
        ("Trânsito em Julgado - 10/12/2025", 4),
        ("Sem repercussão geral (lista de teses)", 5),
        ("Desafetação", None),
        (None, None),
    ],
)
def test_estagio(situacao: str | None, ponto: int | None) -> None:
    assert comparacao.estagio(situacao) == ponto
