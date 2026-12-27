"""As suspeitas saem por regra; a análise da IA só avisa, e com trecho literal."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from claw_precedentes.comum.llm.falso import ProvedorFalso
from claw_precedentes.verificacao import analise, suspeitas
from claw_precedentes.verificacao.comparacao import no_banco
from tests.verificacao.apoio import TESE, criar_banco, por_enunciado


def _resposta(**negativas: str) -> str:
    return json.dumps(
        {
            c: {"resposta": c not in negativas, "trecho": negativas.get(c, "")}
            for c in analise.PERGUNTAS
        }
    )


def test_julgado_sem_tese_vem_marcado_como_vinculante(tmp_path: Path) -> None:
    conexao, exec_id = criar_banco(tmp_path)
    por_enunciado(conexao, tmp_path, exec_id, situacao="Acórdão de mérito publicado")
    (suspeita,) = suspeitas.montar(conexao, tmp_path, datetime.now(UTC))
    assert suspeita.external_id == "STF:TEMA_RG:9001"
    assert suspeitas.SEM_TESE in suspeita.motivos and suspeita.seria_vinculante
    conexao.close()


def test_tema_ainda_pendente_nao_e_julgado_sem_tese(tmp_path: Path) -> None:
    conexao, exec_id = criar_banco(tmp_path)
    por_enunciado(conexao, tmp_path, exec_id, situacao="Afetado")
    achadas = suspeitas.montar(conexao, tmp_path, datetime.now(UTC))
    assert not any(suspeitas.SEM_TESE in s.motivos for s in achadas)
    conexao.close()


def test_aviso_so_vale_com_trecho_literal() -> None:
    lida = analise.validar(_resposta(completo="feita em casa.", e_enunciado="inventado"), TESE)
    assert lida.avisos == {"completo": "feita em casa."}
    assert lida.sem_trecho == ("e_enunciado",)
    with pytest.raises(ValueError, match="três perguntas"):
        analise.validar('{"completo": true}', TESE)


def test_cada_versao_e_analisada_uma_vez(tmp_path: Path) -> None:
    conexao, exec_id = criar_banco(tmp_path)
    por_enunciado(conexao, tmp_path, exec_id, TESE, "TESE")
    provedor = ProvedorFalso([_resposta(completo="feita em casa.")])
    ((tribunal, banco),) = analise.pendentes(conexao, tmp_path, provedor.identificador)
    assert TESE in analise.montar_prompt(banco, tribunal)
    lida = analise.analisar(conexao, provedor, tribunal, banco, exec_id)
    assert lida is not None and "completo" in lida.avisos
    assert analise.pendentes(conexao, tmp_path, provedor.identificador) == []
    depois = no_banco(conexao, tmp_path, "STF:TEMA_RG:9001")
    assert depois is not None and depois.texto == TESE
    conexao.close()
