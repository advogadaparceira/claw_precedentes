"""As suspeitas saem por regra; a análise da IA só avisa, e com trecho literal."""

import json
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


@pytest.mark.parametrize(
    ("situacao", "texto_tipo", "procura"),
    [
        ("Acórdão de mérito publicado", "QUESTAO", True),
        ("Trânsito em julgado", "QUESTAO", True),
        ("Mérito julgado", "QUESTAO", False),
        ("Afetado", "QUESTAO", False),
        ("Trânsito em julgado. Não admitido", "QUESTAO", False),
        ("Acórdão de mérito publicado", "TESE", False),
    ],
)
def test_so_procura_tese_de_tema_com_acordao_publicado(
    tmp_path: Path, situacao: str, texto_tipo: str, procura: bool
) -> None:
    conexao, exec_id = criar_banco(tmp_path)
    por_enunciado(conexao, tmp_path, exec_id, TESE, texto_tipo, situacao)
    achados = [s.external_id for s in suspeitas.julgados_sem_tese(conexao, tmp_path)]
    assert achados == ["STF:TEMA_RG:9001"] * procura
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
