"""Efeito do precedente, alcance e rótulo de situação, por tabela fixa e sem IA (036 a 048)."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any

from claw_precedentes.leitura import (
    SITUACOES_SEM_ACORDAO,
    ItemCancelado,
    repercussao_geral_negada,
    transito_informado,
)
from claw_precedentes.vocabulario import ValorForaDoVocabulario, familia_do_tribunal, ler_json

VINCULANTE = "VINCULANTE"
SITUACAO_RELEVANCIA_NEGADA = "Não cabimento do recurso especial, com fixação de tese negativa"
SITUACOES_EM_VIGOR = frozenset({"vigente", "alterado"})
TEXTOS_COM_TESE = frozenset({"TESE", "ENUNCIADO"})
FAMILIAS_DE_SEGUNDO_GRAU = frozenset({"TJ", "TRF", "TRT"})
SEM_TRANSITO = "Julgado, sem trânsito em julgado"
RG_PENDENTE = "Repercussão geral reconhecida, mérito pendente"
SEM_EFEITO_VINCULANTE = {
    "OBSERVANCIA": "súmula de observância, sem efeito vinculante",
    "ORIENTACAO": "orientação do tribunal, sem efeito vinculante",
}
ROTULOS_POR_SITUACAO = {
    "afetado": "Afetado: julgamento pendente",
    "suspenso": "Suspenso: julgamento pendente",
    "revisado": "Revisado",
    "alterado": "Alterado",
    "vigente": "Vigente",
}


@dataclass(frozen=True)
class Efeito:
    """Efeito do precedente; quando é nulo, ``motivo`` diz por quê."""

    valor: str | None
    motivo: str | None


@cache
def _dados() -> dict[str, Any]:
    return ler_json("efeito")


@cache
def _tabela() -> dict[tuple[str, str], Efeito]:
    dados = _dados()
    tabela: dict[tuple[str, str], Efeito] = {}
    for e in dados["entradas"]:
        chave = (str(e["especie"]), str(e["familia"]))
        efeito = Efeito(e["efeito"], e.get("motivo"))
        if chave in tabela:
            raise ValueError(f"entrada repetida em efeito: {chave}")
        if efeito.valor is not None and efeito.valor not in dados["valores"]:
            raise ValorForaDoVocabulario(f"efeito desconhecido: {efeito.valor!r}")
        if (efeito.valor is None) != bool(efeito.motivo):
            raise ValueError(f"efeito nulo exige motivo, e só ele: {chave}")
        tabela[chave] = efeito
    return tabela


def relevancia_negada(situacoes_literais: Collection[str | None]) -> bool:
    """O STJ negou a relevância em alguma das situações já registradas do enunciado.

    A negativa só aparece na situação, que a fonte pode trocar depois por "Trânsito em Julgado".
    """
    return SITUACAO_RELEVANCIA_NEGADA in situacoes_literais


def efeito_de(
    especie: str,
    court_name: str,
    situacao_literal: str | None,
    campos_fonte: dict[str, Any] | None,
    situacoes_anteriores: Collection[str | None] = (),
) -> Efeito:
    """Efeito pela espécie e pela família do tribunal, com as exceções da tabela."""
    familia = familia_do_tribunal(court_name)
    if (especie, familia) not in _tabela():
        raise ValorForaDoVocabulario(f"sem efeito para espécie {especie!r} na família {familia!r}")
    excecoes: dict[str, str] = _dados()["excecoes"]
    if repercussao_geral_negada(especie, situacao_literal, campos_fonte):
        return Efeito(None, excecoes["repercussao_geral_negada"])
    if relevancia_negada((situacao_literal, *situacoes_anteriores)):
        return Efeito(None, excecoes["relevancia_negada"])
    return _tabela()[(especie, familia)]


def alcance_de(court_name: str) -> dict[str, str]:
    """``NACIONAL`` para tribunais superiores e TNU; para os demais, o próprio tribunal."""
    if court_name in _dados()["alcance_nacional"]:
        return {"tipo": "NACIONAL"}
    return {"tipo": "TRIBUNAL", "tribunal": court_name}


@cache
def _efeito_concedido() -> frozenset[str]:
    return frozenset(str(e["external_id"]) for e in ler_json("efeito_concedido")["entradas"])


def falta_o_transito(
    external_id: str,
    especie: str,
    court_name: str,
    situacao_literal: str | None,
    situacao_convertida: str | None,
    campos_fonte: dict[str, Any] | None,
) -> bool:
    """IRDR ou IAC de TJ, TRF ou TRT julgado, sem trânsito e sem decisão que o torne vinculante."""
    return (
        especie in ("IRDR", "IAC")
        and familia_do_tribunal(court_name) in FAMILIAS_DE_SEGUNDO_GRAU
        and situacao_convertida in SITUACOES_EM_VIGOR
        and external_id not in _efeito_concedido()
        and not transito_informado(situacao_literal, campos_fonte)
    )


def conta_como_vinculante(
    efeito: str | None,
    texto_tipo: str | None,
    motivo_sem_tese: str | None,
    situacao_convertida: str | None,
    impedida: bool = False,
) -> bool:
    """Só com efeito ``VINCULANTE``, texto que é tese ou enunciado e situação em vigor.

    ``impedida``: falta o trânsito em julgado, ou o STF contrariou a tese.
    """
    return (
        efeito == VINCULANTE
        and texto_tipo in TEXTOS_COM_TESE
        and motivo_sem_tese is None
        and situacao_convertida in SITUACOES_EM_VIGOR
        and not impedida
    )


def motivo_nao_vinculante(
    efeito: Efeito,
    texto_tipo: str | None,
    motivo_sem_tese: str | None,
    situacao_convertida: str | None,
    rotulo: str,
    sem_transito: bool,
    prevalece: str | None,
) -> str | None:
    """Frase curta: por que uma tese guardada não conta como vinculante; ``None`` se conta."""
    if texto_tipo not in TEXTOS_COM_TESE or motivo_sem_tese is not None:
        return None
    if prevalece is not None:
        return f"o STF decidiu em sentido contrário no Tema {_numero(prevalece)}"
    if efeito.valor != VINCULANTE:
        return efeito.motivo or SEM_EFEITO_VINCULANTE[str(efeito.valor)]
    if sem_transito:
        return "a fonte não informa o trânsito em julgado do incidente"
    if situacao_convertida not in SITUACOES_EM_VIGOR:
        return f"situação: {rotulo}"
    return None


def _numero(external_id: str) -> str:
    return external_id.rsplit(":", 1)[1]


def rotulo_sem_a_tese(literal: str | None, convertida: str | None, rotulo: str) -> str:
    """Rótulo do IRDR cuja tese o banco não tem: diz isso quando o caso já foi julgado."""
    if convertida in SITUACOES_EM_VIGOR or convertida == "revisado":
        return f"{literal}; tese não coletada, consultar o tribunal"
    return rotulo if convertida or not literal else literal


@cache
def _rotulos_da_planilha() -> dict[str, str]:
    return {
        f"{e['rg']}. Processo paradigma: {e['paradigma']}": str(e["rotulo"])
        for e in ler_json("situacao_planilha_stf")["entradas"]
        if "rotulo" in e
    }


def _lista_de_itens(itens: Sequence[ItemCancelado]) -> str:
    nomes = [i.item + (f" (alínea {i.alinea})" if i.alinea else "") for i in itens]
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def rotulo_da_situacao(
    especie: str,
    situacao_literal: str | None,
    situacao_convertida: str | None,
    campos_fonte: dict[str, Any] | None,
    motivo_sem_tese: str | None,
    itens: Sequence[ItemCancelado],
    situacoes_anteriores: Collection[str | None] = (),
    rotulo_sem_tese: str | None = None,
    sem_transito: bool = False,
    prevalece: str | None = None,
) -> str:
    """Frase para mostrar ao usuário, pela ordem de prioridade do contrato 1.2."""
    if repercussao_geral_negada(especie, situacao_literal, campos_fonte):
        return "Repercussão geral negada"
    if relevancia_negada((situacao_literal, *situacoes_anteriores)):
        return "Relevância negada"
    if situacao_convertida == "cancelado":
        return "Cancelado"
    if situacao_convertida == "superado":
        return "Superado"
    if motivo_sem_tese is not None:
        return rotulo_sem_tese or "Sem tese firmada"
    if prevalece is not None:
        return f"Contrariado pelo STF, Tema {_numero(prevalece)}"
    if sem_transito:
        return SEM_TRANSITO
    if itens:
        return f"Vigente, com item cancelado: {_lista_de_itens(itens)}"
    if situacao_literal in SITUACOES_SEM_ACORDAO:
        return "Julgado: aguardando a publicação do acórdão"
    if rotulo := _rotulos_da_planilha().get(situacao_literal or ""):
        return rotulo
    if especie == "TEMA_RG" and situacao_convertida == "afetado":
        return RG_PENDENTE
    return ROTULOS_POR_SITUACAO.get(situacao_convertida or "", "Situação não confirmada")
