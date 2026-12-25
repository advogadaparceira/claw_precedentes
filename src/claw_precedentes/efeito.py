"""Efeito do precedente, alcance e rótulo de situação, por tabela fixa e sem IA (036, 037 e 039)."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any

from claw_precedentes.leitura import (
    SITUACOES_SEM_ACORDAO,
    ItemCancelado,
    repercussao_geral_negada,
)
from claw_precedentes.vocabulario import ValorForaDoVocabulario, familia_do_tribunal, ler_json

VINCULANTE = "VINCULANTE"
SITUACAO_RELEVANCIA_NEGADA = "Não cabimento do recurso especial, com fixação de tese negativa"
SITUACOES_EM_VIGOR = frozenset({"vigente", "alterado"})
TEXTOS_COM_TESE = frozenset({"TESE", "ENUNCIADO"})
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


def conta_como_vinculante(
    efeito: str | None,
    texto_tipo: str | None,
    motivo_sem_tese: str | None,
    situacao_convertida: str | None,
) -> bool:
    """Só com efeito ``VINCULANTE``, texto que é tese ou enunciado e situação em vigor."""
    return (
        efeito == VINCULANTE
        and texto_tipo in TEXTOS_COM_TESE
        and motivo_sem_tese is None
        and situacao_convertida in SITUACOES_EM_VIGOR
    )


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
) -> str:
    """Frase para mostrar ao usuário, pela ordem de prioridade do contrato 1.1."""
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
    if itens:
        return f"Vigente, com item cancelado: {_lista_de_itens(itens)}"
    if situacao_literal in SITUACOES_SEM_ACORDAO:
        return "Julgado: aguardando a publicação do acórdão"
    return ROTULOS_POR_SITUACAO.get(situacao_convertida or "", "Situação não confirmada")
