"""Fonte: consulta pública do Pangea/BNP, do CNJ (``pangeabnp.pdpj.jus.br``), para o STF.

Autorizada pelo dono no brief 044: a mesma busca que a página usa (``POST /api/v1/precedentes``),
sem login, sessão nem token. Não é o Pangea do TRT4 (``pangea.py``) nem a API do BNP, que exige
credencial.

Só a repercussão geral (``RG``) passou na medição de 26/12/2026. Texto: ``tese`` (``TESE``) ou, sem
ela, ``questao`` (``QUESTAO``), só com corte de pontas. O serviço corta a tese em ``LIMITE_TEXTO``
caracteres, sem avisar: tese desse tamanho nunca é gravada.

Convivência com o site do STF, que sempre prevalece: enunciado que veio de fonte oficial não recebe
texto nem situação daqui, só o evento ``DIVERGENCIA``. Se a coleta oficial da mesma rodada deu
certo, faz um acesso só, para ver as datas de atualização; se falhou, lê tudo.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import aparar_pontas
from claw_precedentes.identificador import formar
from claw_precedentes.leitura import CAMPO_RG, repercussao_geral_negada
from claw_precedentes.vocabulario import converter_situacao, ler_json

log = logging.getLogger(__name__)

MODULO = "coleta"
FONTE_ID = "pangea-bnp-stf-rg"
TRIBUNAL = "STF"
ESPECIE = "TEMA_RG"
ORGAO_BNP, TIPO_BNP = "STF", "RG"
URL_SITIO = "https://pangeabnp.pdpj.jus.br/"
URL_PESQUISA = f"{URL_SITIO}api/v1/precedentes"
ORIGEM = "Pangea/BNP, do CNJ (pangeabnp.pdpj.jus.br)"
FONTES_OFICIAIS = ("stf-repercussao-geral", "stf-temas-sem-tese")
TAMANHO_PAGINA = 100
"""A maior página que a própria tela oferece."""
LIMITE_TEXTO = 4000
FOLGA_DO_LIMITE = 10
"""O corte pode cair num espaço, que some nas pontas."""
SEM_TEXTO = frozenset({"", "não informado"})
METODO_TEXTO = "json_campo+pontas (Pangea/BNP)"
VALIDADE_DA_OFICIAL = timedelta(hours=24)


class FonteInvalida(RuntimeError):
    """A resposta não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class Tema:
    """Tema da repercussão geral como o Pangea/BNP o mostra."""

    numero: int
    situacao: str
    questao: str
    tese: str
    cortada: bool
    atualizado_em: date
    bruto: dict[str, Any]

    @property
    def external_id(self) -> str:
        """Identificador do claw_precedentes."""
        return formar(TRIBUNAL, ESPECIE, str(self.numero))

    @property
    def campos(self) -> dict[str, Any]:
        """``campos_fonte``: o documento e a parte literal da situação que trata da RG."""
        return {
            "origem": ORIGEM,
            "documento_pangea": self.bruto,
            "campos": {CAMPO_RG: self.situacao.split(". Leading case:")[0]},
            "url_pagina": URL_SITIO,
            "metodo_texto": METODO_TEXTO,
            "tese_cortada_pela_fonte": self.cortada,
        }


def filtro(pagina: int, ordenacao: str = "Nume-Asc") -> dict[str, Any]:
    """Corpo da busca, igual ao da página, com os cancelados incluídos."""
    return {
        "filtro": {
            "buscaGeral": "",
            "todasPalavras": "",
            "quaisquerPalavras": "",
            "semPalavras": "",
            "trechoExato": "",
            "atualizacaoDesde": "",
            "atualizacaoAte": "",
            "cancelados": True,
            "ordenacao": ordenacao,
            "nr": "",
            "pagina": pagina,
            "tamanhoPagina": TAMANHO_PAGINA,
            "orgaos": [ORGAO_BNP],
            "tipos": [TIPO_BNP],
        }
    }


def _texto(valor: object) -> str:
    texto = aparar_pontas(str(valor or ""))
    return "" if texto in SEM_TEXTO else texto


