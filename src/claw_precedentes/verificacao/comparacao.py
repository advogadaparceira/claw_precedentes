"""Comparação entre o que a página diz e o que o banco guarda. Só código, sem IA."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from claw_precedentes import registro
from claw_precedentes.leitura import motivo_sem_tese
from claw_precedentes.verificacao.extracao import SINAL, Lido, palavras, processos
from claw_precedentes.verificacao.paginas import data_iso, sem_acento

CONFIRMA = "CONFIRMA"
LACUNA = "LACUNA"
DIVERGE = "DIVERGE"
NAO_SERVE = "NÃO SERVE"
MESMA_TESE = 0.6
"""Abaixo desta semelhança, o trecho citado é outro texto, e não a tese com palavra trocada."""
MINIMO_DE_PALAVRAS = 6
_CHAVES_DE_PROCESSO = (
    "numeroProcesso",
    "Leading Case:",
    "processosParadigma",
    "Representativos(s) da Controvérsia",
    "processos",
    "Processo",
)
_CLASSES = {
    "STF": r"\b(RE|ARE|AI|PSV)\b",
    "STJ": r"\b(REsp|EREsp|AREsp|EAREsp|RMS|CC|HC|PUIL|Pet)s?\b",
}


@dataclass(frozen=True)
class NoBanco:
    """O que o banco guarda de um enunciado."""

    external_id: str
    especie: str
    texto: str
    texto_tipo: str | None
    situacao: str | None
    processos: frozenset[str]
    datas: dict[int, str]
    versao_id: int | None = None
    fonte_id: str | None = None
    campos: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def tem_tese(self) -> bool:
        """O texto guardado é tese ou enunciado."""
        return self.texto_tipo in ("TESE", "ENUNCIADO")

    @property
    def estado(self) -> str:
        """Muda quando o texto ou a situação guardados mudam."""
        return f"{self.versao_id}|{self.situacao}"


@dataclass(frozen=True)
class Resultado:
    """Resultado da comparação, com os motivos em palavras."""

    tipo: str
    motivos: tuple[str, ...] = ()
    external_id: str | None = None


def estagio(situacao: str | None) -> int | None:
    """Ponto do andamento: 0 cancelado, 1 pendente, 2 julgado, 3 acórdão, 4 trânsito, 5 sem RG."""
    texto = sem_acento(situacao or "")
    if re.search(r"revisao|questao de ordem|desafeta|monocratica", texto):
        return None
    for valor, padrao in (
        (5, r"sem repercussao|nao ha repercussao|\brg negada"),
        (0, r"cancelad|revogad"),
        (1, r"acordao de repercussao geral publicad|merito pendente|em analise de rg"),
        (4, r"transito|transitad"),
        (3, r"acordao (de merito )?publicad|acordao de embargos"),
        (2, r"julgad"),
        (1, r"afeta|admi(tid|ss)|pendente|sobrest|em julgamento|suspens|vista"),
    ):
        if re.search(padrao, texto):
            return valor
    return None


def _de_processo(campos: Any) -> list[str]:
    if isinstance(campos, dict):
        achados = [json.dumps(campos[c], ensure_ascii=False) for c in campos if c in _CHAVES]
        return achados + [t for v in campos.values() for t in _de_processo(v)]
    return []


_CHAVES = frozenset(_CHAVES_DE_PROCESSO)


def _datas(situacao: str | None, campos: dict[str, Any]) -> dict[int, str]:
    datas = {}
    ponto, data = estagio(situacao), data_iso(situacao or "")
    if ponto and data:
        datas[ponto] = data
    for chave, valor in (("dataJulgamento", 2), ("dataPublicacaoAcordao", 3)):
        if re.fullmatch(r"\d{4}-\d\d-\d\d", str(campos.get(chave) or "")):
            datas[valor] = campos[chave]
    return datas


def no_banco(conexao: sqlite3.Connection, pasta: Path, external_id: str) -> NoBanco | None:
    """Texto, situação, processos e datas guardados; ``None`` se o enunciado não existe."""
    enunciado = conexao.execute(
        "SELECT especie FROM enunciado WHERE external_id = ?", (external_id,)
    ).fetchone()
    if enunciado is None:
        return None
    situacao = registro.ultima_situacao(conexao, external_id)
    versoes = conexao.execute(
        "SELECT v.id, v.caminho_txt, v.texto_tipo, v.campos_fonte_json, v.sha256_texto, c.fonte_id"
        " FROM versao_enunciado v JOIN captura c ON c.id = v.captura_id"
        " WHERE v.external_id = ? ORDER BY v.id DESC",
        (external_id,),
    ).fetchall()
    if not versoes:
        coleta = conexao.execute(
            "SELECT fonte_id FROM evento WHERE external_id = ? AND tipo_evento = 'COLETA' LIMIT 1",
            (external_id,),
        ).fetchone()
        fonte_id = coleta["fonte_id"] if coleta else None
        return NoBanco(
            external_id, enunciado[0], "", None, situacao, frozenset(), {}, fonte_id=fonte_id
        )
    atual = versoes[0]
    campos = json.loads(atual["campos_fonte_json"] or "{}")
    todos = [t for v in versoes for t in _de_processo(json.loads(v["campos_fonte_json"] or "{}"))]
    texto = (pasta / str(atual["caminho_txt"])).read_bytes().decode("utf-8")
    tipo = atual["texto_tipo"]
    if motivo_sem_tese(external_id, tipo, atual["sha256_texto"], texto) is not None:
        tipo = None
    return NoBanco(
        external_id,
        enunciado[0],
        texto,
        tipo,
        situacao,
        frozenset(processos(" ; ".join(todos))),
        _datas(situacao, campos),
        atual["id"],
        atual["fonte_id"],
        campos,
    )


def procurar(conexao: sqlite3.Connection, pasta: Path, lido: Lido) -> NoBanco | None:
    """O enunciado citado; no STJ, os temas de relevância seguem a numeração dos repetitivos."""
    ext = identificador(lido)
    if ext is None:
        return None
    outro = ext.replace("STJ:TEMA_REPETITIVO:", "STJ:RESP_RELEVANCIA:")
    return no_banco(conexao, pasta, ext) or no_banco(conexao, pasta, outro)


def identificador(lido: Lido) -> str | None:
    """``external_id`` do que a página cita; ``None`` se falta tribunal ou número."""
    especies = {
        "tema": "TEMA_RG" if lido.tribunal == "STF" else "TEMA_REPETITIVO",
        "sumula": "SUMULA",
        "sumula_vinculante": "SUMULA_VINCULANTE",
        "irdr": "IRDR",
        "iac": "IAC",
    }
    if not lido.tribunal or not lido.numero:
        return None
    return f"{lido.tribunal}:{especies[lido.tipo]}:{lido.numero}"


def _coerente(lido: Lido, banco: NoBanco | None) -> str | None:
    """Por que a página não identifica o enunciado com segurança; ``None`` se identifica."""
    if lido.tipo.startswith("sumula"):
        return None
    if not lido.processo:
        return "a página não traz o processo"
    if banco is not None and banco.processos:
        if processos(lido.processo) & banco.processos:
            return None
        return "o processo da página não é o do banco"
    padrao = _CLASSES.get(lido.tribunal)
    if padrao and not re.search(padrao, lido.processo):
        return "a classe do processo não é do tribunal"
    return None


def _casar_sinais(daqui: list[str], de_la: list[str]) -> list[str]:
    """Troca palavra com sinal estranho pela do outro texto que cabe nela."""
    if not any(SINAL in p for p in daqui):
        return daqui
    conhecidas, saida = set(de_la), []
    for palavra in daqui:
        if SINAL in palavra:
            molde = re.compile("".join(".{1,3}" if c == SINAL else re.escape(c) for c in palavra))
            palavra = next((c for c in sorted(conhecidas) if molde.fullmatch(c)), palavra)
        saida.append(palavra)
    return saida


def _contida(parte: list[str], todo: list[str]) -> bool:
    n = len(parte)
    return any(todo[i : i + n] == parte for i in range(len(todo) - n + 1))


def _so_numeracao(daqui: list[str], de_la: list[str]) -> bool:
    """A diferença é de espaço ou de número de item (``2``, ``ii``, ``b1``), não de palavra."""
    if "".join(daqui) == "".join(de_la):
        return True
    if daqui and de_la:
        juntos = daqui + de_la
        return all(_ITEM.fullmatch(p) for p in juntos) and any(
            re.fullmatch(r"[a-h]\d", p) for p in juntos
        )
    return all(_ITEM.fullmatch(p) for p in daqui + de_la)


_ITEM = re.compile(r"\d{1,2}|[ivx]{1,4}|[a-h]\d?|n")


_LETRA_COLADA = re.compile(r"\b([aeo])(?=[a-h]\)\s)")
"""``aplica aa) investimentos``: a letra do item colada na palavra anterior, no CSV do STJ."""


def diferencas_de_texto(citada: str, guardada: str) -> tuple[float, list[str]]:
    """Semelhança e palavras diferentes entre a tese citada e a guardada.

    Citação de parte da tese é igual, também quando a página a corta no fim; tese guardada que é
    só parte da citada não é.
    """
    guardada, citada = (_LETRA_COLADA.sub(r"\1 ", t) for t in (guardada, citada))
    b = [p for p, _, _ in palavras(guardada)]
    a = _casar_sinais([p for p, _, _ in palavras(citada)], b)
    if a == b or (len(a) >= MINIMO_DE_PALAVRAS and _contida(a, b)):
        return 1.0, []
    comparador = SequenceMatcher(None, a, b, autojunk=False)
    trocas = []
    for modo, i1, i2, j1, j2 in comparador.get_opcodes():
        daqui, de_la = a[i1:i2], b[j1:j2]
        cortada = i2 == len(a) and i1 >= MINIMO_DE_PALAVRAS and len(de_la) > len(daqui) + 8
        if modo == "equal" or _so_numeracao(daqui, de_la) or (cortada and len(daqui) <= 6):
            continue
        trocas.append(f"{' '.join(daqui) or '(nada)'} → {' '.join(de_la) or '(nada)'}")
    iguais = sum(m.size for m in comparador.get_matching_blocks())
    return iguais / max(1, min(len(a), len(b))), trocas


def comparar(lido: Lido, banco: NoBanco | None) -> Resultado:
    """``CONFIRMA``, ``LACUNA``, ``DIVERGE`` ou ``NÃO SERVE``."""
    ext = identificador(lido)
    if ext is None:
        return Resultado(NAO_SERVE, ("a página não diz o tribunal ou o número",))
    ext = banco.external_id if banco else ext
    if (motivo := _coerente(lido, banco)) is not None:
        return Resultado(NAO_SERVE, (motivo,), ext if banco else None)
    ponto = (
        estagio(lido.situacao) if lido.situacao else {True: 2, False: 1, None: None}[lido.julgado]
    )
    decidido = bool(lido.tese) or (ponto or 0) >= 2
    if banco is None:
        if decidido:
            return Resultado(LACUNA, ("o banco não tem este enunciado",), ext)
        return Resultado(NAO_SERVE, ("precedente sem julgamento, fora do banco",))
    guardado = estagio(banco.situacao)
    diferencas: list[str] = []
    confere_texto = False
    if lido.tese and banco.tem_tese:
        semelhanca, trocas = diferencas_de_texto(lido.tese, banco.texto)
        if trocas and semelhanca < MESMA_TESE:
            return Resultado(NAO_SERVE, ("o trecho citado não é a tese guardada",), ext)
        confere_texto = not trocas
        if trocas:
            diferencas.append("texto (página → banco): " + "; ".join(trocas[:5]))
    if guardado == 0 and ponto is not None and ponto >= 1:
        diferencas.append(f"situação: a página diz julgado e o banco diz {banco.situacao!r}")
    elif lido.situacao and guardado is not None and ponto is not None and ponto > guardado >= 2:
        diferencas.append(f"situação: página {lido.situacao!r}, banco {banco.situacao!r}")
    data = data_iso(lido.data_situacao)
    if (
        "embargos" not in lido.situacao
        and data
        and ponto in banco.datas
        and data not in banco.datas.values()
    ):
        diferencas.append(f"data de {lido.situacao!r}: página {data}, banco {banco.datas[ponto]}")
    if decidido and not banco.tem_tese and guardado not in (0, 5):
        falta = "tese citada na página" if lido.tese else "julgamento, sem a tese na página"
        return Resultado(LACUNA, (f"o banco não tem a tese: {falta}", *diferencas), ext)
    if decidido and guardado == 1:
        return Resultado(LACUNA, ("o banco não tem o julgamento", *diferencas), ext)
    if diferencas:
        return Resultado(DIVERGE, tuple(diferencas), ext)
    if ponto is None or (ponto == 1 and guardado != 1):
        if not confere_texto:
            return Resultado(NAO_SERVE, ("a página não traz tese nem julgamento a conferir",), ext)
    return Resultado(CONFIRMA, ("texto",) if confere_texto else ("situação",), ext)
