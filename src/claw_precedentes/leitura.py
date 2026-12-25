"""Conclusões calculadas na leitura do acervo, sem alterar o banco (brief 035).

O banco guarda o que a fonte publicou. Aqui se responde, por tabela fixa e sem IA, se a
repercussão geral foi negada, se um texto gravado como ``TESE`` não é tese e quais itens de
uma súmula foram cancelados.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from typing import Any

from claw_precedentes.vocabulario import ler_json

SITUACAO_RG_NEGADA = "Sem repercussão geral (lista de teses)"
CAMPO_RG = "Repercussão geral:"
PREFIXO_RG_NEGADA = "Não há repercussão geral"

_ROMANO = r"[IVXLC]+(?!\w)"
_ALINEA = r"(?:\s*,?\s*(?i:alínea)\s*[“\"'‘]?[a-z](?!\w)[”\"'’]?)?"
_ELEMENTO = _ROMANO + _ALINEA
_LISTA = rf"{_ELEMENTO}(?:(?:\s*,\s*(?:e\s+)?|\s+e\s+)(?:(?i:ite(?:m|ns))\s+)?{_ELEMENTO})*"
_CANCELADOS = re.compile(
    rf"(?i:\bcancelados?\s+(?:os?\s+)?ite(?:m|ns))\s+(?P<depois>{_LISTA})"
    rf"|(?i:\bite(?:m|ns))\s+(?P<antes>{_LISTA})"
    r"(?i:\s+da\s+súmula\s+n[.ºo°]*\s*\d+)?\s+(?i:cancelados?\b)"
)
_PARTES = re.compile(
    r"(?P<item>[IVXLC]+)(?!\w)(?:\s*,?\s*(?i:alínea)\s*[“\"'‘]?(?P<alinea>[a-z])(?!\w))?"
)
_COMECO_DE_ITEM = r"(?:^|[\n.;:!?”\"»)]\s*)"
_TRACO = r"\s*\*?\s*[-–—]"
_MARCA_DE_ITEM = re.compile(rf"{_COMECO_DE_ITEM}(?P<item>[IVXLC]+){_TRACO}")


@dataclass(frozen=True)
class ItemCancelado:
    """Item (e alínea) cancelado, se o texto guardado ainda o traz e o trecho que justifica."""

    item: str
    alinea: str | None
    no_texto_vigente: bool
    marca: str


def repercussao_geral_negada(
    especie: str, situacao_literal: str | None, campos_fonte: dict[str, Any] | None
) -> bool:
    """O STF negou a repercussão geral do tema, pela lista de teses ou pela página do tema."""
    if especie != "TEMA_RG":
        return False
    if situacao_literal == SITUACAO_RG_NEGADA:
        return True
    campos = (campos_fonte or {}).get("campos")
    valor = campos.get(CAMPO_RG) if isinstance(campos, dict) else None
    return str(valor or "").strip().startswith(PREFIXO_RG_NEGADA)


def _juntar(texto: str) -> str:
    return " ".join(texto.split()).casefold()


@cache
def _tabela_sem_tese() -> dict[str, Any]:
    dados = ler_json("textos_sem_tese")
    return {
        "prefixos": tuple((_juntar(p["prefixo"]), str(p["motivo"])) for p in dados["prefixos"]),
        "sem_conteudo": str(dados["sem_conteudo"]["motivo"]),
        "registros": {
            (r["external_id"], r["sha256_texto"]): str(r["motivo"]) for r in dados["registros"]
        },
    }


def motivo_sem_tese(
    external_id: str, texto_tipo: str | None, sha256_texto: str | None, texto: str | None
) -> str | None:
    """Por que um texto gravado como ``TESE`` não é tese; ``None`` quando é, ou não se aplica."""
    if texto_tipo != "TESE" or texto is None:
        return None
    tabela = _tabela_sem_tese()
    registro: str | None = tabela["registros"].get((external_id, sha256_texto))
    if registro is not None:
        return registro
    if not any(c.isalpha() for c in texto):
        return str(tabela["sem_conteudo"])
    normal = _juntar(texto)
    for prefixo, motivo in tabela["prefixos"]:
        if normal.startswith(prefixo):
            return str(motivo)
    return None


def _no_texto(texto: str | None, item: str, alinea: str | None) -> bool:
    """O texto ainda traz o item (``II - …``) e, se houver alínea, a alínea (``b)``) dentro dele."""
    marcas = list(_MARCA_DE_ITEM.finditer(texto or ""))
    for i, marca in enumerate(marcas):
        if marca.group("item") != item:
            continue
        if alinea is None:
            return True
        fim = marcas[i + 1].start() if i + 1 < len(marcas) else None
        corpo = (texto or "")[marca.end() : fim]
        if re.search(rf"(?<!\w){alinea}\)", corpo):
            return True
    return False


def itens_cancelados(
    campos_fonte: dict[str, Any] | None, situacao_literal: str | None, texto: str | None
) -> list[ItemCancelado]:
    """Itens que a fonte declara cancelados, sem repetir, na ordem em que aparecem.

    Fontes, nesta ordem: ``cabecalho``, situação literal e ``documento_pangea.observacao``.
    O mesmo item em duas fontes fica com a marca da primeira.
    """
    campos = campos_fonte or {}
    pangea = campos.get("documento_pangea")
    fontes = (
        campos.get("cabecalho"),
        situacao_literal,
        pangea.get("observacao") if isinstance(pangea, dict) else None,
    )
    achados: dict[tuple[str, str | None], ItemCancelado] = {}
    for fonte in fontes:
        if not isinstance(fonte, str):
            continue
        for trecho in _CANCELADOS.finditer(fonte):
            lista = trecho.group("depois") or trecho.group("antes")
            for parte in _PARTES.finditer(lista):
                chave = (parte.group("item"), parte.group("alinea"))
                if chave not in achados:
                    achados[chave] = ItemCancelado(
                        *chave, no_texto_vigente=_no_texto(texto, *chave), marca=trecho.group(0)
                    )
    return list(achados.values())
