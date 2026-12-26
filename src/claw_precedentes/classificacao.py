"""Classificação por IA local da área do direito (briefs 031, 038, 040 e 041).

A IA nunca escreve nem altera texto jurídico: só escolhe valores dos vocabulários copiados do
``pandora_96`` e cita o trecho literal do enunciado que justifica a escolha. Tipo de ato e
hierarquia vêm de tabela fixa e nunca passam pela IA (regra 12). ``legal_category_1`` (público ou
privado) também: sai da primeira área, por ``area_publico_privado.json``.

Cada resposta é validada:
- ``legal_category_2`` com 1 a 3 valores e o primeiro, a área principal, no vocabulário; os
  secundários fora do vocabulário são descartados e ficam em ``areas_descartadas`` (brief 042);
- ``trecho`` presente, literalmente, no texto (sem diferença de espaços);
- ``confianca`` entre 0 e 1.

Resposta válida: uma linha em ``classificacao`` e um evento ``CLASSIFICACAO``. Resposta
inválida: só o evento ``CLASSIFICACAO`` com ``aceita`` falso e o motivo. Reclassificar nunca
apaga a anterior. No acervo, cada rejeitada ganha uma segunda tentativa, e só uma. A
classificação fica só no banco: a exportação não a leva.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from claw_precedentes.banco.conexao import agora_utc
from claw_precedentes.comum.llm import json_reparo
from claw_precedentes.comum.llm.provedor import ProvedorLLM
from claw_precedentes.ia.porteiro_cliente import SemVez
from claw_precedentes.registro import gravar_evento
from claw_precedentes.vocabulario import ler_json, publico_ou_privado

log = logging.getLogger(__name__)

PROMPT_VERSAO = "cls_v2"
PROMPT_SEGUNDA = "cls_v2_r2"
"""Segunda tentativa: o ``cls_v2`` com o motivo da recusa no fim."""
FERRAMENTA = "claw_precedentes.classificacao"
MAX_CATEGORIAS = 3
FORA_DO_VOCABULARIO = "legal_category_2 fora do vocabulário"
FREIO_ITENS = 500
FREIO_REJEITADAS = 0.15
"""O acervo para se mais que esta parte das primeiras ``FREIO_ITENS`` respostas for rejeitada."""


def _codigos(nome: str) -> list[str]:
    return [str(v["codigo"]) for v in ler_json(nome)["valores"]]


SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "legal_category_2": {"type": "array", "items": {"type": "string"}},
        "trecho": {"type": "string"},
        "confianca": {"type": "number"},
    },
    "required": ["legal_category_2", "trecho", "confianca"],
}


class ClassificacaoRejeitada(ValueError):
    """A resposta do modelo não passou na validação."""


@dataclass(frozen=True)
class Classificacao:
    """Resposta validada."""

    categoria_1: str
    categorias_2: list[str]
    trecho: str
    confianca: float
    descartadas: list[str] = field(default_factory=list)


def _aviso_da_recusa(motivo: str) -> str:
    if motivo.startswith("trecho"):
        regra = "copie o trecho do enunciado letra por letra"
    elif motivo.startswith("legal_category_2"):
        regra = f"use só as áreas da lista, de 1 a {MAX_CATEGORIAS}, escritas como estão nela"
    else:
        regra = "responda só com o JSON pedido, com todos os campos"
    return f"Sua resposta anterior foi recusada ({motivo}): {regra}.\n"


def montar_prompt(texto: str, tribunal: str, especie: str, recusa: str | None = None) -> str:
    """Prompt ``cls_v2``: vocabulário fechado, texto inteiro e saída em JSON.

    Com ``recusa`` (o motivo), é o ``cls_v2_r2``: o mesmo, com o motivo e a regra no fim.
    """
    prompt = (
        "Você classifica enunciados de jurisprudência brasileira por área do direito.\n"
        "Responda só com JSON nos campos legal_category_2, trecho e confianca.\n"
        f"- legal_category_2: de 1 a {MAX_CATEGORIAS} valores, só desta lista, o mais central"
        f" primeiro: {', '.join(_codigos('legal_category_2'))}.\n"
        "- trecho: copie, sem alterar uma letra, a frase do enunciado que justifica a área.\n"
        "- confianca: número de 0 a 1.\n"
        "Não reescreva nem resuma o enunciado.\n"
        f"Tribunal: {tribunal}. Espécie: {especie}.\n"
        f"Enunciado:\n{texto}\n"
    )
    return prompt if recusa is None else prompt + _aviso_da_recusa(recusa)


def _espacos(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


def validar(resposta: str, texto: str) -> Classificacao:
    """Valida a resposta do modelo contra o vocabulário e o texto; público/privado vem da tabela."""
    dados = json_reparo.carregar(resposta)
    if dados is None:
        raise ClassificacaoRejeitada("resposta sem JSON legível")
    categorias_2 = dados.get("legal_category_2")
    if not isinstance(categorias_2, list) or not 1 <= len(categorias_2) <= MAX_CATEGORIAS:
        raise ClassificacaoRejeitada(f"legal_category_2 inválida: {categorias_2!r}")
    vocabulario = _codigos("legal_category_2")
    fora = [c for c in categorias_2 if c not in vocabulario]
    if categorias_2[0] in fora:
        raise ClassificacaoRejeitada(f"{FORA_DO_VOCABULARIO}: {fora}")
    trecho = dados.get("trecho")
    if not isinstance(trecho, str) or not trecho.strip():
        raise ClassificacaoRejeitada("trecho ausente")
    if _espacos(trecho) not in _espacos(texto):
        raise ClassificacaoRejeitada("trecho não está literalmente no enunciado")
    confianca = dados.get("confianca")
    if isinstance(confianca, bool) or not isinstance(confianca, int | float):
        raise ClassificacaoRejeitada(f"confianca inválida: {confianca!r}")
    if not 0 <= float(confianca) <= 1:
        raise ClassificacaoRejeitada(f"confianca fora de 0 a 1: {confianca!r}")
    areas = [str(c) for c in categorias_2 if c not in fora]
    return Classificacao(
        publico_ou_privado(areas[0]), areas, trecho, float(confianca), [str(c) for c in fora]
    )


@dataclass(frozen=True)
class Alvo:
    """Versão vigente de um enunciado, a classificar."""

    external_id: str
    versao_id: int
    court_name: str
    especie: str
    texto: str


def alvos(conexao: sqlite3.Connection, pasta_dados: Path) -> list[Alvo]:
    """Versões vigentes (última versão não marcada como erro), em ordem de ``external_id``."""
    erradas = {
        int(json.loads(d)["versao_id_errada"])
        for (d,) in conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'REVISAO_HUMANA'"
            " AND json_extract(dados_json, '$.versao_id_errada') IS NOT NULL"
        )
    }
    vigentes: dict[str, sqlite3.Row] = {}
    for linha in conexao.execute(
        "SELECT v.id, v.external_id, v.caminho_txt, e.court_name, e.especie"
        " FROM versao_enunciado v JOIN enunciado e ON e.external_id = v.external_id"
        " ORDER BY v.id"
    ):
        if linha["id"] not in erradas:
            vigentes[linha["external_id"]] = linha
    return [
        Alvo(
            ext,
            int(v["id"]),
            v["court_name"],
            v["especie"],
            (pasta_dados / v["caminho_txt"]).read_bytes().decode("utf-8"),
        )
        for ext, v in sorted(vigentes.items())
    ]


def alvos_dos_pares(
    conexao: sqlite3.Connection, pasta_dados: Path, pares: Iterable[tuple[str, int]]
) -> list[Alvo]:
    """Alvos de pares ``(external_id, versao_id)`` já sorteados, na mesma ordem.

    Vale a versão do par, mesmo que hoje haja outra. Par que não existe é erro.
    """
    achados = []
    for external_id, versao_id in pares:
        linha = conexao.execute(
            "SELECT v.caminho_txt, e.court_name, e.especie FROM versao_enunciado v"
            " JOIN enunciado e ON e.external_id = v.external_id"
            " WHERE v.id = ? AND v.external_id = ?",
            (versao_id, external_id),
        ).fetchone()
        if linha is None:
            raise ValueError(f"não há a versão {versao_id} de {external_id}")
        texto = (pasta_dados / linha["caminho_txt"]).read_bytes().decode("utf-8")
        achados.append(Alvo(external_id, versao_id, linha["court_name"], linha["especie"], texto))
    return achados


def feitos(conexao: sqlite3.Connection, modelo: str, prompt_versao: str) -> set[int]:
    """Versões já respondidas por este modelo com este prompt, aceitas ou rejeitadas."""
    aceitas = conexao.execute(
        "SELECT versao_id FROM classificacao WHERE modelo = ? AND prompt_versao = ?",
        (modelo, prompt_versao),
    )
    eventos = conexao.execute(
        "SELECT json_extract(dados_json, '$.versao_id') FROM evento"
        " WHERE tipo_evento = 'CLASSIFICACAO' AND json_extract(dados_json, '$.modelo') = ?"
        " AND json_extract(dados_json, '$.prompt_versao') = ?",
        (modelo, prompt_versao),
    )
    return {int(v) for (v,) in (*aceitas, *eventos)}


def recusadas(conexao: sqlite3.Connection, modelo: str) -> dict[int, str]:
    """Versões rejeitadas no ``cls_v2`` que ainda não tiveram a segunda tentativa → motivo."""
    com_segunda = feitos(conexao, modelo, PROMPT_SEGUNDA)
    return {
        int(versao_id): str(motivo)
        for versao_id, motivo in conexao.execute(
            "SELECT json_extract(dados_json, '$.versao_id'), json_extract(dados_json, '$.motivo')"
            " FROM evento WHERE tipo_evento = 'CLASSIFICACAO'"
            " AND json_extract(dados_json, '$.modelo') = ?"
            " AND json_extract(dados_json, '$.prompt_versao') = ?"
            " AND json_extract(dados_json, '$.aceita') = 0 ORDER BY id",
            (modelo, PROMPT_VERSAO),
        )
        if int(versao_id) not in com_segunda
    }


def muitas_rejeitadas(conexao: sqlite3.Connection, modelo: str, prompt_versao: str) -> bool:
    """Freio: rejeitadas demais nas primeiras respostas deste modelo com este prompt."""
    aceitas = [
        bool(aceita)
        for (aceita,) in conexao.execute(
            "SELECT json_extract(dados_json, '$.aceita') FROM evento"
            " WHERE tipo_evento = 'CLASSIFICACAO' AND json_extract(dados_json, '$.modelo') = ?"
            " AND json_extract(dados_json, '$.prompt_versao') = ? ORDER BY id LIMIT ?",
            (modelo, prompt_versao, FREIO_ITENS),
        )
    ]
    return len(aceitas) == FREIO_ITENS and aceitas.count(False) > FREIO_REJEITADAS * FREIO_ITENS


def amostra(todos: Iterable[Alvo], tamanho: int = 50) -> list[Alvo]:
    """Amostra reprodutível: os ``tamanho`` primeiros pelo sha256 do ``external_id``."""
    return sorted(todos, key=lambda a: hashlib.sha256(a.external_id.encode()).hexdigest())[:tamanho]


def classificar(
    conexao: sqlite3.Connection,
    provedor: ProvedorLLM,
    alvo: Alvo,
    execucao_id: str,
    recusa: str | None = None,
) -> Classificacao | None:
    """Classifica um enunciado e grava; devolve a classificação ou ``None`` se rejeitada.

    ``recusa`` é o motivo da primeira rejeição e faz desta a segunda tentativa.
    """
    prompt_versao = PROMPT_VERSAO if recusa is None else PROMPT_SEGUNDA
    base = {
        "versao_id": alvo.versao_id,
        "modelo": provedor.identificador,
        "prompt_versao": prompt_versao,
    }
    resposta = ""
    try:
        prompt = montar_prompt(alvo.texto, alvo.court_name, alvo.especie, recusa)
        resposta = provedor.gerar(prompt, SCHEMA)
        resultado = validar(resposta, alvo.texto)
    except (ClassificacaoRejeitada, RuntimeError) as erro:
        gravar_evento(
            conexao,
            "CLASSIFICACAO",
            {**base, "aceita": False, "motivo": str(erro), "resposta": resposta[:2000]},
            execucao_id,
            external_id=alvo.external_id,
        )
        conexao.commit()
        return None
    _gravar_aceita(conexao, alvo, resultado, base, execucao_id)
    conexao.commit()
    return resultado


def _gravar_aceita(
    conexao: sqlite3.Connection,
    alvo: Alvo,
    resultado: Classificacao,
    base: Mapping[str, Any],
    execucao_id: str,
    marcas: Mapping[str, Any] | None = None,
) -> None:
    """Uma linha em ``classificacao`` e o evento correspondente; ``marcas`` vai nos dois."""
    campos: dict[str, Any] = {
        "legal_category_1": resultado.categoria_1,
        "legal_category_1_origem": "tabela",
        "legal_category_2": resultado.categorias_2,
        **(marcas or {}),
    }
    if resultado.descartadas:
        campos["areas_descartadas"] = resultado.descartadas
    cursor = conexao.execute(
        "INSERT INTO classificacao (criado_em, modelo, prompt_versao, ferramenta, confianca,"
        " external_id, versao_id, campos_json, trechos_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            base["modelo"],
            base["prompt_versao"],
            FERRAMENTA,
            resultado.confianca,
            alvo.external_id,
            alvo.versao_id,
            json.dumps(campos, ensure_ascii=False, sort_keys=True),
            json.dumps({"trecho": resultado.trecho}, ensure_ascii=False),
        ),
    )
    gravar_evento(
        conexao,
        "CLASSIFICACAO",
        {**base, "aceita": True, "classificacao_id": cursor.lastrowid, **campos},
        execucao_id,
        external_id=alvo.external_id,
    )


def revalidar(
    conexao: sqlite3.Connection, modelo: str, todos: Iterable[Alvo], execucao_id: str
) -> dict[str, int]:
    """Reaproveita, sem chamar a IA, respostas recusadas só por área fora do vocabulário.

    Vale para textos recusados nas duas tentativas e sem resposta aceita. Tenta primeiro a
    segunda resposta e depois a primeira. A que passa na validação atual vira linha nova em
    ``classificacao``, com o ``prompt_versao`` dela, ``revalidada`` e o evento de origem.
    """
    respostas: dict[int, dict[str, tuple[int, dict[str, Any]]]] = {}
    aceitas: set[int] = set()
    for evento_id, texto in conexao.execute(
        "SELECT id, dados_json FROM evento WHERE tipo_evento = 'CLASSIFICACAO'"
        " AND json_extract(dados_json, '$.modelo') = ? ORDER BY id",
        (modelo,),
    ):
        dados = json.loads(texto)
        if dados["prompt_versao"] not in (PROMPT_VERSAO, PROMPT_SEGUNDA):
            continue
        if dados["aceita"]:
            aceitas.add(dados["versao_id"])
        else:
            por_prompt = respostas.setdefault(dados["versao_id"], {})
            por_prompt[dados["prompt_versao"]] = (evento_id, dados)
    contagens = {"recusados_duas_vezes": 0, "revalidadas": 0, "continuam_recusados": 0}
    for alvo in todos:
        guardadas = respostas.get(alvo.versao_id, {})
        if alvo.versao_id in aceitas or PROMPT_SEGUNDA not in guardadas:
            continue
        contagens["recusados_duas_vezes"] += 1
        for prompt_versao in (PROMPT_SEGUNDA, PROMPT_VERSAO):
            evento_id, dados = guardadas.get(prompt_versao, (0, {"motivo": ""}))
            if not str(dados["motivo"]).startswith(FORA_DO_VOCABULARIO):
                continue
            try:
                resultado = validar(dados["resposta"], alvo.texto)
            except ClassificacaoRejeitada:
                continue
            base = {
                "versao_id": alvo.versao_id,
                "modelo": modelo,
                "prompt_versao": prompt_versao,
            }
            marcas = {"revalidada": True, "evento_de_origem": evento_id}
            _gravar_aceita(conexao, alvo, resultado, base, execucao_id, marcas)
            contagens["revalidadas"] += 1
            break
        else:
            contagens["continuam_recusados"] += 1
    conexao.commit()
    return contagens


class VezAberta(Protocol):
    """O que a rodada usa da vez na fila de memória."""

    def deve_devolver(self) -> bool:
        """Se é hora de sair e pedir a vez de novo."""
        ...


@dataclass
class Espera:
    """Espera pela vez entre uma tentativa e outra, até um limite somado na rodada."""

    intervalo_s: float
    limite_s: float
    dormir: Callable[[float], None] = time.sleep
    relogio: Callable[[], float] = time.monotonic
    esperado_s: float = 0

    def outra_vez(self, gasto_s: float) -> bool:
        """Soma o que a última tentativa gastou e dorme; falso se passaria do limite."""
        self.esperado_s += gasto_s
        if self.esperado_s + self.intervalo_s > self.limite_s:
            return False
        self.dormir(self.intervalo_s)
        self.esperado_s += self.intervalo_s
        return True


@dataclass
class Rodada:
    """O que foi respondido e por que parou antes do fim, se parou."""

    respostas: list[tuple[Alvo, Classificacao | None]] = field(default_factory=list)
    sem_vez: SemVez | None = None
    freada: bool = False

    def contagens(self) -> dict[str, int]:
        """Aceitas e rejeitadas até aqui."""
        aceitas = sum(1 for _, resposta in self.respostas if resposta is not None)
        return {"aceitas": aceitas, "rejeitadas": len(self.respostas) - aceitas}


def classificar_fila(
    conexao: sqlite3.Connection,
    provedor: ProvedorLLM,
    fila: Sequence[Alvo],
    execucao_id: str,
    pedir_vez: Callable[[], AbstractContextManager[VezAberta]],
    com_freio: bool = False,
    recusas: Mapping[int, str] | None = None,
    espera: Espera | None = None,
    rodada: Rodada | None = None,
) -> Rodada:
    """Classifica a fila com a vez na mão, e a devolve a quem espera entre um item e outro.

    Sem a vez, na entrada ou no meio: com ``espera``, tenta de novo até o limite dela; sem
    ``espera``, ou passado o limite, para, e o que falta fica para a próxima rodada.
    ``com_freio`` para a rodada, e as seguintes, se ``muitas_rejeitadas``. ``recusas``
    (``versao_id`` → motivo) faz da fila uma segunda tentativa. ``rodada`` recebe as respostas
    uma a uma, para que quem chama as tenha mesmo se o programa for interrompido.
    """
    modelo = provedor.identificador
    rodada = Rodada() if rodada is None else rodada
    rodada.freada = com_freio and muitas_rejeitadas(conexao, modelo, PROMPT_VERSAO)
    respondidas = len(feitos(conexao, modelo, PROMPT_VERSAO))
    feitas = 0
    while not rodada.freada and feitas < len(fila):
        inicio = espera.relogio() if espera else 0.0
        try:
            with pedir_vez() as vez:
                for alvo in fila[feitas:]:
                    recusa = recusas[alvo.versao_id] if recusas is not None else None
                    resposta = classificar(conexao, provedor, alvo, execucao_id, recusa)
                    rodada.respostas.append((alvo, resposta))
                    feitas += 1
                    if com_freio and respondidas + feitas == FREIO_ITENS:
                        rodada.freada = muitas_rejeitadas(conexao, modelo, PROMPT_VERSAO)
                    if rodada.freada or vez.deve_devolver():
                        break
        except SemVez as motivo:
            if espera is None or not espera.outra_vez(espera.relogio() - inicio):
                rodada.sem_vez = motivo
                break
            log.info("sem a vez; tentando de novo: %s", motivo)
    return rodada
