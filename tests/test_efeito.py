"""Efeito, alcance, contagem como vinculante e rótulo (brief 036), com dados inventados."""

import pytest

from claw_precedentes import efeito as ef
from claw_precedentes.leitura import SITUACOES_SEM_ACORDAO, ItemCancelado
from claw_precedentes.vocabulario import ValorForaDoVocabulario, converter_situacao, ler_json

RG_NEGADA = "Sem repercussão geral (lista de teses)"
REL_NEGADA = "Não cabimento do recurso especial, com fixação de tese negativa"
TRIBUNAIS = {
    "STF": "STF",
    "STJ": "STJ",
    "TST": "TST",
    "STM": "STM",
    "TNU": "TNU",
    "TRF": "TRF4",
    "TJ": "TJSP",
    "TRT": "TRT02",
    "TJM": "TJMMG",
    "TRU": "TRU2",
}


def test_tabela_cobre_toda_especie_e_so_ela() -> None:
    especies = {(e["especie"], e["familia"]) for e in ler_json("conversao_especie")["entradas"]}
    assert set(ef._tabela()) == especies


@pytest.mark.parametrize(
    ("especie", "tribunal", "esperado"),
    [
        *[
            (e, "STF", "VINCULANTE")
            for e in ("ADI", "ADC", "ADO", "ADPF", "SUMULA_VINCULANTE", "TEMA_RG")
        ],
        ("TEMA_REPETITIVO", "STJ", "VINCULANTE"),
        ("TEMA_REPETITIVO", "TST", "VINCULANTE"),
        ("RESP_RELEVANCIA", "STJ", "VINCULANTE"),
        ("SUMULA", "STF", "OBSERVANCIA"),
        ("SUMULA", "STJ", "OBSERVANCIA"),
        ("SUMULA", "TST", "ORIENTACAO"),
        ("TEMA_REPETITIVO", "TNU", "ORIENTACAO"),
        ("PUIL", "STJ", "ORIENTACAO"),
        ("SUMULA", "TJSP", "ORIENTACAO"),
        ("CONTROVERSIA", "STJ", None),
        ("SIRDR", "STJ", None),
    ],
)
def test_efeito_por_especie(especie: str, tribunal: str, esperado: str | None) -> None:
    achado = ef.efeito_de(especie, tribunal, None, None)
    assert achado.valor == esperado
    assert achado.motivo == ("não fixa tese" if esperado is None else None)


def test_todo_irdr_e_iac_e_vinculante() -> None:
    chaves = [(e, f) for e, f in ef._tabela() if e in ("IRDR", "IAC")]
    assert len(chaves) == 11  # 5 famílias com IRDR e 6 com IAC
    for especie, familia in chaves:
        assert ef.efeito_de(especie, TRIBUNAIS[familia], None, None).valor == "VINCULANTE"


def test_excecoes_deixam_o_efeito_nulo() -> None:
    negada = ef.efeito_de("TEMA_RG", "STF", RG_NEGADA, None)
    assert negada.valor is None and "CPC, art. 1.035, § 8º" in str(negada.motivo)
    campos = {"campos": {"Repercussão geral:": "Não há repercussão geral (inventada)"}}
    assert ef.efeito_de("TEMA_RG", "STF", "Trânsito em Julgado", campos) == negada
    relevancia = ef.efeito_de("RESP_RELEVANCIA", "STJ", REL_NEGADA, None)
    assert relevancia == ef.Efeito(None, "relevância negada: não fixa tese de mérito")


def test_especie_sem_entrada_e_erro() -> None:
    with pytest.raises(ValorForaDoVocabulario, match="sem efeito"):
        ef.efeito_de("OJ", "STF", None, None)


def test_alcance() -> None:
    for tribunal in ("STF", "STJ", "TST", "TSE", "STM", "TNU"):
        assert ef.alcance_de(tribunal) == {"tipo": "NACIONAL"}
    assert ef.alcance_de("TRF4") == {"tipo": "TRIBUNAL", "tribunal": "TRF4"}
    assert ef.alcance_de("TRU2") == {"tipo": "TRIBUNAL", "tribunal": "TRU2"}


