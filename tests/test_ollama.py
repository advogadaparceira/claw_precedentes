"""Provedor do Ollama com respostas falsas: nenhuma chamada sai daqui (brief 038)."""

import json
from typing import Any

import httpx
import pytest

from claw_precedentes import ia
from claw_precedentes.ia.ollama import (
    RESPOSTA_VAZIA,
    SAIDA_CORTADA,
    ModeloDiferente,
    PromptCortado,
    ProvedorOllama,
    RespostaIncompleta,
)

PROMPT = "Texto inventado. " * 60


def _resposta(texto: str = "{}", fim: str = "stop", lidos: int = 300) -> dict[str, Any]:
    return {"message": {"content": texto}, "done_reason": fim, "prompt_eval_count": lidos}


class Servidor:
    """Devolve as respostas em ordem e guarda os pedidos."""

    def __init__(self, *respostas: dict[str, Any], digest: str = ia.DIGEST_IA + "0032") -> None:
        self.respostas = list(respostas)
        self.modelos = [{"name": ia.MODELO_IA, "digest": digest}]
        self.pedidos: list[dict[str, Any]] = []

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        assert pedido.url.host == "localhost" and pedido.url.port == ia.PORTA_IA
        if pedido.url.path == "/api/tags":
            return httpx.Response(200, json={"models": self.modelos})
        assert pedido.url.path == "/api/chat"
        self.pedidos.append(json.loads(pedido.content))
        return httpx.Response(200, json=self.respostas.pop(0))


def _provedor(servidor: Servidor) -> ProvedorOllama:
    transporte = httpx.MockTransport(servidor.responder)
    return ProvedorOllama(
        ia.MODELO_IA, ia.DIGEST_IA, ia.PORTA_IA, ia.NUM_CTX_IA, transporte=transporte
    )


def test_opcoes_fixas_em_toda_chamada() -> None:
    servidor = Servidor(_resposta(" "), _resposta('{"a": 1}'))
    esquema = {"type": "object"}
    assert _provedor(servidor).gerar(PROMPT, esquema) == '{"a": 1}'
    assert len(servidor.pedidos) == 2
    for pedido, semente in zip(servidor.pedidos, (0, 1), strict=True):
        assert pedido["think"] is False and pedido["stream"] is False
        assert pedido["format"] == esquema
        assert pedido["messages"] == [{"role": "user", "content": PROMPT}]
        assert pedido["options"] == {
            "num_ctx": 8192,
            "temperature": 0,
            "seed": semente,
            "num_predict": 1024,
        }


def test_resposta_cortada_repete_com_mais_espaco() -> None:
    servidor = Servidor(_resposta("{", "length"), _resposta("{}"))
    assert _provedor(servidor).gerar(PROMPT) == "{}"
    segunda = servidor.pedidos[1]["options"]
    assert (segunda["seed"], segunda["num_predict"]) == (1, 2048)


@pytest.mark.parametrize(
    ("primeira", "segunda", "motivo"),
    [
        (_resposta(""), _resposta("  \n"), RESPOSTA_VAZIA),
        (_resposta("{", "length"), _resposta("{", "length"), SAIDA_CORTADA),
        (_resposta(""), _resposta("{", "length"), SAIDA_CORTADA),
        (_resposta("", "length"), _resposta(""), RESPOSTA_VAZIA),
    ],
)
def test_repeticao_que_nao_resolve(
    primeira: dict[str, Any], segunda: dict[str, Any], motivo: str
) -> None:
    servidor = Servidor(primeira, segunda)
    with pytest.raises(RespostaIncompleta) as erro:
        _provedor(servidor).gerar(PROMPT)
    assert str(erro.value) == motivo
    assert len(servidor.pedidos) == 2


@pytest.mark.parametrize("lidos", [0, 169, 8029, 8192])
def test_texto_lido_pela_metade_e_recusado_sem_repetir(lidos: int) -> None:
    assert len(PROMPT) == 1020  # ao menos 170 tokens
    servidor = Servidor(_resposta(lidos=lidos))
    with pytest.raises(PromptCortado, match=f"{lidos} tokens lidos"):
        _provedor(servidor).gerar(PROMPT)
    assert len(servidor.pedidos) == 1


def test_no_limite_da_leitura_e_aceito() -> None:
    for lidos in (170, 8028):
        provedor = _provedor(Servidor(_resposta(lidos=lidos)))
        assert provedor.gerar(PROMPT) == "{}"
        assert provedor.tokens_lidos == lidos


def test_digest_do_modelo() -> None:
    _provedor(Servidor()).conferir_modelo()
    with pytest.raises(ModeloDiferente, match="achado abc123"):
        _provedor(Servidor(digest="abc123")).conferir_modelo()
    vazio = Servidor()
    vazio.modelos = []
    with pytest.raises(ModeloDiferente, match="não está instalado"):
        _provedor(vazio).conferir_modelo()


def test_identificador_diz_modelo_digest_e_opcoes() -> None:
    assert _provedor(Servidor()).identificador == (
        "ollama:gemma4:12b-mlx@ded7a2735003:num_ctx=8192:t=0:seed=0"
    )
