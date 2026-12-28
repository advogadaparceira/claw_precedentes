"""O que a rodada procura nas notícias: tema que o tribunal já julgou e que está sem tese."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from claw_precedentes.leitura import tese_nao_coletada
from claw_precedentes.verificacao.comparacao import NoBanco, estagio, no_banco
from claw_precedentes.verificacao.paginas import sem_acento

COM_TESE = ("TEMA_RG", "TEMA_REPETITIVO", "RESP_RELEVANCIA", "IRDR", "IAC")
_SEM_JULGAMENTO = re.compile(
    r"nao admitid|nao conhecid|prejudicad|perda de objeto|sem resolu|indeferid|desafetad"
)
"""Transitou em julgado sem decidir a questão: não há tese a procurar."""


@dataclass(frozen=True)
class Suspeita:
    """Um enunciado já julgado, sem tese no banco."""

    external_id: str
    banco: NoBanco


def julgados_sem_tese(conexao: sqlite3.Connection, pasta: Path) -> list[Suspeita]:
    """Só com acórdão publicado ou trânsito na fonte oficial (brief 047, seção 2).

    O IRDR que o Pangea/BNP traz sem tese confiável fica de fora: ocuparia a rodada inteira.
    """
    suspeitas = []
    for (ext,) in conexao.execute(
        "SELECT external_id FROM enunciado WHERE especie IN (?, ?, ?, ?, ?) ORDER BY external_id",
        COM_TESE,
    ).fetchall():
        banco = no_banco(conexao, pasta, ext)
        if (
            banco is not None
            and not banco.tem_tese
            and estagio(banco.situacao) in (3, 4)
            and not _SEM_JULGAMENTO.search(sem_acento(banco.situacao or ""))
            and not tese_nao_coletada(banco.especie, banco.fonte_id, banco.texto_tipo)
        ):
            suspeitas.append(Suspeita(ext, banco))
    return suspeitas
