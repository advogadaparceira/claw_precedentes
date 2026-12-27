"""Guarda dos bytes originais de cada resposta e registro em ``captura``.

Também guarda a última página de uma fonte que abriu, mas com estrutura que o programa não
reconhece (``FonteInvalida``), em ``capturas/_falhas/<fonte>/``: sem ela não dá para saber o que
mudou no site. Essa página não entra no banco.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from claw_precedentes.banco.conexao import agora_utc
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.padronizacao import sha256_bytes

PASTA_FALHAS = "capturas/_falhas"
ESTRUTURA_DESCONHECIDA = "FonteInvalida"
"""Nome da exceção com que cada módulo de fonte recusa a estrutura (uma classe por módulo)."""
TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_EXTENSOES = {"text/csv": "csv", "application/json": "json", "text/html": "html"}


@dataclass(frozen=True)
class Captura:
    id: int
    fonte_id: str
    url: str
    sha256: str
    caminho: str
    conteudo: bytes
    tipo_conteudo: str | None
    reaproveitada: bool


def _extensao(url: str, tipo: str | None) -> str:
    if tipo == TIPO_XLSX:  # o endereço é o da página de exportação
        return "xlsx"
    sufixo = Path(urlsplit(url).path).suffix.lower().lstrip(".")
    if sufixo in {"csv", "json", "html", "pdf", "txt", "xml"}:
        return sufixo
    base = (tipo or "").split(";")[0].strip().lower()
    return _EXTENSOES.get(base, "bin")


def guardar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    fonte_id: str,
    url: str,
    resposta: httpx.Response,
    execucao_id: str,
) -> Captura:
    """Grava os bytes (se ainda não existem) e registra a captura."""
    tipo = resposta.headers.get("Content-Type")
    situacao, conteudo = resposta.status_code, resposta.content
    return _guardar(conexao, pasta_dados, fonte_id, url, conteudo, tipo, situacao, execucao_id)


def guardar_arquivo(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    fonte_id: str,
    url: str,
    arquivo: Path,
    execucao_id: str,
) -> Captura:
    """Captura de um arquivo entregue à mão; ``url`` é a página de onde ele foi exportado."""
    conteudo = arquivo.read_bytes()
    return _guardar(conexao, pasta_dados, fonte_id, url, conteudo, TIPO_XLSX, None, execucao_id)


def _guardar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    fonte_id: str,
    url: str,
    conteudo: bytes,
    tipo: str | None,
    situacao_http: int | None,
    execucao_id: str,
) -> Captura:
    sha = sha256_bytes(conteudo)
    anterior = conexao.execute(
        "SELECT caminho_arquivo FROM captura WHERE sha256_bytes = ? AND fonte_id = ?"
        " ORDER BY id LIMIT 1",
        (sha, fonte_id),
    ).fetchone()
    if anterior is not None and (pasta_dados / anterior[0]).exists():
        caminho = str(anterior[0])
        reaproveitada = True
    else:
        carimbo = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        hexa = sha.removeprefix("sha256:")
        caminho = f"capturas/{fonte_id}/{carimbo}_{hexa[:12]}.{_extensao(url, tipo)}"
        destino = pasta_dados / caminho
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        reaproveitada = False
    cursor = conexao.execute(
        "INSERT INTO captura (criado_em, ferramenta, fonte_id, url, http_status, tipo_conteudo,"
        " sha256_bytes, tamanho_bytes, caminho_arquivo, execucao_id)"
        " VALUES (?, 'coleta.captura', ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            fonte_id,
            url,
            situacao_http,
            tipo,
            sha,
            len(conteudo),
            caminho,
            execucao_id,
        ),
    )
    assert cursor.lastrowid is not None
    return Captura(cursor.lastrowid, fonte_id, url, sha, caminho, conteudo, tipo, reaproveitada)


class _ClienteQueLembra(ClienteHttp):
    """Cliente comum que lembra a última resposta entregue à fonte."""

    ultima: httpx.Response | None = None

    def obter(self, url: str) -> httpx.Response:
        self.ultima = super().obter(url)
        return self.ultima

    def postar(self, url: str, dados: dict[str, str]) -> httpx.Response:
        self.ultima = super().postar(url, dados)
        return self.ultima

    def postar_json(self, url: str, conteudo: dict[str, Any]) -> httpx.Response:
        self.ultima = super().postar_json(url, conteudo)
        return self.ultima


def guardar_falha(pasta_dados: Path, fonte_id: str, resposta: httpx.Response, erro: str) -> Path:
    """Grava a página não reconhecida e, ao lado, um ``.json`` com endereço, data e motivo."""
    pasta = pasta_dados / PASTA_FALHAS / fonte_id
    pasta.mkdir(parents=True, exist_ok=True)
    url, tipo = str(resposta.url), resposta.headers.get("Content-Type")
    carimbo = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    destino = pasta / f"{carimbo}.{_extensao(url, tipo)}"
    ficha = {
        "arquivo": destino.name,
        "url": url,
        "capturado_em": agora_utc(),
        "http_status": resposta.status_code,
        "tipo_conteudo": tipo,
        "erro": erro,
    }
    destino.write_bytes(resposta.content)
    (pasta / f"{carimbo}.ficha.json").write_text(
        json.dumps(ficha, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return destino


def falha_guardada(pasta_dados: Path, fonte_id: str, desde: str) -> str | None:
    """Caminho, dentro da pasta de dados, da última página não reconhecida a partir de ``desde``."""
    fichas = sorted((pasta_dados / PASTA_FALHAS / fonte_id).glob("*.ficha.json"))
    if not fichas:
        return None
    ficha = json.loads(fichas[-1].read_text(encoding="utf-8"))
    if ficha["capturado_em"] < desde:
        return None
    return f"{PASTA_FALHAS}/{fonte_id}/{ficha['arquivo']}"


@contextmanager
def cliente_da_fonte(
    config: Config, fonte_id: str, transporte: httpx.BaseTransport | None = None
) -> Iterator[ClienteHttp]:
    """Cliente para uma fonte; se a estrutura não for reconhecida, guarda a última página."""
    cliente = _ClienteQueLembra(config, transporte=transporte)
    with cliente:
        try:
            yield cliente
        except Exception as erro:
            if type(erro).__name__ == ESTRUTURA_DESCONHECIDA and cliente.ultima is not None:
                guardar_falha(config.pasta_dados, fonte_id, cliente.ultima, str(erro))
            raise
