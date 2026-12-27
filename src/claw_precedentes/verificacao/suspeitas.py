"""Suspeitas de falha no acervo, por regra e sem IA, com os que seriam vinculantes na frente."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from claw_precedentes.efeito import VINCULANTE, efeito_de, falta_o_transito
from claw_precedentes.verificacao.analise import avisos_abertos
from claw_precedentes.verificacao.comparacao import NoBanco, estagio, no_banco

COM_TESE = ("TEMA_RG", "TEMA_REPETITIVO", "RESP_RELEVANCIA", "IRDR", "IAC")
DIAS_SEM_RESPOSTA = 14
SEM_TESE = "julgado, sem tese"
NAO_CONVERTIDA = "situação não convertida"
CONTRADITORIA = "texto diz cancelado, situação diz em vigor"
SALTO = "salto de numeração sem explicação"
DIVERGENCIA = "divergência entre o site oficial e o Pangea"
AVISO_DA_IA = "a IA apontou defeito no texto"
SEM_RESPOSTA = "fonte oficial sem resposta há mais de 14 dias"


@dataclass(frozen=True)
class Suspeita:
    """Um enunciado a conferir e por quê; ``banco`` é nulo no salto de numeração."""

    external_id: str
    motivos: tuple[str, ...]
    seria_vinculante: bool
    banco: NoBanco | None


def _fontes_sem_resposta(conexao: sqlite3.Connection, agora: datetime) -> set[str]:
    paradas = set()
    for fonte_id, ultima in conexao.execute(
        "SELECT fonte_id, MAX(CASE WHEN fase = 'CONCLUIDA' THEN criado_em END)"
        " FROM execucao_evento WHERE modulo = 'coleta' AND fonte_id IS NOT NULL GROUP BY 1"
    ):
        if ultima is None:
            paradas.add(str(fonte_id))
            continue
        fim = datetime.fromisoformat(str(ultima).replace("Z", "+00:00"))
        if (agora - fim).days > DIAS_SEM_RESPOSTA:
            paradas.add(str(fonte_id))
    return paradas


def _divergentes(conexao: sqlite3.Connection) -> set[str]:
    return {
        str(ext)
        for (ext,) in conexao.execute(
            "SELECT DISTINCT external_id FROM evento WHERE tipo_evento = 'DIVERGENCIA'"
            " AND fonte_id LIKE 'pangea%' AND external_id IS NOT NULL"
        )
    }


def _convertidas(conexao: sqlite3.Connection) -> dict[str, tuple[str | None, str | None]]:
    """``external_id`` → (situação literal, situação convertida) mais novas."""
    situacoes = {}
    for ext, texto in conexao.execute(
        "SELECT external_id, dados_json FROM evento"
        " WHERE tipo_evento IN ('COLETA', 'MUDANCA_SITUACAO') ORDER BY criado_em, id"
    ):
        dados = json.loads(texto)
        literal = dados.get("situacao", dados.get("situacao_nova"))
        situacoes[str(ext)] = (literal, dados.get("situacao_convertida"))
    return situacoes


def _seria_vinculante(tribunal: str, banco: NoBanco) -> bool:
    """Pelas mesmas regras da entrega, supondo que a tese e a situação se confirmem."""
    efeito = efeito_de(banco.especie, tribunal, banco.situacao, banco.campos)
    if falta_o_transito(
        banco.external_id, banco.especie, tribunal, banco.situacao, "vigente", banco.campos
    ):
        return False
    return efeito.valor == VINCULANTE and estagio(banco.situacao) not in (0, 1, 5)


def montar(conexao: sqlite3.Connection, pasta: Path, agora: datetime) -> list[Suspeita]:
    """As cinco regras do brief 046 e os avisos da IA, primeiro os que seriam vinculantes."""
    paradas, divergentes = _fontes_sem_resposta(conexao, agora), _divergentes(conexao)
    convertidas, avisos = _convertidas(conexao), avisos_abertos(conexao)
    suspeitas = []
    for ext, tribunal in conexao.execute(
        "SELECT external_id, court_name FROM enunciado ORDER BY external_id"
    ).fetchall():
        banco = no_banco(conexao, pasta, ext)
        if banco is None:
            continue
        literal, convertida = convertidas.get(ext, (None, None))
        ponto = estagio(literal)
        motivos = []
        if banco.especie in COM_TESE and ponto in (2, 3, 4) and not banco.tem_tese:
            motivos.append(SEM_TESE)
        if literal is not None and convertida is None and ponto not in (0, 1, 5):
            motivos.append(NAO_CONVERTIDA)
        if convertida == "vigente" and re.match(r"\W*(cancelad|revogad)[ao]\b", banco.texto, re.I):
            motivos.append(CONTRADITORIA)
        if ext in divergentes:
            motivos.append(DIVERGENCIA)
        if ext in avisos:
            motivos.append(AVISO_DA_IA)
        if banco.fonte_id in paradas:
            motivos.append(SEM_RESPOSTA)
        if motivos:
            vinculante = _seria_vinculante(tribunal, banco)
            suspeitas.append(Suspeita(ext, tuple(motivos), vinculante, banco))
    for tribunal, especie, orgao, numero in conexao.execute(
        "SELECT DISTINCT court_name, especie, orgao, numero FROM salto_numeracao s"
        " WHERE explicacao LIKE 'não aparece%' AND NOT EXISTS (SELECT 1 FROM enunciado e"
        " WHERE e.court_name = s.court_name AND e.especie = s.especie AND e.numero = s.numero"
        " AND e.orgao IS s.orgao)"
    ):
        ext = ":".join(p for p in (tribunal, especie, orgao, numero) if p)
        suspeitas.append(Suspeita(ext, (SALTO,), False, None))
    return sorted(suspeitas, key=lambda s: (not s.seria_vinculante, SEM_TESE not in s.motivos))
