"""Página guardada quando a estrutura da fonte não é reconhecida (brief 042)."""

import json
from pathlib import Path

import httpx
import pytest

from claw_precedentes import cli
from claw_precedentes.coleta.captura import cliente_da_fonte, falha_guardada
from claw_precedentes.coleta.http import FalhaDeAcesso
from claw_precedentes.config import Config
from claw_precedentes.fontes import pangea, tnu_temas

URL = "https://exemplo.invalid/pagina"


def _responder(pedido: httpx.Request) -> httpx.Response:
    if pedido.url.path == "/robots.txt":
        return httpx.Response(404)
    return httpx.Response(200, content=b"<p>nova</p>", headers={"content-type": "text/html"})


def _config(pasta: Path) -> Config:
    return Config(pasta, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")


@pytest.mark.parametrize("excecao", [tnu_temas.FonteInvalida, pangea.FonteInvalida])
def test_estrutura_desconhecida_guarda_a_ultima_pagina(
    tmp_path: Path, excecao: type[Exception]
) -> None:
    transporte = httpx.MockTransport(_responder)
    with (
        pytest.raises(excecao),
        cliente_da_fonte(_config(tmp_path), "fonte-x", transporte) as cliente,
    ):
        cliente.obter(URL + "?n=1")
        cliente.obter(URL + "?n=2")
        raise excecao("sem tabela")
    caminho = falha_guardada(tmp_path, "fonte-x", "2026-01-01T00:00:00.000Z")
    assert caminho is not None and caminho.startswith("capturas/_falhas/fonte-x/")
    assert (tmp_path / caminho).read_bytes() == b"<p>nova</p>"
    (ficha,) = (tmp_path / "capturas/_falhas/fonte-x").glob("*.ficha.json")
    dados = json.loads(ficha.read_text(encoding="utf-8"))
    assert (dados["url"], dados["erro"]) == (URL + "?n=2", "sem tabela")
    # falha anterior à execução não é a dela
    assert falha_guardada(tmp_path, "fonte-x", "2999-01-01T00:00:00.000Z") is None
    assert falha_guardada(tmp_path, "outra", "2026-01-01T00:00:00.000Z") is None


def test_outro_erro_ou_sem_resposta_nao_guarda(tmp_path: Path) -> None:
    transporte = httpx.MockTransport(_responder)
    with (
        pytest.raises(FalhaDeAcesso),
        cliente_da_fonte(_config(tmp_path), "fonte-x", transporte) as cliente,
    ):
        cliente.obter(URL)
        raise FalhaDeAcesso("fora do ar")
    with (
        pytest.raises(tnu_temas.FonteInvalida),
        cliente_da_fonte(_config(tmp_path), "fonte-x", transporte),
    ):
        raise tnu_temas.FonteInvalida("nada foi lido")
    assert not (tmp_path / "capturas").exists()


def test_toda_coleta_usa_o_cliente_que_guarda() -> None:
    codigo = Path(cli.__file__).read_text(encoding="utf-8")
    assert "ClienteHttp(" not in codigo
    assert codigo.count("with cliente_da_fonte(config, ") == 4
