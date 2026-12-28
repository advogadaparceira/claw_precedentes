"""Análise do acervo pela IA local: três perguntas fechadas sobre cada texto guardado.

Resposta negativa só vale com o trecho literal que a justifica, e vira suspeita, nunca correção.
Cada versão de texto é analisada uma vez por modelo e prompt.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from claw_precedentes.comum.llm import json_reparo
from claw_precedentes.comum.llm.provedor import ProvedorLLM
from claw_precedentes.efeito import VINCULANTE, efeito_de
from claw_precedentes.registro import gravar_evento
from claw_precedentes.verificacao import MODULO
from claw_precedentes.verificacao.comparacao import NoBanco, no_banco

LIGADA = False
"""Se a rodada usa o tempo que sobra da IA para analisar o acervo (medição 3 do brief 046)."""
PROMPT_VERSAO = "ana_v1"
PERGUNTAS = {
    "e_enunciado": "o texto não é tese nem enunciado",
    "completo": "o texto parece cortado",
    "situacao_combina": "a situação não combina com o texto",
}
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        campo: {
            "type": "object",
            "properties": {"resposta": {"type": "boolean"}, "trecho": {"type": "string"}},
            "required": ["resposta", "trecho"],
        }
        for campo in PERGUNTAS
    },
    "required": list(PERGUNTAS),
}


@dataclass(frozen=True)
class Analise:
    """Avisos com trecho literal; ``sem_trecho`` são os que a IA não conseguiu justificar."""

    avisos: dict[str, str]
    sem_trecho: tuple[str, ...] = ()


def montar_prompt(banco: NoBanco, tribunal: str) -> str:
    """Prompt ``ana_v1``: ficha, texto inteiro e as três perguntas."""
    return (
        "Você confere textos de precedentes da Justiça brasileira. Responda só com JSON.\n"
        "Para cada pergunta, dê resposta (true ou false) e trecho: a parte do texto, copiada letra"
        " por letra, que justifica a resposta. Na dúvida, responda true.\n"
        "- e_enunciado: o texto afirma uma regra jurídica, como fazem tese e súmula? É false só se"
        " for pergunta a decidir, relato de andamento, ementa ou decisão de um caso.\n"
        "- completo: o texto termina? É false só se acaba no meio de uma frase ou de uma lista.\n"
        "- situacao_combina: a situação registrada pode ser verdadeira? É false só se o próprio"
        " texto diz o contrário, por exemplo que foi cancelado ou que falta julgar.\n"
        f"Tribunal: {tribunal}. Espécie: {banco.especie}. Situação registrada: {banco.situacao}.\n"
        f"Texto:\n{banco.texto}\n"
    )


def validar(resposta: str, texto: str) -> Analise:
    """Avisos da resposta; só conta o que traz trecho literal do texto."""
    dados: Any = json_reparo.carregar(resposta)
    if not isinstance(dados, dict) or not all(isinstance(dados.get(c), dict) for c in PERGUNTAS):
        raise ValueError("resposta sem as três perguntas")
    avisos, sem_trecho = {}, []
    junto = " ".join(texto.split())
    for campo in PERGUNTAS:
        if dados[campo].get("resposta") is not False:
            continue
        trecho = " ".join(str(dados[campo].get("trecho") or "").split())
        if trecho and trecho in junto:
            avisos[campo] = trecho
        else:
            sem_trecho.append(campo)
    return Analise(avisos, tuple(sem_trecho))


def avisos_abertos(conexao: sqlite3.Connection) -> dict[str, dict[str, str]]:
    """``external_id`` → avisos da versão de texto mais nova, se ela foi analisada."""
    avisos: dict[str, dict[str, str]] = {}
    for ext, texto in conexao.execute(
        "SELECT external_id, dados_json FROM evento e WHERE tipo_evento = 'CLASSIFICACAO'"
        " AND json_extract(dados_json, '$.prompt_versao') = ?"
        " AND json_extract(dados_json, '$.versao_id') = (SELECT MAX(v.id) FROM versao_enunciado v"
        " WHERE v.external_id = e.external_id)"
        " ORDER BY e.id",
        (PROMPT_VERSAO,),
    ):
        avisos[str(ext)] = json.loads(texto).get("avisos") or {}
    return {ext: a for ext, a in avisos.items() if a}


def pendentes(conexao: sqlite3.Connection, pasta: Path, modelo: str) -> list[tuple[str, NoBanco]]:
    """Teses e enunciados ainda não analisados, primeiro os vinculantes."""
    feitos = {
        int(v)
        for (v,) in conexao.execute(
            "SELECT json_extract(dados_json, '$.versao_id') FROM evento"
            " WHERE tipo_evento = 'CLASSIFICACAO' AND json_extract(dados_json, '$.modelo') = ?"
            " AND json_extract(dados_json, '$.prompt_versao') = ?",
            (modelo, PROMPT_VERSAO),
        )
    }
    fila = []
    for ext, tribunal in conexao.execute(
        "SELECT external_id, court_name FROM enunciado ORDER BY external_id"
    ).fetchall():
        banco = no_banco(conexao, pasta, ext)
        if banco is not None and banco.tem_tese and banco.versao_id not in feitos:
            efeito = efeito_de(banco.especie, tribunal, banco.situacao, banco.campos)
            fila.append((efeito.valor != VINCULANTE, tribunal, banco))
    return [(t, b) for _, t, b in sorted(fila, key=lambda f: f[0])]


def analisar(
    conexao: sqlite3.Connection,
    provedor: ProvedorLLM,
    tribunal: str,
    banco: NoBanco,
    exec_id: str,
) -> Analise | None:
    """Pergunta à IA e grava o evento; ``None`` se a resposta não serve."""
    dados: dict[str, Any] = {
        "modulo": MODULO,
        "versao_id": banco.versao_id,
        "modelo": provedor.identificador,
        "prompt_versao": PROMPT_VERSAO,
    }
    analise: Analise | None = None
    try:
        resposta = provedor.gerar(montar_prompt(banco, tribunal), SCHEMA)
        analise = validar(resposta, banco.texto)
        dados |= {"aceita": True, "avisos": analise.avisos, "sem_trecho": analise.sem_trecho}
    except (ValueError, RuntimeError) as erro:
        dados |= {"aceita": False, "motivo": str(erro)}
    gravar_evento(conexao, "CLASSIFICACAO", dados, exec_id, external_id=banco.external_id)
    conexao.commit()
    return analise
