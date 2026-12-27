"""Só o acórdão completo e coerente com o banco fornece tese."""

from pathlib import Path

import httpx
import pytest

from claw_precedentes import registro
from claw_precedentes.verificacao import comparacao, documento
from claw_precedentes.verificacao.documento import A_CONFERIR, SEGREDO, USAVEL
from claw_precedentes.verificacao.extracao import Lido
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf
from tests.verificacao.apoio import ACORDAO, TESE, URL, criar_banco, por_enunciado

LIDO = Lido("STF", "tema", "9001", "RE 9.900.001", "14/10/2026", True, TESE)
PDF = "https://conjur.com.br/arquivos/acordao.pdf"


def _tratar(
    pasta: Path, conteudo: bytes, situacao: str = "Mérito julgado"
) -> tuple[documento.Exame, comparacao.NoBanco, dict[str, int]]:
    conexao, exec_id = criar_banco(pasta)
    por_enunciado(conexao, pasta, exec_id, situacao=situacao)
    banco = comparacao.no_banco(conexao, pasta, "STF:TEMA_RG:9001")
    assert banco is not None
    resposta = httpx.Response(200, content=conteudo, request=httpx.Request("GET", PDF))
    exame = documento.tratar(conexao, pasta, resposta, PDF, ("Conjur", URL), LIDO, banco, exec_id)
    conexao.commit()
    depois = comparacao.no_banco(conexao, pasta, "STF:TEMA_RG:9001")
    assert depois is not None
    contagens = {
        t: conexao.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("captura", "versao_enunciado")
    }
    conexao.close()
    return exame, depois, contagens


def test_acordao_completo_fornece_a_tese_do_documento(tmp_path: Path) -> None:
    exame, banco, contagens = _tratar(tmp_path, gerar_pdf([ACORDAO]))
    assert exame.veredito == USAVEL
    assert (banco.texto, banco.texto_tipo) == (TESE, "TESE")
    assert banco.fonte_id == "copia-stf-conjur"
    assert banco.campos["autenticacao"] == documento.MARCA
    assert banco.situacao == "Mérito julgado"
    assert contagens == {"captura": 2, "versao_enunciado": 2}


@pytest.mark.parametrize(
    ("tirar", "motivo"),
    [
        ("RELATORA", "relator"),
        ("Brasília", "data"),
        ("RECURSO", "processo"),
        ("ACÓRDÃO", "não é o acórdão"),
        ("de papel. 2.", "não está no documento"),
    ],
)
def test_dado_faltando_vai_para_a_conferir(tmp_path: Path, tirar: str, motivo: str) -> None:
    linhas = [linha for linha in ACORDAO if not linha.startswith(tirar)]
    exame, banco, contagens = _tratar(tmp_path, gerar_pdf([linhas]))
    assert exame.veredito == A_CONFERIR and motivo in exame.motivo
    assert banco.texto_tipo == "QUESTAO"
    assert contagens == {"captura": 2, "versao_enunciado": 1}


def test_pdf_incompleto(tmp_path: Path) -> None:
    exame, banco, _ = _tratar(tmp_path, gerar_pdf([ACORDAO])[:300])
    assert exame.veredito == A_CONFERIR and "PDF" in exame.motivo
    assert banco.texto_tipo == "QUESTAO"


def test_segredo_de_justica_nao_e_guardado(tmp_path: Path) -> None:
    exame, _, contagens = _tratar(tmp_path, gerar_pdf([[*ACORDAO, "SEGREDO DE JUSTIÇA"]]))
    assert exame.veredito == SEGREDO
    assert contagens == {"captura": 1, "versao_enunciado": 1}


@pytest.mark.parametrize(("mudar", "divergencias"), [(False, 0), (True, 1)])
def test_a_fonte_oficial_volta_a_valer(tmp_path: Path, mudar: bool, divergencias: int) -> None:
    conexao, exec_id = criar_banco(tmp_path)
    por_enunciado(conexao, tmp_path, exec_id)
    por_enunciado(conexao, tmp_path, exec_id, TESE, "TESE", fonte_id="copia-stf-conjur")
    oficial = TESE.replace("taxa", "tarifa") if mudar else TESE
    resultado = por_enunciado(conexao, tmp_path, exec_id, oficial, "TESE")
    assert resultado.nova_versao
    assert registro.fonte_do_texto(conexao, "STF:TEMA_RG:9001") == "fonte-teste"
    assert resultado.eventos.count("DIVERGENCIA") == divergencias
    conexao.close()


def test_links_de_documento_do_tribunal_primeiro() -> None:
    links = (
        ("https://conjur.com.br/a.pdf", "aqui"),
        ("https://conjur.com.br/outra-noticia/", "leia"),
        ("https://www.tst.jus.br/b.pdf?x=1", "íntegra"),
        ("https://conjur.com.br/a.pdf", "aqui"),
    )
    assert documento.links_de_documento(links) == [
        "https://www.tst.jus.br/b.pdf?x=1",
        "https://conjur.com.br/a.pdf",
    ]
