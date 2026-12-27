"""Quais páginas abrir: o código escolhe pelo título, pelo endereço e pelas palavras-chave."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence

from claw_precedentes.verificacao.paginas import Item, sem_acento
from claw_precedentes.verificacao.suspeitas import Suspeita

MINIMO_COMUM = 3
MINIMO_DE_PESO = 13.0
PESO_DO_TRIBUNAL = 6.0
POR_SUSPEITA = 3
_NOMES = {"STF": r"\bstf\b|supremo", "STJ": r"\bstj\b", "TST": r"\btst\b"}
_COMUNS = frozenset(
    "para pela pelo pelos pelas como que nao com sem dos das nos nas uma por sobre entre quando"
    " seus suas esse essa este esta aos lei art stf stj tst supremo tribunal decide tema tese"
    " recurso extraordinario especial controversia discute constituicao federal direito luz"
    " possibilidade necessidade direitos quais qual".split()
)


def _palavras(texto: str) -> set[str]:
    achadas = re.findall(r"[a-z]{3,}", sem_acento(texto))
    return {p[:-1] if p.endswith("s") else p for p in achadas if p not in _COMUNS}


def _do_numero(suspeita: Suspeita) -> re.Pattern[str]:
    numero = suspeita.external_id.rsplit(":", 1)[1]
    com_separador = f"{int(numero):,}".replace(",", r"[.\s-]?") if numero.isdigit() else numero
    nome = r"sumulas?(?:[\s-]vinculantes?)?" if ":SUMULA" in suspeita.external_id else r"temas?"
    return re.compile(rf"\b{nome}[\s-]{com_separador}(?![\d]|[.-]\d)")


def candidatas(suspeita: Suspeita, itens: Sequence[Item], pesos: dict[str, float]) -> list[Item]:
    """Até ``POR_SUSPEITA`` páginas: primeiro pelo número ou processo, depois pelo assunto."""
    numero, banco = _do_numero(suspeita), suspeita.banco
    questao = " ".join((banco.texto, str(banco.campos.get("titulo") or ""))) if banco else ""
    palavras = _palavras(questao)
    achadas: list[tuple[float, str, Item]] = []
    for item in itens:
        procura = item.procura
        digitos = re.sub(r"(?<=\d)[.-](?=\d)", "", procura)
        do_processo = banco is not None and any(
            re.search(rf"(?<!\d){p}(?!\d)", digitos) for p in banco.processos if len(p) >= 6
        )
        if numero.search(procura) or do_processo:
            peso = 1000.0
        else:
            comuns = palavras & _palavras(procura)
            peso = sum(pesos.get(p, 0.0) for p in comuns)
            if len(comuns) < MINIMO_COMUM or peso < MINIMO_DE_PESO:
                continue
            tribunal = suspeita.external_id.split(":", 1)[0]
            if re.search(_NOMES.get(tribunal, rf"\b{tribunal.lower()}\b"), procura):
                peso += PESO_DO_TRIBUNAL
        achadas.append((peso, item.data or "", item))
    achadas.sort(key=lambda a: a[:2], reverse=True)
    return [item for _, _, item in achadas[:POR_SUSPEITA]]


def pesos(itens: Iterable[Item]) -> dict[str, float]:
    """Peso de cada palavra na lista: quanto mais rara, maior."""
    total = 0
    contagem: Counter[str] = Counter()
    for item in itens:
        total += 1
        contagem.update(_palavras(item.procura))
    return {p: math.log(total / n) for p, n in contagem.items()}