def ler_tema(item: dict[str, Any]) -> Tema:
    """Um resultado da busca; levanta ``FonteInvalida`` se faltar o essencial."""
    if item.get("orgao") != ORGAO_BNP or item.get("tipo") != TIPO_BNP:
        raise FonteInvalida(f"resultado de outro órgão ou tipo: {item.get('id')!r}")
    numero, situacao = item.get("nr"), str(item.get("situacao") or "").strip()
    if not isinstance(numero, int) or numero < 1 or not situacao:
        raise FonteInvalida(f"resultado sem número ou situação: {item.get('id')!r}")
    try:
        atualizado = datetime.strptime(str(item.get("ultimaAtualizacao")), "%d/%m/%Y").date()
    except ValueError as erro:
        raise FonteInvalida(f"tema {numero}: data de atualização inválida: {erro}") from erro
    tese = _texto(item.get("tese"))
    return Tema(
        numero,
        situacao,
        _texto(item.get("questao")),
        tese,
        len(str(item.get("tese") or "")) >= LIMITE_TEXTO - FOLGA_DO_LIMITE,
        atualizado,
        {k: v for k, v in item.items() if k != "highlight"},
    )


def ler_pagina(conteudo: str) -> tuple[list[Tema], int]:
    """Temas de uma página da busca e o total declarado."""
    try:
        dados = json.loads(conteudo)
    except json.JSONDecodeError as erro:
        raise FonteInvalida(f"resposta não é JSON: {erro}") from erro
    if not isinstance(dados, dict) or not isinstance(dados.get("resultados"), list):
        raise FonteInvalida("resposta sem 'resultados'")
    if not isinstance(dados.get("total"), int):
        raise FonteInvalida("resposta sem 'total'")
    return [ler_tema(item) for item in dados["resultados"]], int(dados["total"])


