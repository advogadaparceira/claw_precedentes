"""Trânsito em julgado, tese contrariada pelo STF e ligações (brief 048), com dados inventados."""

from typing import Any

import pytest

from claw_precedentes import efeito as ef
from claw_precedentes import leitura
from claw_precedentes.leitura import itens_cancelados, transito_informado
from claw_precedentes.ligacoes import relacionados_nos_dois_sentidos, temas_do_stf
from claw_precedentes.vocabulario import ler_json


@pytest.mark.parametrize(
    "situacao",
    [
        "Trânsito em Julgado",
        "Transito em Julgado",
        "TRANSITADO EM JULGADO (originou o GR 1)",
        "Trânsito julgado",
        "Trânsitado em julgado (08/04/2030)",
        "Mérito julgado. Transitado em julgado em 28/10/2030.",
        "Publicado o acórdão de mérito em 28/03/2030.Transitado em julgado em 17/11/2030.",
        "Tese fixada no IRDR nº 0000001-02.2030.5.00.0000, com acórdão publicado em 21/01/2030,"
        " transitado em julgado em 12/02/2030.",
        "Trânsito em Julgado\r\nREsp 1/UF - pendente",
        "Em 04/08/2030: Trânsito em julgado",
    ],
)
def test_transito_do_proprio_incidente(situacao: str) -> None:
    assert transito_informado(situacao)


@pytest.mark.parametrize(
    "situacao",
    [
        None,
        "Mérito julgado",
        "Mérito julgado. Sem trânsito em julgado.",
        "Acórdão publicado. Pendente de Trânsito em julgado",
        "Acórdão publicado, aguardando o trânsito em julgado",
        "Trânsito em julgado: pendente",
        "Tese firmada e arquivado definitivamente",
        "Acórdão publicado. REsp 123/UF - trânsito em julgado em 1/1/2030",
        "Acórdão Publicado. / Processo Paradigma nº 0000001-02.2030 - trânsito em julgado",
        "Acórdão publicado. O Tema 7 do STJ transitou em julgado",
        "Acórdão publicado (RE 5 transitado em julgado)",
    ],
)
def test_sem_transito_ou_de_outro_processo(situacao: str | None) -> None:
    assert not transito_informado(situacao)


@pytest.mark.parametrize(
    ("campos", "esperado"),
    [
        ({"documento_pangea": {"observacao": "x<br>Data do trânsito em julgado: 1/2/2030"}}, True),
        ({"documento_pangea": {"observacao": "Data do trânsito em julgado: pendente"}}, False),
        ({"documento_pangea": {"observacao": "O IRR 1 transitou em julgado em 1/2/2030"}}, False),
        ({"item_api": {"DtTransitoJulg": "2030-02-01T00:00:00"}}, True),
        ({"item_api": {"DtTransitoJulg": None}}, False),
        ({"campos": [{"rotulo": "Datas: Trânsito Julgado", "valor": "01/02/2030"}]}, True),
        ({"campos": [{"rotulo": "Datas: Trânsito Julgado", "valor": ""}]}, False),
        ({"campos": [{"rotulo": "Data Trânsito Julgado", "valor": "0000001-02.2030"}]}, False),
        ({"campos": {"Trânsito em Julgado": "01/02/2030"}}, True),
        ({"campos": {"Tese": "o trânsito em julgado em 01/02/2030"}}, False),
        ({}, False),
    ],
)
def test_transito_em_campo_proprio(campos: dict[str, Any], esperado: bool) -> None:
    assert transito_informado("Acórdão publicado", campos) is esperado


def _falta(
    especie: str, tribunal: str, literal: str, convertida: str | None = "vigente", numero: int = 1
) -> bool:
    ext = f"{tribunal}:{especie}:{numero}"
    return ef.falta_o_transito(ext, especie, tribunal, literal, convertida, {})


