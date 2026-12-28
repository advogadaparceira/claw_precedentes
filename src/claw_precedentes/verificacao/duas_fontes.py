"""Tese gravada quando duas fontes independentes a transcrevem igual (brief 047, seção 3).

O tribunal precisa já registrar o tema como julgado, ao menos uma das fontes é boletim de
tribunal, os processos batem com o banco e nenhuma fonte lida traz outro texto. O que se grava é
o texto do boletim, buscado de novo e conferido no PDF.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.verificacao import comparacao, paginas
from claw_precedentes.verificacao.extracao import Lido, processos

log = logging.getLogger(__name__)

METODO = "boletim_v1"
JULGADO = (2, 3, 4)
"""Estágios em que o tribunal já julgou: mérito julgado, acórdão publicado e trânsito."""


@dataclass(frozen=True)
class Transcricao:
    """A tese de um enunciado numa página lida."""

    veiculo: str
    oficial: bool
    url: str
    lido: Lido
    legivel: bool

    @property
    def letras(self) -> str:
        """Só letras e números, sem acento: o que conta como o mesmo texto na leitura."""
        return re.sub(r"[^a-z0-9]", "", paginas.sem_acento(self.lido.tese))


@dataclass(frozen=True)
class Decisao:
    """O que fazer com um enunciado; ``boletim`` é nulo quando a tese não pode ser gravada."""

    motivo: str
    boletim: Transcricao | None = None
    outra: Transcricao | None = None


@dataclass
class Resumo:
    """``external_id`` → origem gravada, ou por que não gravou."""

    gravadas: dict[str, str] = field(default_factory=dict)
    recusadas: dict[str, str] = field(default_factory=dict)


def transcricoes(
    conferencias: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, list[Transcricao]]:
    """Teses lidas em boletins e notícias, por enunciado."""
    oficiais = {str(f["veiculo"]) for f in paginas.fontes().values() if f.get("oficial")}
    achadas: dict[str, list[Transcricao]] = defaultdict(list)
    for dados in conferencias.values():
        if dados["resultado"] != comparacao.LACUNA or not dados["campos"].get("tese"):
            continue
        veiculo = str(dados["veiculo"])
        achadas[str(dados["external_id"])].append(
            Transcricao(
                veiculo,
                veiculo in oficiais,
                str(dados["url"]),
                Lido(**dados["campos"]),
                not dados.get("letras_trocadas_no_pdf"),
            )
        )
    return achadas


def decidir(banco: comparacao.NoBanco, lidas: list[Transcricao]) -> Decisao:
    """Aplica as quatro condições; a primeira que falha dá o motivo."""
    if banco.tem_tese:
        return Decisao("o banco já tem a tese")
    if comparacao.estagio(banco.situacao) not in JULGADO:
        return Decisao("o tribunal ainda não registra o tema como julgado")
    veiculos = {t.veiculo for t in lidas}
    if len(veiculos) < 2:
        return Decisao(f"tese em uma fonte só: {', '.join(sorted(veiculos))}")
    boletins = [t for t in lidas if t.oficial]
    if not boletins:
        return Decisao("nenhuma das fontes é boletim de tribunal")
    comuns = set.intersection(*(processos(t.lido.processo) for t in lidas))
    if not comuns or (banco.processos and not comuns & banco.processos):
        return Decisao("o processo não é o mesmo nas fontes e no banco")
    if len({t.letras for t in lidas}) > 1:
        return Decisao("as fontes trazem textos diferentes")
    boletim = next((t for t in boletins if t.legivel), None)
    if boletim is None:
        return Decisao("o PDF do boletim troca letras por sinais: não serve para copiar")
    outra = next(t for t in lidas if t.veiculo != boletim.veiculo)
    return Decisao("mesmo texto em duas fontes", boletim, outra)


def _origem(tribunal: str, decisao: Decisao) -> str:
    assert decisao.boletim is not None and decisao.outra is not None
    return (
        f"Tese do {tribunal}, transcrita no {decisao.boletim.veiculo} e no {decisao.outra.veiculo}"
    )


def _registrar_fonte(conexao: sqlite3.Connection, tribunal: str, decisao: Decisao) -> str:
    """Fonte com as duas origens no nome."""
    assert decisao.boletim is not None and decisao.outra is not None
    apelidos = [
        re.sub(r"[^a-z0-9]+", "-", paginas.sem_acento(t.veiculo)).strip("-")
        for t in (decisao.boletim, decisao.outra)
    ]
    fonte_id = f"{registro.PREFIXO_COPIA}{tribunal.lower()}-{'-e-'.join(apelidos)}"
    if mais_recente(conexao, "fonte", "fonte_id", fonte_id) is None:
        conexao.execute(
            "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
            " solucao_tecnica, enderecos_json, regras_acesso_json)"
            " VALUES (?, 'verificacao.duas_fontes', ?, ?, ?, 'PDF', '{}',"
            " '{\"robots_txt\": true}')",
            (agora_utc(), fonte_id, tribunal, _origem(tribunal, decisao)),
        )
    return fonte_id


def gravadas(conexao: sqlite3.Connection) -> list[str]:
    """Enunciados cujo texto vigente veio de duas fontes."""
    return sorted(
        str(ext)
        for (ext,) in conexao.execute(
            "SELECT external_id FROM versao_enunciado WHERE id IN"
            " (SELECT MAX(id) FROM versao_enunciado GROUP BY external_id)"
            " AND json_extract(campos_fonte_json, '$.metodo_texto') = ?",
            (METODO,),
        )
    )


def _ainda_no_boletim(resposta: httpx.Response, fonte: dict[str, Any], t: Transcricao) -> bool:
    """A tese lida antes está, igual, no PDF buscado agora."""
    chave = (t.lido.tribunal, t.lido.tipo, t.lido.numero, t.lido.tese)
    temas = paginas.leitor_de(fonte)(resposta.content)
    return any((n.tribunal, n.tipo, n.numero, n.tese) == chave for n in temas)


def gravar(
    conexao: sqlite3.Connection,
    pasta: Path,
    conferencias: dict[tuple[str, str], dict[str, Any]],
    obter: Callable[[str], httpx.Response],
    exec_id: str,
) -> Resumo:
    """Grava as teses que passam nas condições; as outras ficam na lista, com o motivo."""
    resumo = Resumo()
    por_veiculo = {str(f["veiculo"]): f for f in paginas.fontes().values()}
    for ext, lidas in sorted(transcricoes(conferencias).items()):
        banco = comparacao.no_banco(conexao, pasta, ext)
        if banco is None:
            resumo.recusadas[ext] = "o banco não tem este enunciado"
            continue
        decisao = decidir(banco, lidas)
        if decisao.boletim is None or decisao.outra is None:
            resumo.recusadas[ext] = decisao.motivo
            continue
        boletim = decisao.boletim
        try:
            resposta = obter(boletim.url)
        except Exception as erro:  # bloqueio, teto ou rede: fica para a próxima rodada
            resumo.recusadas[ext] = f"boletim não relido: {type(erro).__name__}"
            continue
        if resposta.status_code >= 400 or not _ainda_no_boletim(
            resposta, por_veiculo[boletim.veiculo], boletim
        ):
            resumo.recusadas[ext] = "a tese não foi achada de novo no PDF do boletim"
            continue
        tribunal = boletim.lido.tribunal
        fonte_id = _registrar_fonte(conexao, tribunal, decisao)
        captura = guardar(conexao, pasta, fonte_id, boletim.url, resposta, exec_id)
        registro.registrar_versao(
            conexao,
            pasta,
            registro.Enunciado(ext, tribunal, banco.especie, None, ext.rsplit(":", 1)[1], fonte_id),
            boletim.lido.tese,
            "TESE",
            {
                **{c: v for c, v in banco.campos.items() if c in ("campos", "titulo")},
                "metodo_texto": METODO,
                "origem": _origem(tribunal, decisao),
                "outra_fonte": decisao.outra.url,
                "url_pagina": boletim.url,
            },
            captura.id,
            exec_id,
            situacao=banco.situacao,
        )
        registro.reconverter_situacao(conexao, ext, exec_id)
        conexao.commit()
        resumo.gravadas[ext] = _origem(tribunal, decisao)
        log.info("%s: %s", ext, resumo.gravadas[ext])
    return resumo
