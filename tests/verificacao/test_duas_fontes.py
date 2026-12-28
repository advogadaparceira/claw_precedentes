"""A tese só é gravada quando duas fontes independentes a transcrevem igual."""

import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest

from claw_precedentes import registro
from claw_precedentes.verificacao import duas_fontes
from claw_precedentes.verificacao.comparacao import no_banco
from claw_precedentes.verificacao.duas_fontes import Transcricao, decidir
from claw_precedentes.verificacao.extracao import Lido
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf
from tests.verificacao.apoio import QUESTAO, boletim_pdf, criar_banco, por_enunciado

EXT = "STF:TEMA_RG:9001"
DO_BOLETIM = "E inconstitucional a cobranca de taxa sobre barco de papel."
COM_ACORDAO = "Acórdão de mérito publicado"
TJBA, TRT3 = "Informativo NUGEPNAC do TJBA", "Boletim de Precedentes do TRT3"
BOLETIM = "https://www.tjba.jus.br/nugep/2026/Informativo-15-NUGEPNAC-2026.pdf"


def _lida(veiculo: str, tese: str = DO_BOLETIM, processo: str = "RE 9900001") -> Transcricao:
    lido = Lido("STF", "tema", "9001", processo, julgado=True, tese=tese)
    return Transcricao(veiculo, veiculo != "Conjur", f"https://{len(veiculo)}.invalid/", lido, True)


class _Cena:
    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self.conexao, self.exec_id = criar_banco(pasta)

    def por(self, **campos: Any) -> None:
        por_enunciado(self.conexao, self.pasta, self.exec_id, **campos)

    def decidir(self, *lidas: Transcricao) -> duas_fontes.Decisao:
        banco = no_banco(self.conexao, self.pasta, EXT)
        assert banco is not None
        return decidir(banco, list(lidas))

    def gravar(self, segunda: str = DO_BOLETIM, pdf: bytes | None = None) -> duas_fontes.Resumo:
        conferencias = {
            (url, veiculo): {
                "resultado": "LACUNA",
                "veiculo": veiculo,
                "url": url,
                "external_id": EXT,
                "campos": _lida(veiculo, tese).lido.campos(),
            }
            for veiculo, url, tese in (
                (TJBA, BOLETIM, DO_BOLETIM),
                (TRT3, "https://portal.trt3.jus.br/b.pdf", segunda),
            )
        }
        pedido = httpx.Request("GET", BOLETIM)
        conteudo = boletim_pdf() if pdf is None else pdf
        return duas_fontes.gravar(
            self.conexao,
            self.pasta,
            conferencias,
            lambda url: httpx.Response(200, content=conteudo, request=pedido),
            self.exec_id,
        )

    def versoes(self) -> list[tuple[Any, ...]]:
        return [tuple(v) for v in self.conexao.execute("SELECT * FROM versao_enunciado")]


@pytest.fixture
def cena(tmp_path: Path) -> Iterator[_Cena]:
    nova = _Cena(tmp_path)
    yield nova
    nova.conexao.close()


def test_duas_fontes_iguais_gravam_a_letra_do_boletim(cena: _Cena) -> None:
    cena.por(situacao=COM_ACORDAO)
    antes = cena.versoes()
    origem = f"Tese do STF, transcrita no {TJBA} e no {TRT3}"
    assert cena.gravar().gravadas == {EXT: origem}
    banco = no_banco(cena.conexao, cena.pasta, EXT)
    assert banco is not None and banco.tem_tese and banco.texto == DO_BOLETIM
    assert banco.campos["origem"] == origem and banco.campos["url_pagina"] == BOLETIM
    assert cena.versoes()[: len(antes)] == antes
    assert duas_fontes.gravadas(cena.conexao) == [EXT]
    depois = cena.versoes()
    assert cena.gravar().recusadas == {EXT: "o banco já tem a tese"}
    assert cena.versoes() == depois