def test_so_segundo_grau_precisa_do_transito(monkeypatch: pytest.MonkeyPatch) -> None:
    for tribunal in ("TJSP", "TRF4", "TRT02"):
        assert _falta("IRDR", tribunal, "Mérito julgado") and _falta("IAC", tribunal, "Julgado")
        assert not _falta("IRDR", tribunal, "Transitado em julgado")
        assert not _falta("SUMULA", tribunal, "Vigente")
        assert not _falta("IRDR", tribunal, "Admitido", "afetado")
    assert not _falta("IAC", "STJ", "Mérito julgado") and not _falta("IAC", "TST", "Julgado")
    assert ler_json("efeito_concedido")["entradas"] == []
    monkeypatch.setattr(ef, "_efeito_concedido", lambda: frozenset({"TJSP:IRDR:1"}))
    assert not _falta("IRDR", "TJSP", "Mérito julgado")
    assert _falta("IRDR", "TJSP", "Mérito julgado", numero=2)


def test_conta_rotulo_e_motivo() -> None:
    vinculante = ef.Efeito("VINCULANTE", None)
    assert ef.conta_como_vinculante("VINCULANTE", "TESE", None, "vigente", impedida=True) is False

    def rotulo(sem_transito: bool, prevalece: str | None) -> str:
        return ef.rotulo_da_situacao(
            "IRDR", "L", "vigente", {}, None, [], (), None, sem_transito, prevalece
        )

    assert rotulo(True, None) == "Julgado, sem trânsito em julgado"
    assert rotulo(True, "STF:TEMA_RG:7") == "Contrariado pelo STF, Tema 7"

    def motivo(efeito: ef.Efeito, convertida: str | None, sem: bool, outro: str | None) -> Any:
        return ef.motivo_nao_vinculante(efeito, "TESE", None, convertida, "Rótulo", sem, outro)

    assert motivo(vinculante, "vigente", False, None) is None
    assert "trânsito em julgado" in motivo(vinculante, "vigente", True, None)
    assert motivo(vinculante, "vigente", False, "STF:TEMA_RG:7").endswith("Tema 7")
    assert motivo(vinculante, "cancelado", False, None) == "situação: Rótulo"
    assert motivo(ef.Efeito(None, "não fixa tese"), "vigente", False, None) == "não fixa tese"
    assert "sem efeito vinculante" in motivo(ef.Efeito("ORIENTACAO", None), "vigente", False, None)
    assert ef.motivo_nao_vinculante(vinculante, "QUESTAO", None, None, "R", False, None) is None


def test_contrariado_so_com_o_texto_conferido() -> None:
    entradas = ler_json("superados_pelo_stf")["entradas"]
    assert len(entradas) == 7
    for entrada in entradas:
        ext, sha = entrada["external_id"], entrada["sha256_texto"]
        assert ext.startswith("STJ:TEMA_REPETITIVO:") and entrada["data"]
        assert leitura.prevalece_sobre(ext, sha) == entrada["prevalece"]
        assert not leitura.contrariado_com_texto_novo(ext, sha)
        assert leitura.prevalece_sobre(ext, "sha256:outro") is None
        assert leitura.contrariado_com_texto_novo(ext, "sha256:outro")
    assert leitura.prevalece_sobre("STJ:TEMA_REPETITIVO:0", "x") is None


def test_tese_excluida_do_acordao() -> None:
    literal = (
        "Embargos acolhidos para: a) sanar a omissão; b) excluir do acórdão a Tese Jurídica nº 2,"
        " em razão do óbice legal; e c) manter o resto."
    )
    (item,) = itens_cancelados({}, literal, "1. Um.\n2. Dois.\n3. Três.")
    assert (item.item, item.no_texto_vigente) == ("2", True)
    assert item.marca.endswith("nº 2, em razão do óbice legal")


def test_ligacoes_nos_dois_sentidos() -> None:
    assert temas_do_stf({"numeroRepercussaoGeralSTF": "0069"}) == ["STF:TEMA_RG:69"]
    assert temas_do_stf({"numeroRepercussaoGeralSTF": ""}) == [] == temas_do_stf({})
    achado = relacionados_nos_dois_sentidos(
        [("STJ:TEMA_REPETITIVO:1", ["STF:TEMA_RG:2"]), ("TRT01:IRDR:1", ["TRT01:SUMULA:3"])]
    )
    assert achado["STJ:TEMA_REPETITIVO:1"] == [
        {"external_id": "STF:TEMA_RG:2", "aviso": "há tema do STF sobre a mesma questão"}
    ]
    assert achado["STF:TEMA_RG:2"][0]["aviso"] == "há tema do STJ sobre a mesma questão"
    assert achado["TRT01:SUMULA:3"] == [{"external_id": "TRT01:IRDR:1", "aviso": None}]
