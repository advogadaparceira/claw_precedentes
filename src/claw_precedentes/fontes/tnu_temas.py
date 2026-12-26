"""Fonte: temas representativos da TNU pela coleção oficial do CJF (páginas de 40).

Página nova do CJF (WordPress), lida desde 2026-12-26 (brief 042). Cada tema é um
``article.tema-card`` com:

- ``tema-card__numero`` ("Tema 1"), ``tema-card__situacao`` ("Situação: Julgado") e
  ``tema-card__ramo`` ("Ramo do direito: ...");
- blocos com ``tema-card__rotulo`` e ``tema-card__texto``: "Questão submetida a julgamento",
  "Tese firmada" e, às vezes, "Entendimento anterior" e "Repetitivo STJ/ Repercussão geral";
- ``dl.tema-card__dados`` com os dados do processo (``dt`` e ``dd``), uma lista por processo.

Texto (``html_v1`` + pontas): a tese firmada (``TESE``); sem tese, a questão submetida
(``QUESTAO``). O resto vai para ``campos_fonte_json``. A página diz quantos temas existem
("402 temas encontrados"): a paginação usa o maior tamanho que ela oferece (40) e a coleta para
sem gravar se o total lido for outro.

A página nova juntou parágrafos que a antiga separava. Texto que só difere do guardado em espaços
e quebras de linha não vira versão nova: fica o guardado, que tem os parágrafos.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "TNU"
ESPECIE = "TEMA_REPETITIVO"
MODULO = "coleta"
FONTE_ID = "tnu-temas"
URL_COLECAO = (
    "https://www.cjf.jus.br/cjf/corregedoria-da-justica-federal/"
    "turma-nacional-de-uniformizacao/temas-representativos"
)
TAMANHO_PAGINA = 40
MAX_PAGINAS = 100
METODO_TEXTO = f"{METODO_HTML}+pontas"
CORTE_PONTAS = "espaço, espaço inseparável (U+00A0), tabulação, CR e LF no começo e no fim"
NOME_LISTA = "coleção de temas representativos da TNU"
DESCRICAO = "TNU — temas representativos pela coleção oficial do CJF"
ROTULO_QUESTAO = "Questão submetida a julgamento"
ROTULO_TESE = "Tese firmada"
SEM_TESE = "Ainda não há tese firmada."
"""Aviso que a página põe no lugar da tese; não é tese."""


class FonteInvalida(RuntimeError):
    """A página não tem a estrutura esperada; a coleta para sem adivinhar."""


@dataclass(frozen=True)
class Tema:
    """Tema lido de um cartão da coleção."""

    numero: int
    situacao: str
    ramo: str
    rotulados: dict[str, str]
    processos: tuple[dict[str, str], ...] = field(default=())

    @property
    def tese(self) -> str:
        """Tese firmada, vazia quando a página só avisa que ainda não há."""
        tese = self.rotulados.get(ROTULO_TESE, "")
        return "" if tese == SEM_TESE else tese

    @property
    def tipo_texto(self) -> str:
        """``TESE`` quando há tese firmada; senão ``QUESTAO``."""
        return "TESE" if self.tese else "QUESTAO"

    @property
    def texto(self) -> str:
        """Tese firmada ou, sem ela, a questão submetida."""
        return self.tese or self.rotulados.get(ROTULO_QUESTAO, "")


@dataclass
class _Captura:
    nome: str
    tag: str
    inicio: int
    profundidade: int = 1


class _Cartoes(HTMLParser):
    """Cartões ``tema-card``, em pares (parte, HTML interno), e o total declarado."""

    _PARTES = ("numero", "situacao", "ramo", "rotulo", "texto")

    def __init__(self, fonte: str) -> None:
        super().__init__(convert_charrefs=True)
        self._fonte = fonte
        self._inicios = [0]
        for i, c in enumerate(fonte):
            if c == "\n":
                self._inicios.append(i + 1)
        self.cartoes: list[list[tuple[str, str]]] = []
        self.total: str | None = None
        self._no_cartao = False
        self._captura: _Captura | None = None

    def _pos(self) -> int:
        linha, coluna = self.getpos()
        return self._inicios[linha - 1] + coluna

    def _parte(self, tag: str, classes: list[str]) -> str | None:
        if not self._no_cartao:
            return "total" if "tema-resultado__total" in classes else None
        if tag in ("dl", "dt", "dd"):
            return tag
        return next((n for n in self._PARTES if f"tema-card__{n}" in classes), None)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._captura is not None:
            self._captura.profundidade += tag == self._captura.tag
            return
        classes = (dict(attrs).get("class") or "").split()
        if tag == "article" and "tema-card" in classes:
            self._no_cartao = True
            self.cartoes.append([])
            return
        parte = self._parte(tag, classes)
        if parte == "dl":
            self.cartoes[-1].append(("dl", ""))
        elif parte is not None:
            inicio = self._pos() + len(self.get_starttag_text() or "")
            self._captura = _Captura(parte, tag, inicio)

    def handle_endtag(self, tag: str) -> None:
        captura = self._captura
        if captura is None:
            if tag == "article":
                self._no_cartao = False
            return
        captura.profundidade -= tag == captura.tag
        if captura.profundidade:
            return
        html = self._fonte[captura.inicio : self._pos()]
        self._captura = None
        if captura.nome == "total":
            self.total = html
        else:
            self.cartoes[-1].append((captura.nome, html))


def _texto(fragmento: str) -> str:
    return aparar_pontas(texto_html_v1(fragmento))


def _sem_rotulo(texto: str, rotulo: str) -> str:
    """Valor depois do rótulo que a página só mostra a leitores de tela ("Situação: ")."""
    if not texto.startswith(rotulo):
        raise ValueError(f"campo sem o rótulo {rotulo!r}: {texto!r}")
    return aparar_pontas(texto.removeprefix(rotulo))


def _tema(partes: list[tuple[str, str]]) -> Tema:
    unicos: dict[str, str] = {}
    rotulados: dict[str, str] = {}
    processos: list[dict[str, str]] = []
    rotulo: str | None = None
    for nome, html in partes:
        valor = _texto(html)
        if nome in ("numero", "situacao", "ramo"):
            if nome in unicos:
                raise ValueError(f"{nome} repetido no cartão")
            unicos[nome] = valor
        elif nome == "dl":
            processos.append({})
        elif nome in ("rotulo", "dt"):
            if rotulo is not None:
                raise ValueError(f"rótulo sem valor: {rotulo!r}")
            rotulo = valor
        else:
            destino = rotulados if nome == "texto" else processos[-1] if processos else None
            if rotulo is None or destino is None:
                raise ValueError(f"valor sem rótulo: {valor[:80]!r}")
            if rotulo in destino:
                raise ValueError(f"rótulo repetido: {rotulo!r}")
            destino[rotulo] = valor
            rotulo = None
    if rotulo is not None:
        raise ValueError(f"rótulo sem valor: {rotulo!r}")
    numero = re.fullmatch(r"Tema\s+(\d+)", unicos.get("numero", ""))
    if numero is None:
        raise ValueError(f"número de tema fora do padrão: {unicos.get('numero')!r}")
    if ROTULO_QUESTAO not in rotulados:
        raise ValueError("tema sem 'Questão submetida a julgamento'")
    return Tema(
        int(numero.group(1)),
        _sem_rotulo(unicos.get("situacao", ""), "Situação:"),
        _sem_rotulo(unicos["ramo"], "Ramo do direito:") if "ramo" in unicos else "",
        rotulados,
        tuple(processos),
    )


@dataclass(frozen=True)
class LeituraPagina:
    """Temas lidos, cartões rejeitados (posição, motivo, conteúdo) e o total declarado."""

    temas: list[Tema]
    rejeitadas: list[tuple[int, str, str]]
    cartoes: int
    total: int


def ler_pagina(html: str) -> LeituraPagina:
    """Lê os cartões de tema de uma página da coleção; sem o total declarado, ``FonteInvalida``."""
    leitor = _Cartoes(html)
    leitor.feed(html)
    leitor.close()
    declarado = re.match(r"([\d.]+)\s+temas? encontrados?", _texto(leitor.total or ""))
    if declarado is None:
        raise FonteInvalida("coleção sem o total de temas encontrados")
    temas: list[Tema] = []
    rejeitadas: list[tuple[int, str, str]] = []
    for posicao, partes in enumerate(leitor.cartoes, start=1):
        try:
            temas.append(_tema(partes))
        except ValueError as erro:
            conteudo = "\n".join(_texto(html_parte) for _, html_parte in partes)
            rejeitadas.append((posicao, str(erro), conteudo))
    total = int(declarado.group(1).replace(".", ""))
    return LeituraPagina(temas, rejeitadas, len(leitor.cartoes), total)


def url_da_pagina(pagina: int) -> str:
    """Endereço de uma página da coleção (a primeira é 1), com ``TAMANHO_PAGINA`` temas."""
    return f"{URL_COLECAO}?pag={pagina}&order=asc&per_page={TAMANHO_PAGINA}"


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"colecao": URL_COLECAO, "pagina": url_da_pagina(1)})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.tnu_temas",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
            "HTML",
            enderecos,
            json.dumps({"robots_txt": True, "intervalo": "maior entre config e Crawl-Delay"}),
        ),
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


def _impressao(*partes: str) -> str:
    return "sha256:" + hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


def _campos(tema: Tema, url: str) -> dict[str, Any]:
    return {
        "situacao_tema": tema.situacao,
        "ramo_do_direito": tema.ramo,
        "rotulados": {r: v for r, v in tema.rotulados.items()},
        "processos": list(tema.processos),
        "url_pagina": url,
        "metodo_texto": METODO_TEXTO,
        "corte_pontas": CORTE_PONTAS,
    }


def _sem_espacos(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


def _so_mudou_o_espaco(
    conexao: sqlite3.Connection, pasta_dados: Path, external_id: str, texto: str
) -> str | None:
    """Texto já guardado, se o novo só difere dele em espaços e quebras de linha."""
    linha = conexao.execute(
        "SELECT caminho_txt FROM versao_enunciado WHERE external_id = ? ORDER BY id DESC LIMIT 1",
        (external_id,),
    ).fetchone()
    if linha is None:
        return None
    guardado = (pasta_dados / str(linha[0])).read_bytes().decode("utf-8")
    iguais = guardado != texto and _sem_espacos(guardado) == _sem_espacos(texto)
    return guardado if iguais else None


def _paginas(
    cliente: ClienteHttp,
) -> list[tuple[str, httpx.Response, LeituraPagina]]:
    """Todas as páginas; ``FonteInvalida`` se o total lido não for o que a coleção declara."""
    paginas: list[tuple[str, httpx.Response, LeituraPagina]] = []
    lidos = 0
    for indice in range(1, MAX_PAGINAS + 1):
        url = url_da_pagina(indice)
        resposta = _obter(cliente, url)
        leitura = ler_pagina(resposta.text)
        paginas.append((url, resposta, leitura))
        lidos += leitura.cartoes
        if leitura.cartoes < TAMANHO_PAGINA or lidos >= leitura.total:
            if lidos != leitura.total or not lidos:
                raise FonteInvalida(f"a coleção declara {leitura.total} temas e mostrou {lidos}")
            return paginas
    raise FonteInvalida(f"mais de {MAX_PAGINAS} páginas de {TAMANHO_PAGINA} temas")


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, hoje: date | None = None
) -> dict[str, Any]:
    """Coleta todos os temas da coleção, página a página."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    tipos: Counter[str] = Counter()
    vistos: dict[int, Tema] = {}
    try:
        paginas = _paginas(cliente)
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {
                f"rotulo:{r}"
                for _, _, leitura in paginas
                for t in leitura.temas
                for r in t.rotulados
            },
            sum(leitura.cartoes for _, _, leitura in paginas),
        )
        for indice_pagina, (url, resposta, leitura) in enumerate(paginas):
            captura = guardar(conexao, pasta_dados, FONTE_ID, url, resposta, exec_id)
            conexao.commit()
            for posicao, motivo, conteudo in leitura.rejeitadas:
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": motivo, "conteudo": conteudo, "url": url},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=indice_pagina * TAMANHO_PAGINA + posicao,
                    impressao_item=_impressao(conteudo),
                    captura_id=captura.id,
                ):
                    contagens["eventos_erro_novos"] += 1
            for tema in leitura.temas:
                contagens["temas_lidos"] += 1
                if tema.numero in vistos:
                    if vistos[tema.numero] == tema:
                        contagens["repetidos_identicos"] += 1
                        continue
                    contagens["itens_com_erro"] += 1
                    if registro.registrar_rejeicao(
                        conexao,
                        "DUPLICIDADE",
                        {"motivo": f"tema repetido com conteúdo diferente: {tema.numero}"},
                        exec_id,
                        fonte_id=FONTE_ID,
                        posicao=tema.numero,
                        impressao_item=_impressao(tema.texto, tema.situacao),
                        captura_id=captura.id,
                    ):
                        contagens["eventos_erro_novos"] += 1
                    continue
                vistos[tema.numero] = tema
                situacoes[tema.situacao] += 1
                tipos[tema.tipo_texto] += 1
                external_id = formar(TRIBUNAL, ESPECIE, str(tema.numero))
                enunciado = registro.Enunciado(
                    external_id, TRIBUNAL, ESPECIE, None, str(tema.numero), FONTE_ID
                )
                if tema.texto:
                    guardado = _so_mudou_o_espaco(conexao, pasta_dados, external_id, tema.texto)
                    contagens["diferencas_so_de_espacos"] += guardado is not None
                    resultado = registro.registrar_versao(
                        conexao,
                        pasta_dados,
                        enunciado,
                        guardado or tema.texto,
                        tema.tipo_texto,
                        _campos(tema, url),
                        captura.id,
                        exec_id,
                        situacao=tema.situacao,
                    )
                else:
                    contagens["sem_texto"] += 1
                    resultado = registro.registrar_sem_texto(
                        conexao, enunciado, captura.id, exec_id, situacao=tema.situacao
                    )
                contagens["enunciados_novos"] += int(resultado.novo_enunciado)
                contagens["versoes_novas"] += int(resultado.nova_versao)
                contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
        saltos = registro.registrar_saltos(
            conexao,
            TRIBUNAL,
            ESPECIE,
            set(vistos),
            f"não aparece na {NOME_LISTA}",
            (hoje or date.today()).isoformat(),
            f"fontes.{FONTE_ID}",
        )
        contagens["saltos_novos"] = len(saltos)
        contagens["paginas"] = len(paginas)
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, dict(contagens))
    return {
        "execucao_id": exec_id,
        "url": URL_COLECAO,
        "maior_numero": max(vistos) if vistos else None,
        "contagens": dict(contagens),
        "situacao": dict(situacoes),
        "tipos_texto": dict(tipos),
        "saltos_novos": saltos,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê só a primeira página e mostra estrutura e três temas, sem gravar no banco."""
    leitura = ler_pagina(_obter(cliente, url_da_pagina(1)).text)
    return {
        "url": url_da_pagina(1),
        "total_declarado": leitura.total,
        "cartoes": leitura.cartoes,
        "temas": len(leitura.temas),
        "rejeitadas": [(p, m) for p, m, _ in leitura.rejeitadas],
        "situacoes": dict(Counter(t.situacao for t in leitura.temas)),
        "exemplos": [
            {
                "numero": t.numero,
                "situacao": t.situacao,
                "tipo_texto": t.tipo_texto,
                "texto": t.texto,
                "rotulos": list(t.rotulados),
            }
            for t in leitura.temas[:3]
        ],
    }