@pytest.mark.parametrize(
    ("efeito", "tipo", "sem_tese", "situacao", "esperado"),
    [
        ("VINCULANTE", "TESE", None, "vigente", True),
        ("VINCULANTE", "ENUNCIADO", None, "alterado", True),
        ("OBSERVANCIA", "TESE", None, "vigente", False),
        (None, "TESE", None, "vigente", False),
        ("VINCULANTE", "QUESTAO", None, "vigente", False),
        ("VINCULANTE", None, None, "vigente", False),
        ("VINCULANTE", "TESE", "não admitido", "vigente", False),
        ("VINCULANTE", "TESE", None, "cancelado", False),
        ("VINCULANTE", "TESE", None, "revisado", False),
        ("VINCULANTE", "TESE", None, None, False),
    ],
)
def test_conta_como_vinculante(
    efeito: str | None, tipo: str | None, sem_tese: str | None, situacao: str | None, esperado: bool
) -> None:
    assert ef.conta_como_vinculante(efeito, tipo, sem_tese, situacao) is esperado


def _item(item: str, alinea: str | None = None) -> ItemCancelado:
    return ItemCancelado(item, alinea, True, "marca inventada")


def test_rotulo_na_ordem_de_prioridade() -> None:
    itens = [_item("I"), _item("X")]

    def rotulo(
        literal: str | None, situacao: str | None, sem_tese: str | None, com_itens: bool
    ) -> str:
        return ef.rotulo_da_situacao(
            "TEMA_RG", literal, situacao, None, sem_tese, itens if com_itens else []
        )

    # cada linha retira o motivo de maior prioridade da anterior
    assert rotulo(RG_NEGADA, "cancelado", "x", True) == "Repercussão geral negada"
    assert rotulo(REL_NEGADA, "cancelado", "x", True) == "Relevância negada"
    assert rotulo("L", "cancelado", "x", True) == "Cancelado"
    assert rotulo("L", "superado", "x", True) == "Superado"
    assert rotulo("L", "afetado", "x", True) == "Sem tese firmada"
    assert rotulo("L", "alterado", None, True) == "Vigente, com item cancelado: I e X"
    assert rotulo("L", "afetado", None, False) == "Repercussão geral reconhecida, mérito pendente"
    assert rotulo("L", "suspenso", None, False) == "Suspenso: julgamento pendente"
    assert rotulo("L", "revisado", None, False) == "Revisado"
    assert rotulo("L", "alterado", None, False) == "Alterado"
    assert rotulo("L", "vigente", None, False) == "Vigente"
    assert rotulo("L", None, None, False) == "Situação não confirmada"
    outro = ef.rotulo_da_situacao("TEMA_REPETITIVO", "L", "afetado", None, None, [])
    assert outro == "Afetado: julgamento pendente"


def test_rotulo_com_alinea() -> None:
    itens = [_item("I"), _item("VI", "b"), _item("X")]
    assert ef.rotulo_da_situacao("SUMULA", "L", "alterado", None, None, itens) == (
        "Vigente, com item cancelado: I, VI (alínea b) e X"
    )


def test_relevancia_negada_continua_depois_do_transito() -> None:
    transito, antes = "Trânsito em Julgado", (REL_NEGADA, "Trânsito em Julgado")
    assert ef.efeito_de("RESP_RELEVANCIA", "STJ", transito, None).valor == "VINCULANTE"
    negada = ef.efeito_de("RESP_RELEVANCIA", "STJ", transito, None, antes)
    assert negada == ef.Efeito(None, "relevância negada: não fixa tese de mérito")
    rotulo = ef.rotulo_da_situacao("RESP_RELEVANCIA", transito, "vigente", None, None, [], antes)
    assert rotulo == "Relevância negada"


def test_rotulo_proprio_do_caso_conferido() -> None:
    def rotulo(motivo: str | None) -> str:
        return ef.rotulo_da_situacao(
            "SUMULA_VINCULANTE", "L", "vigente", None, motivo, [], (), "Pendente de publicação"
        )

    assert rotulo("motivo inventado") == "Pendente de publicação"
    assert rotulo(None) == "Vigente"


def test_rotulo_de_julgado_sem_acordao() -> None:
    for literal in SITUACOES_SEM_ACORDAO:
        assert converter_situacao("TST", literal) == "afetado"
        rotulo = ef.rotulo_da_situacao("TEMA_REPETITIVO", literal, "afetado", None, None, [])
        assert rotulo == "Julgado: aguardando a publicação do acórdão"
