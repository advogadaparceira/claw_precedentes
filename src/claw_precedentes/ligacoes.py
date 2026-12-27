"""Ligação entre enunciados sobre a mesma questão, em eventos ``LIGACAO`` (brief 048).

Origem: o campo ``numeroRepercussaoGeralSTF`` do arquivo do STJ e as ligações que a fonte declara
no texto (``ligacoes_conferidas.json``). Ligar não diz quem prevalece: isso só vem de
``superados_pelo_stf.json``.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable
from typing import Any

from claw_precedentes.registro import gravar_evento
from claw_precedentes.vocabulario import ler_json

CAMPO_STJ = "numeroRepercussaoGeralSTF"
MOTIVO_STJ = "o arquivo do STJ informa o tema de repercussão geral do STF"


def temas_do_stf(campos: dict[str, Any]) -> list[str]:
    """Temas do STF que o arquivo do STJ informa para o enunciado."""
    return [f"STF:TEMA_RG:{int(n)}" for n in re.findall(r"\d+", str(campos.get(CAMPO_STJ) or ""))]


def ultima_ligacao(conexao: sqlite3.Connection, external_id: str) -> list[str] | None:
    """Relacionados do último evento de ligação; ``None`` se não há nenhum."""
    linha = conexao.execute(
        "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'LIGACAO'"
        " AND json_extract(dados_json, '$.relacionados') IS NOT NULL ORDER BY id DESC LIMIT 1",
        (external_id,),
    ).fetchone()
    return None if linha is None else list(json.loads(linha[0])["relacionados"])


def ligar(
    conexao: sqlite3.Connection,
    external_id: str,
    relacionados: list[str],
    motivo: str,
    exec_id: str,
    fonte_id: str | None = None,
    captura_id: int | None = None,
) -> bool:
    """Grava a ligação se ela mudou desde o último evento; devolve se gravou."""
    if (ultima_ligacao(conexao, external_id) or []) == relacionados:
        return False
    dados = {"motivo": motivo, "relacionados": relacionados}
    gravar_evento(conexao, "LIGACAO", dados, exec_id, external_id, fonte_id, captura_id)
    return True


def ligar_do_banco(conexao: sqlite3.Connection, exec_id: str) -> list[str]:
    """Liga, sem rede, o que o banco já guarda e ainda não tem ligação; devolve os novos.

    Quem já tem ligação fica como está: a coleta do STJ traz o campo mais novo do que a versão.
    """
    novos = []
    for ext, campos, captura_id, fonte_id in conexao.execute(
        "SELECT v.external_id, v.campos_fonte_json, v.captura_id, c.fonte_id"
        " FROM versao_enunciado v JOIN captura c ON c.id = v.captura_id WHERE v.id IN"
        " (SELECT MAX(id) FROM versao_enunciado WHERE external_id LIKE 'STJ:%'"
        " GROUP BY external_id) ORDER BY v.id"
    ).fetchall():
        relacionados = temas_do_stf(json.loads(campos))
        if ultima_ligacao(conexao, ext) is None and ligar(
            conexao, ext, relacionados, MOTIVO_STJ, exec_id, fonte_id, captura_id
        ):
            novos.append(str(ext))
    for entrada in ler_json("ligacoes_conferidas")["entradas"]:
        ext = str(entrada["external_id"])
        existe = conexao.execute("SELECT 1 FROM enunciado WHERE external_id = ?", (ext,)).fetchone()
        if existe and ligar(conexao, ext, entrada["relacionados"], entrada["motivo"], exec_id):
            novos.append(ext)
    return novos


def relacionados_nos_dois_sentidos(
    ligacoes: Iterable[tuple[str, list[str]]],
) -> dict[str, list[dict[str, str | None]]]:
    """``external_id`` → enunciados ligados e aviso, nos dois sentidos, em ordem."""
    pares: set[tuple[str, str]] = set()
    for ext, relacionados in ligacoes:
        for outro in relacionados:
            pares |= {(ext, outro), (outro, ext)}
    saida: dict[str, list[dict[str, str | None]]] = {}
    for ext, outro in sorted(pares):
        tribunal = outro.split(":", 1)[0]
        aviso = f"há tema do {tribunal} sobre a mesma questão"
        saida.setdefault(ext, []).append(
            {"external_id": outro, "aviso": aviso if tribunal in ("STF", "STJ") else None}
        )
    return saida
