"""O comando ``verificar`` e a seção do relatório de qualidade."""

import json
from collections.abc import Iterator
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from claw_precedentes import cli, qualidade, verificacao
from claw_precedentes.banco.conexao import abrir
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.comum.llm.falso import ProvedorFalso
from claw_precedentes.config import Config
from claw_precedentes.ia import ollama, porteiro_cliente
from claw_precedentes.registro import gravar_evento
from claw_precedentes.verificacao import rodada
from claw_precedentes.verificacao.comparacao import DIVERGE, LACUNA
from tests.verificacao.apoio import URL, criar_banco, por_enunciado

EXT = "STF:TEMA_RG:9001"


class _Provedor(ProvedorFalso):
    fechado = False

    def __init__(self, *_: Any, **__: Any) -> None:
        super().__init__([])

    def conferir_modelo(self) -> None:
        if self.fechado:
            raise httpx.ConnectError("fechado")

    def fechar(self) -> None:
        pass


@pytest.fixture
def pasta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    conexao, exec_id = criar_banco(tmp_path)
    por_enunciado(conexao, tmp_path, exec_id)
    conexao.close()
    config = Config(tmp_path, "robo@exemplo.invalid", 0, 0, 1, "INFO")
    sem_site = httpx.MockTransport(lambda _: httpx.Response(404))
    monkeypatch.setattr(cli, "carregar_config", lambda: config)
    monkeypatch.setattr(cli, "configurar_log", lambda config: None)
    monkeypatch.setattr(ollama, "ProvedorOllama", _Provedor)
    monkeypatch.setattr(porteiro_cliente, "vez_do_modelo", lambda *_, **__: nullcontext())
    monkeypatch.setattr(
        rodada,
        "cliente_sem_guardar",
        lambda c: ClienteHttp(c, transporte=sem_site, dormir=lambda _: None),
    )
    yield tmp_path


def _fases(pasta: Path) -> list[tuple[str, str]]:
    conexao = abrir(pasta / cli.NOME_BANCO)
    linhas = conexao.execute(
        "SELECT fonte_id, fase FROM execucao_evento WHERE modulo = 'verificacao' ORDER BY id"
    ).fetchall()
    conexao.close()
    return [(f, fase) for f, fase in linhas]


def test_desligado_na_rodada_nao_faz_nada(pasta: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(verificacao, "BOLETINS_LIGADOS", False)
    assert cli.main(["verificar", "--da-rodada"]) == 0
    assert _fases(pasta) == []


def test_ollama_fechado_pula_o_passo(pasta: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_Provedor, "fechado", True)
    assert cli.main(["verificar", "--noticias"]) == cli.SAIDA_OLLAMA_FECHADO
    assert _fases(pasta)[-1] == ("acervo", "ERRO")


def test_boletins_nao_dependem_do_ollama(pasta: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_Provedor, "fechado", True)
    assert cli.main(["verificar", "--da-rodada"]) == 0
    assert _fases(pasta)[-1] == ("acervo", "CONCLUIDA")


def test_sites_fora_do_ar_nao_derrubam_o_comando(
    pasta: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["verificar", "--so", EXT]) == 0
    assert _fases(pasta)[-1] == ("alvos", "CONCLUIDA")
    assert json.loads(capsys.readouterr().out)["sites_pulados"]


def test_relatorio_mostra_lacuna_e_divergencia_com_o_link(pasta: Path) -> None:
    conexao = abrir(pasta / cli.NOME_BANCO)
    for tipo, evento, url in ((LACUNA, "LIGACAO", URL), (DIVERGE, "DIVERGENCIA", URL + "b/")):
        dados: dict[str, Any] = {
            "modulo": "verificacao",
            "resultado": tipo,
            "motivo": "situação: x",
        }
        campos = {"tribunal": "STF", "tipo": "tema", "numero": "9001", "tese": "É devida."}
        dados |= {"url": url, "campos": campos}
        gravar_evento(conexao, evento, dados, None, external_id=EXT)
    conexao.commit()
    medido = qualidade.medir(conexao, pasta, "ollama:falso", (), datetime.now(UTC))
    conexao.close()
    assert medido["verificacao"]["lacunas_abertas"] == {EXT: URL}
    assert medido["verificacao"]["teses_localizadas"] == {EXT: URL}
    assert "1 divergência nova apontada pelos boletins" in medido["pontos"]
    texto = qualidade.texto(medido)
    assert f"[{EXT}]({URL})" in texto and f"[{EXT}]({URL}b/)" in texto
    assert "não é tarefa do dono" in texto
    secao = texto.split("## Conferência por boletins e notícias")[1].split("##")[0]
    assert 0 < secao.count("\n- ") <= 5


def test_relatorio_avisa_que_o_passo_esta_desligado(
    pasta: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    conexao = abrir(pasta / cli.NOME_BANCO)
    monkeypatch.setattr(verificacao, "BOLETINS_LIGADOS", False)
    medido = qualidade.medir(conexao, pasta, "ollama:falso", (), datetime.now(UTC))
    conexao.close()
    texto = qualidade.texto(medido)
    assert "Passo desligado na rodada" in texto and "Divergências:" not in texto
