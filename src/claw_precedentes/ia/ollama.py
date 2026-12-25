"""Provedor ``ProvedorLLM`` para o Ollama local (``/api/chat``), sem dado saindo da máquina.

Uma resposta só é aceita se o modelo leu o prompt inteiro e terminou de responder:

- **prompt cortado:** ``prompt_eval_count`` perto da janela ou baixo demais para o tamanho do
  texto levanta ``PromptCortado``, sem nova tentativa;
- **resposta cortada** (``done_reason = length``): repete uma vez, com outra semente e o dobro do
  limite de saída, porque o gemma4 pode repetir a saída sem parar;
- **resposta vazia:** repete uma vez, com outra semente.

A segunda resposta também ruim levanta ``RespostaIncompleta``, com o motivo dela.
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Mapping

import httpx

log = logging.getLogger(__name__)

RESPOSTA_VAZIA = "resposta_vazia"
SAIDA_CORTADA = "saida_cortada"
DIVISOR_DE_LEITURA = 6
"""Limite folgado: abaixo de ``len(prompt) / 6`` tokens lidos, o texto não foi lido inteiro."""


class PromptCortado(RuntimeError):
    """O Ollama leu menos que o prompt inteiro."""


class RespostaIncompleta(RuntimeError):
    """A resposta veio vazia ou cortada, e a repetição não resolveu."""


class ModeloDiferente(RuntimeError):
    """O modelo instalado não é o esperado (ausente ou com outro digest)."""


class ProvedorOllama:
    """Chama ``http://localhost:<porta>/api/chat`` com opções fixas e raciocínio desligado."""

    def __init__(
        self,
        modelo: str,
        digest: str,
        porta: int,
        num_ctx: int,
        *,
        num_predict: int = 1024,
        tempo_s: float = 300,
        transporte: httpx.BaseTransport | None = None,
    ) -> None:
        self.modelo = modelo
        self.digest = digest
        self.url = f"http://localhost:{porta}"
        self.num_ctx = num_ctx
        self.num_predict = num_predict
        self.tokens_lidos = 0
        """``prompt_eval_count`` da última resposta."""
        self._cliente = httpx.Client(timeout=tempo_s, transport=transporte)

    def conferir_modelo(self) -> None:
        """Levanta ``ModeloDiferente`` se o modelo instalado não tem o digest esperado."""
        resposta = self._cliente.get(f"{self.url}/api/tags")
        resposta.raise_for_status()
        achados = {str(m["name"]): str(m["digest"]) for m in resposta.json()["models"]}
        achado = achados.get(self.modelo)
        if achado is None:
            raise ModeloDiferente(f"{self.modelo} não está instalado em {self.url}")
        if not achado.removeprefix("sha256:").startswith(self.digest):
            raise ModeloDiferente(
                f"{self.modelo}: digest esperado {self.digest}…, achado {achado[:19]}…"
            )

    def gerar(self, prompt: str, schema: Mapping[str, object] | None = None) -> str:
        """Resposta completa do modelo, em JSON quando há ``schema``."""
        texto, motivo = self._pedir(prompt, schema, semente=0, limite=self.num_predict)
        if motivo is None:
            return texto
        log.warning("%s: %s; repetindo uma vez com outra semente", self.modelo, motivo)
        limite = 2 * self.num_predict if motivo == SAIDA_CORTADA else self.num_predict
        texto, motivo = self._pedir(prompt, schema, semente=1, limite=limite)
        if motivo is not None:
            raise RespostaIncompleta(motivo)
        return texto

    def _pedir(
        self, prompt: str, schema: Mapping[str, object] | None, semente: int, limite: int
    ) -> tuple[str, str | None]:
        """Uma chamada: o texto e o motivo de não servir, se houver."""
        corpo: dict[str, object] = {
            "model": self.modelo,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "options": {
                "num_ctx": self.num_ctx,
                "temperature": 0,
                "seed": semente,
                "num_predict": limite,
            },
        }
        if schema is not None:
            corpo["format"] = dict(schema)
        resposta = self._cliente.post(f"{self.url}/api/chat", content=json.dumps(corpo))
        resposta.raise_for_status()
        dados = resposta.json()
        self.tokens_lidos = int(dados.get("prompt_eval_count") or 0)
        minimo = math.ceil(len(prompt) / DIVISOR_DE_LEITURA)
        if self.tokens_lidos >= 0.98 * self.num_ctx:
            raise PromptCortado(
                f"prompt cortado: {self.tokens_lidos} tokens lidos, janela de {self.num_ctx}"
            )
        if self.tokens_lidos < minimo:
            raise PromptCortado(
                f"prompt cortado: {self.tokens_lidos} tokens lidos, esperados ao menos {minimo}"
            )
        texto = str(dados["message"].get("content") or "")
        if dados.get("done_reason") == "length":
            return texto, SAIDA_CORTADA
        return texto, None if texto.strip() else RESPOSTA_VAZIA

    @property
    def identificador(self) -> str:
        """Modelo, início do digest e opções da primeira chamada, para registro."""
        return f"ollama:{self.modelo}@{self.digest}:num_ctx={self.num_ctx}:t=0:seed=0"

    def esta_disponivel(self) -> bool:
        """Verdadeiro se o servidor responde em ``/api/tags``."""
        try:
            return self._cliente.get(f"{self.url}/api/tags").status_code == 200
        except httpx.HTTPError:
            return False

    def fechar(self) -> None:
        """Fecha a conexão."""
        self._cliente.close()