def test_acento_e_pontuacao_nao_fazem_texto_diferente(cena: _Cena) -> None:
    cena.por(situacao=COM_ACORDAO)
    com_acento = "É inconstitucional a cobrança de taxa, sobre barco de papel"
    assert cena.decidir(_lida(TJBA), _lida("Conjur", com_acento)).boletim is not None


@pytest.mark.parametrize(
    ("situacao", "lidas", "motivo"),
    [
        (COM_ACORDAO, (_lida(TJBA), _lida(TRT3, "E constitucional.")), "textos diferentes"),
        (
            COM_ACORDAO,
            (_lida(TJBA), _lida(TRT3), _lida("Conjur", "E constitucional.")),
            "textos diferentes",
        ),
        (COM_ACORDAO, (_lida(TJBA),), "uma fonte só"),
        (COM_ACORDAO, (_lida(TJBA), _lida(TJBA)), "uma fonte só"),
        (COM_ACORDAO, (_lida("Conjur"), _lida("Migalhas")), None),
        (COM_ACORDAO, (_lida(TJBA), _lida(TRT3, processo="RE 7700001")), "processo"),
        (
            COM_ACORDAO,
            (_lida(TJBA, processo="RE 7700001"), _lida(TRT3, processo="RE 7700001")),
            "processo",
        ),
        ("Afetado", (_lida(TJBA), _lida(TRT3)), "ainda não registra"),
    ],
)
def test_fora_das_condicoes_nao_grava(
    cena: _Cena, situacao: str, lidas: tuple[Transcricao, ...], motivo: str | None
) -> None:
    cena.por(situacao=situacao)
    if motivo is None:
        lidas, motivo = tuple(replace(t, oficial=False) for t in lidas), "nenhuma das fontes"
    decisao = cena.decidir(*lidas)
    assert decisao.boletim is None and motivo in decisao.motivo


def test_pdf_com_letras_trocadas_nao_serve_para_copiar(cena: _Cena) -> None:
    cena.por(situacao=COM_ACORDAO)
    trocado = replace(_lida(TJBA), legivel=False)
    assert "troca letras" in cena.decidir(trocado, _lida("Conjur")).motivo
    decisao = cena.decidir(trocado, _lida(TRT3))
    assert decisao.boletim is not None and decisao.boletim.veiculo == TRT3


def test_boletim_que_mudou_nao_grava(cena: _Cena) -> None:
    cena.por(situacao=COM_ACORDAO)
    antes = cena.versoes()
    trocado = gerar_pdf([["Boletim sem o tema."]])
    assert "não foi achada de novo" in cena.gravar(pdf=trocado).recusadas[EXT]
    assert cena.versoes() == antes


def test_a_questao_da_fonte_oficial_nao_derruba_a_tese_e_a_tese_dela_prevalece(
    cena: _Cena,
) -> None:
    cena.por(situacao=COM_ACORDAO)
    cena.gravar()
    gravadas = cena.versoes()
    cena.por(texto=QUESTAO, situacao=COM_ACORDAO)
    assert cena.versoes() == gravadas
    oficial = "É inconstitucional a cobrança de tarifa sobre barco de papel."
    cena.por(texto=oficial, tipo="TESE", situacao=COM_ACORDAO)
    banco = no_banco(cena.conexao, cena.pasta, EXT)
    assert banco is not None and banco.texto == oficial
    assert not (registro.fonte_do_texto(cena.conexao, EXT) or "").startswith(registro.PREFIXO_COPIA)


def test_a_fonte_nova_tem_as_duas_origens_no_nome(cena: _Cena) -> None:
    cena.por(situacao=COM_ACORDAO)
    cena.gravar()
    (linha,) = cena.conexao.execute("SELECT descricao FROM fonte WHERE fonte_id LIKE 'copia-%'")
    assert TJBA in linha[0] and TRT3 in linha[0]
    (campos,) = cena.conexao.execute(
        "SELECT campos_fonte_json FROM versao_enunciado ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert json.loads(campos)["metodo_texto"] == duas_fontes.METODO