def _pesquisar(cliente: ClienteHttp, corpo: dict[str, Any]) -> httpx.Response:
    resposta = cliente.postar_json(URL_PESQUISA, corpo)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{URL_PESQUISA}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"pesquisa": URL_PESQUISA, "pagina": URL_SITIO})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.pangea_bnp",
            FONTE_ID,
            TRIBUNAL,
            f"{ORIGEM} — temas de repercussão geral",
            "JSON",
            enderecos,
            json.dumps({"robots_txt": True, "sessao": False, "login": False}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def _impressao(*partes: str) -> str:
    return "sha256:" + hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


def _sem_espacos(texto: str) -> str:
    return re.sub(r"\s+", "", texto)


def oficiais_responderam(conexao: sqlite3.Connection, agora: datetime) -> bool:
    """As duas coletas do site do STF terminaram bem nas últimas 24 horas."""
    for fonte_id in FONTES_OFICIAIS:
        linha = conexao.execute(
            "SELECT fase, criado_em FROM execucao_evento WHERE fonte_id = ? AND modulo = ?"
            " ORDER BY id DESC LIMIT 1",
            (fonte_id, MODULO),
        ).fetchone()
        if linha is None or linha["fase"] != "CONCLUIDA":
            return False
        fim = datetime.fromisoformat(linha["criado_em"].replace("Z", "+00:00"))
        if agora - fim > VALIDADE_DA_OFICIAL:
            return False
    return True


@dataclass(frozen=True)
class _Oficial:
    """O que o banco guarda de um tema que veio do site do STF."""

    texto: str | None
    texto_tipo: str | None
    campos: dict[str, Any]
    situacao: str | None


def _da_fonte(conexao: sqlite3.Connection, fontes: Sequence[str]) -> set[str]:
    marcas = ", ".join("?" * len(fontes))
    return {
        str(ext)
        for (ext,) in conexao.execute(
            "SELECT DISTINCT external_id FROM evento WHERE tipo_evento IN"
            " ('COLETA', 'MUDANCA_SITUACAO', 'NOVA_VERSAO_TEXTO')"
            f" AND external_id IS NOT NULL AND fonte_id IN ({marcas})",
            tuple(fontes),
        )
    }


def _guardado(conexao: sqlite3.Connection, pasta: Path, external_id: str) -> _Oficial:
    versao = conexao.execute(
        "SELECT caminho_txt, texto_tipo, campos_fonte_json FROM versao_enunciado"
        " WHERE external_id = ? ORDER BY id DESC LIMIT 1",
        (external_id,),
    ).fetchone()
    evento = conexao.execute(
        "SELECT dados_json FROM evento WHERE external_id = ?"
        " AND tipo_evento IN ('COLETA', 'MUDANCA_SITUACAO') ORDER BY id DESC LIMIT 1",
        (external_id,),
    ).fetchone()
    dados = json.loads(evento[0]) if evento else {}
    situacao = dados.get("situacao", dados.get("situacao_nova"))
    if versao is None:
        return _Oficial(None, None, {}, situacao)
    texto = (pasta / str(versao["caminho_txt"])).read_bytes().decode("utf-8")
    campos = json.loads(versao["campos_fonte_json"] or "{}")
    return _Oficial(texto, versao["texto_tipo"], campos, situacao)


def _estado(situacao: str | None, campos: dict[str, Any]) -> str | None:
    """``negada`` ou a situação convertida; ``None`` quando não dá para comparar."""
    convertida = None if situacao is None else converter_situacao(TRIBUNAL, situacao)
    if convertida != "cancelado" and repercussao_geral_negada(ESPECIE, situacao, campos):
        return "negada"
    return convertida


def diferencas(tema: Tema, oficial: _Oficial) -> list[str]:
    """Motivos de ``DIVERGENCIA`` entre o tema e o que veio do site do STF.

    A questão do Pangea/BNP é o título da página do tema, e não a descrição que o banco guarda.
    Tese cortada pelo serviço é igual quando é o começo da oficial.
    """
    motivos: list[str] = []
    daqui, de_la = _estado(tema.situacao, tema.campos), _estado(oficial.situacao, oficial.campos)
    tese, texto = _sem_espacos(tema.tese), _sem_espacos(oficial.texto or "")
    if oficial.texto_tipo == "TESE":
        igual = texto.startswith(tese) if tema.cortada and tese else tese == texto
        if not igual:
            motivos.append("tese diferente da oficial")
    else:
        if tese and tese != texto and de_la != "cancelado":
            motivos.append("tese que a coleta oficial não tem")
        titulo = oficial.campos.get("titulo")
        if titulo and _sem_espacos(titulo) != _sem_espacos(tema.questao):
            motivos.append("questão diferente da oficial")
    if daqui is not None and de_la is not None and daqui != de_la:
        motivos.append("situação diferente da oficial")
    return motivos


def _divergencia(
    conexao: sqlite3.Connection,
    tema: Tema,
    oficial: _Oficial,
    motivos: list[str],
    captura_id: int,
    exec_id: str,
) -> bool:
    """Grava ``DIVERGENCIA`` uma vez por conteúdo; devolve se gravou."""
    chave = _impressao(tema.situacao, tema.questao, tema.tese, *motivos)
    ja = conexao.execute(
        "SELECT 1 FROM evento WHERE tipo_evento = 'DIVERGENCIA' AND external_id = ?"
        " AND fonte_id = ? AND json_extract(dados_json, '$.impressao') = ?",
        (tema.external_id, FONTE_ID, chave),
    ).fetchone()
    if ja is not None:
        return False
    registro.gravar_evento(
        conexao,
        "DIVERGENCIA",
        {
            "motivo": "; ".join(motivos),
            "impressao": chave,
            "situacao_oficial": oficial.situacao,
            "situacao_pangea_bnp": tema.situacao,
            "questao_pangea_bnp": tema.questao,
            "tese_pangea_bnp": tema.tese,
            "tese_cortada_pela_fonte": tema.cortada,
        },
        exec_id,
        external_id=tema.external_id,
        fonte_id=FONTE_ID,
        captura_id=captura_id,
    )
    return True


def _ler_tudo(
    conexao: sqlite3.Connection, pasta: Path, cliente: ClienteHttp, exec_id: str
) -> list[tuple[Tema, int]]:
    """Todos os temas, com a captura de cada um; confere o total declarado."""
    temas: dict[int, tuple[Tema, int]] = {}
    pagina, total = 1, None
    while True:
        resposta = _pesquisar(cliente, filtro(pagina))
        captura = guardar(conexao, pasta, FONTE_ID, URL_PESQUISA, resposta, exec_id)
        conexao.commit()
        lidos, declarado = ler_pagina(resposta.text)
        if total is not None and declarado != total:
            raise FonteInvalida(f"o total mudou durante a leitura: {total} → {declarado}")
        total = declarado
        for tema in lidos:
            if tema.numero in temas:
                raise FonteInvalida(f"tema repetido: {tema.numero}")
            temas[tema.numero] = (tema, captura.id)
        if not lidos or pagina * TAMANHO_PAGINA >= total:
            break
        pagina += 1
    if len(temas) != total:
        raise FonteInvalida(f"total declarado {total} ≠ {len(temas)} temas lidos")
    return list(temas.values())


def _situacoes_conhecidas() -> set[str]:
    return set(ler_json("conversao_situacao")["familias"][TRIBUNAL])


def _gravar_temas(
    conexao: sqlite3.Connection,
    pasta: Path,
    temas: list[tuple[Tema, int]],
    exec_id: str,
    contagens: Counter[str],
) -> dict[str, str]:
    """Grava os temas sem origem oficial e compara os demais; devolve os que divergem."""
    oficiais, conhecidas = _da_fonte(conexao, FONTES_OFICIAIS), _situacoes_conhecidas()
    daqui = _da_fonte(conexao, (FONTE_ID,))
    a_conferir: dict[str, str] = {}
    for tema, captura_id in temas:
        ext = tema.external_id
        contagens["teses_cortadas"] += int(tema.cortada)
        if ext in daqui:
            registro.anotar_presenca(exec_id, ext)
        if ext in oficiais:
            oficial = _guardado(conexao, pasta, ext)
            if motivos := diferencas(tema, oficial):
                a_conferir[ext] = "; ".join(motivos)
                gravou = _divergencia(conexao, tema, oficial, motivos, captura_id, exec_id)
                contagens["divergencias_novas"] += int(gravou)
            else:
                contagens["conferidos_iguais"] += 1
            continue
        if tema.situacao not in conhecidas and _estado(tema.situacao, {}) is None:
            contagens["situacoes_desconhecidas"] += 1
        enunciado = registro.Enunciado(ext, TRIBUNAL, ESPECIE, None, str(tema.numero), FONTE_ID)
        if tema.cortada:
            a_conferir[ext] = "tese cortada pelo Pangea/BNP; gravada só a questão"
        texto, tipo = (
            (tema.tese, "TESE") if tema.tese and not tema.cortada else (tema.questao, "QUESTAO")
        )
        if texto:
            resultado = registro.registrar_versao(
                conexao,
                pasta,
                enunciado,
                texto,
                tipo,
                tema.campos,
                captura_id,
                exec_id,
                situacao=tema.situacao,
            )
        else:
            contagens["sem_texto"] += 1
            resultado = registro.registrar_sem_texto(
                conexao, enunciado, captura_id, exec_id, situacao=tema.situacao
            )
        contagens["enunciados_novos"] += int(resultado.novo_enunciado)
        contagens["versoes_novas"] += int(resultado.nova_versao)
        contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
    return a_conferir


def _ver_datas(
    conexao: sqlite3.Connection, pasta: Path, cliente: ClienteHttp, exec_id: str
) -> tuple[list[Tema], int]:
    """Só a primeira página, do mais novo para o mais antigo: um acesso, nada gravado."""
    resposta = _pesquisar(cliente, filtro(1, "Crono-Desc"))
    guardar(conexao, pasta, FONTE_ID, URL_PESQUISA, resposta, exec_id)
    temas, total = ler_pagina(resposta.text)
    if not temas:
        raise FonteInvalida("busca sem nenhum tema")
    for ext in sorted(_da_fonte(conexao, (FONTE_ID,))):
        registro.anotar_presenca(exec_id, ext, visto=False)
    return temas, total


def coletar(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    cliente: ClienteHttp,
    agora: datetime | None = None,
) -> dict[str, Any]:
    """Lê todos os temas; se o site do STF respondeu na rodada, só confere as datas."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    extras: dict[str, Any] = {}
    try:
        if oficiais_responderam(conexao, agora or datetime.now(UTC)):
            temas, total = _ver_datas(conexao, pasta_dados, cliente, exec_id)
            extras["leitura"] = "datas"
        else:
            lidos = _ler_tudo(conexao, pasta_dados, cliente, exec_id)
            temas, total = [tema for tema, _ in lidos], len(lidos)
            registro.conferir_estrutura(
                conexao,
                FONTE_ID,
                exec_id,
                {f"campo:{campo}" for tema in temas for campo in tema.bruto},
                total,
                lidos[-1][1] if lidos else None,
            )
            extras["leitura"] = "completa"
            extras["a_conferir"] = _gravar_temas(conexao, pasta_dados, lidos, exec_id, contagens)
            contagens["temas_lidos"] = total
        contagens["total_no_pangea_bnp"] = total
        datas = [tema.atualizado_em for tema in temas]
        extras["atualizacao_mais_nova"] = max(datas).isoformat() if datas else None
        extras["temas_na_data_mais_nova"] = [
            tema.numero for tema in temas if tema.atualizado_em == max(datas)
        ][:TAMANHO_PAGINA]
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, {**contagens, **extras})
    return {
        "execucao_id": exec_id,
        "url": URL_PESQUISA,
        "maior_numero": max((tema.numero for tema in temas), default=None),
        "contagens": dict(contagens),
        **extras,
        "situacao": dict(Counter(tema.situacao for tema in temas)),
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê a primeira página e mostra o total e três temas, sem gravar no banco."""
    temas, total = ler_pagina(_pesquisar(cliente, filtro(1)).text)
    return {
        "url": URL_PESQUISA,
        "total": total,
        "situacoes": dict(Counter(tema.situacao for tema in temas)),
        "exemplos": [
            {"numero": t.numero, "situacao": t.situacao, "texto": (t.tese or t.questao)[:300]}
            for t in temas[:3]
        ],
    }
