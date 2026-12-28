"""A rodada de verificação: listas, páginas, IA, comparação e registro (briefs 046 e 047).

Os boletins de tribunais conferem o acervo inteiro, sem IA. As notícias só procuram a tese de
tema que o tribunal já julgou e que está sem ela. Primeiro busca as páginas, sem o modelo na
memória; depois pede a vez e lê uma a uma. A página não é guardada: fica o evento, com título,
veículo, data, endereço, hora da leitura, impressão digital, campos lidos e a tese citada. O que
já foi conferido só volta a ser gravado se o resultado mudar.
"""

from __future__ import annotations

import html
import json
import logging
import re
import sqlite3
import time
from collections import Counter
from collections.abc import Callable, Collection, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from claw_precedentes import registro
from claw_precedentes.banco.conexao import agora_utc
from claw_precedentes.classificacao import VezAberta
from claw_precedentes.coleta.http import (
    TETO_POR_RODADA,
    AcessoProibido,
    ClienteHttp,
    FalhaDeAcesso,
    Rodada,
    TetoDeAcessos,
)
from claw_precedentes.comum.llm.provedor import ProvedorLLM
from claw_precedentes.config import Config
from claw_precedentes.extracao_pdf import textos_das_paginas
from claw_precedentes.ia.porteiro_cliente import SemVez
from claw_precedentes.verificacao import (
    MODULO,
    analise,
    busca,
    comparacao,
    documento,
    duas_fontes,
    paginas,
    suspeitas,
)
from claw_precedentes.verificacao.comparacao import CONFIRMA, DIVERGE, LACUNA, NAO_SERVE, Resultado
from claw_precedentes.verificacao.extracao import (
    PROMPT_VERSAO,
    Lido,
    RespostaInvalida,
    extrair,
    processos,
)

log = logging.getLogger(__name__)

TETO_POR_SITE = 40
MINUTOS_DE_IA = 30.0
LISTAS_DO_CONJUR = 3
BOLETINS_POR_RODADA = 2
MAX_DOCUMENTOS = 2
PARA_A_PROXIMA = "PARA A PRÓXIMA"
"""Documento que o teto de acessos não deixou abrir: a página volta à fila na outra rodada."""
_SEM_RELEITURA = frozenset({"portal.stf.jus.br", "pangeabnp.pdpj.jus.br", "pangea.trt4.jus.br"})
"""Endereços que não se releem: o do STF responde 403, e os dois Pangea são consultas por
formulário, e não página oficial."""


TESE_LOCALIZADA = "tese localizada em notícia"
OFICIAL_CONFIRMA = "o texto guardado é o da página oficial"
DATAS_TAMBEM = OFICIAL_CONFIRMA + ", e as datas também"
PERTO_DO_TEXTO = 3000


@dataclass
class Opcoes:
    """Limites e alvos de uma rodada; ``alvos`` vazio é o acervo inteiro."""

    alvos: frozenset[str] = frozenset()
    listas_do_conjur: int = LISTAS_DO_CONJUR
    boletins: int = BOLETINS_POR_RODADA
    minutos_de_ia: float = MINUTOS_DE_IA
    teto_por_site: int = TETO_POR_SITE
    com_boletins: bool = True
    com_noticias: bool = True


@dataclass
class Resumo:
    """O que a rodada fez, para o diário e o relatório."""

    resultados: Counter[str] = field(default_factory=Counter)
    contagens: Counter[str] = field(default_factory=Counter)
    sites_pulados: dict[str, str] = field(default_factory=dict)
    sem_vez: str | None = None
    teses: duas_fontes.Resumo = field(default_factory=duas_fontes.Resumo)

    def dados(self) -> dict[str, Any]:
        """Tudo em um dicionário só."""
        return {
            **dict(self.contagens),
            "resultados": dict(self.resultados),
            "sites_pulados": self.sites_pulados,
            "teses_por_duas_fontes": self.teses.gravadas,
            "teses_nao_gravadas": self.teses.recusadas,
            **({"sem_a_vez": self.sem_vez} if self.sem_vez else {}),
        }


def rodada_de_acesso(teto: int = TETO_POR_SITE) -> Rodada:
    """Tetos desta rodada: ``teto`` para cada site de verificação."""
    dominios = [str(f["dominio"]) for f in paginas.fontes().values()]
    return Rodada({**TETO_POR_RODADA, **dict.fromkeys(dominios, teto)})


def cliente_sem_guardar(config: Config) -> ClienteHttp:
    """Cliente comum, e não o das coletas: página de notícia não é guardada nem quando falha."""
    return ClienteHttp(config)


def conferencias(conexao: sqlite3.Connection) -> dict[tuple[str, str], dict[str, Any]]:
    """Última conferência de cada (endereço, precedente citado)."""
    ultimas: dict[tuple[str, str], dict[str, Any]] = {}
    for ext, texto in conexao.execute(
        "SELECT external_id, dados_json FROM evento WHERE tipo_evento IN ('LIGACAO', 'DIVERGENCIA')"
        " AND json_extract(dados_json, '$.modulo') = ? ORDER BY id",
        (MODULO,),
    ):
        dados = json.loads(texto)
        ultimas[(dados["url"], _citado(dados["campos"]))] = {**dados, "external_id": ext}
    return ultimas


def _citado(campos: dict[str, Any]) -> str:
    return "|".join(str(campos.get(c) or "") for c in ("tribunal", "tipo", "numero", "processo"))


def _adiado(documentos: list[dict[str, str]] | None) -> bool:
    return any(d["veredito"] == PARA_A_PROXIMA for d in documentos or [])


def _gravar(
    conexao: sqlite3.Connection,
    exec_id: str,
    fonte_id: str,
    base: dict[str, Any],
    lido: Lido | None,
    resultado: Resultado,
    extras: dict[str, Any] | None = None,
) -> None:
    registro.gravar_evento(
        conexao,
        "DIVERGENCIA" if resultado.tipo == DIVERGE else "LIGACAO",
        {
            **base,
            "modulo": MODULO,
            "resultado": resultado.tipo,
            "motivo": "; ".join(resultado.motivos),
            "campos": lido.campos() if lido else {},
            **(extras or {}),
        },
        exec_id,
        external_id=resultado.external_id,
        fonte_id=fonte_id,
    )


def texto_oficial(resposta: httpx.Response) -> str:
    """Texto de uma página oficial relida, só para procurar nele o texto guardado."""
    if resposta.content[:4] == b"%PDF":
        return "\n".join(textos_das_paginas(resposta.content, permitir_vazias=True))
    if "html" in resposta.headers.get("content-type", "") or resposta.text.lstrip()[:1] == "<":
        return html.unescape(re.sub(r"<[^>]+>", " ", resposta.text))
    return resposta.text.removeprefix("\ufeff").replace('""', '"')


def conferir_no_oficial(oficial: str, banco: comparacao.NoBanco) -> str:
    """Procura na página oficial, sem espaços, o texto guardado e, perto dele, as suas datas."""
    texto = _sem_espacos(banco.texto)
    onde = oficial.find(texto)
    if onde < 0:
        return "o texto guardado não foi encontrado na página oficial"
    perto = oficial[max(0, onde - PERTO_DO_TEXTO) : onde + len(texto) + PERTO_DO_TEXTO]
    for iso in banco.datas.values():
        ano, mes, dia = iso.split("-")
        if iso not in perto and f"{dia}/{mes}/{ano}" not in perto:
            return OFICIAL_CONFIRMA
    return DATAS_TAMBEM if banco.datas else OFICIAL_CONFIRMA


def _sem_espacos(texto: str) -> str:
    return re.sub(r"\s+", "", texto)


class Verificador:
    """Uma rodada: junta o banco, os sites e a IA."""

    def __init__(
        self,
        conexao: sqlite3.Connection,
        pasta: Path,
        cliente: ClienteHttp,
        exec_id: str,
        opcoes: Opcoes,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self.conexao, self.pasta, self.cliente = conexao, pasta, cliente
        self.exec_id, self.opcoes, self.relogio = exec_id, opcoes, relogio
        self.resumo = Resumo()
        self.vistas = conferencias(conexao)
        self._oficiais: dict[str, str] = {}
        self._procurados: frozenset[str] = frozenset()
        self._gasto = 0.0

    def escolher(self) -> list[paginas.Item]:
        """Boletins mais novos e, para cada tema julgado sem tese, as notícias que o citam."""
        itens: list[paginas.Item] = []
        boletins: list[paginas.Item] = []
        alvos = [
            s
            for s in (
                suspeitas.julgados_sem_tese(self.conexao, self.pasta)
                if self.opcoes.com_noticias
                else ()
            )
            if not self.opcoes.alvos or s.external_id in self.opcoes.alvos
        ]
        self._procurados = frozenset(s.external_id for s in alvos)
        self.resumo.contagens["julgados_sem_tese"] = len(alvos)
        for fonte_id, fonte in paginas.fontes().items():
            if not (self.opcoes.com_boletins if fonte.get("oficial") else alvos):
                continue
            try:
                lista = paginas.ler_lista(self.cliente, fonte_id, self.opcoes.listas_do_conjur)
            except (AcessoProibido, FalhaDeAcesso) as erro:
                self._pular(fonte_id, erro)
                continue
            if fonte.get("oficial"):
                boletins += lista[: self.opcoes.boletins]
            else:
                itens += lista
        escolhidas: dict[str, paginas.Item] = {i.url: i for i in boletins}
        pesos = busca.pesos(itens)
        for suspeita in alvos:
            for item in busca.candidatas(suspeita, itens, pesos):
                escolhidas.setdefault(item.url, item)
        return self._novas(escolhidas.values())

    def _novas(self, itens: Collection[paginas.Item]) -> list[paginas.Item]:
        """Fora as já lidas com a mesma data na lista."""
        adiadas = {url for (url, _), d in self.vistas.items() if _adiado(d.get("documentos"))}
        datas = {
            url: d.get("data_na_lista") for (url, _), d in self.vistas.items() if url not in adiadas
        }
        return [i for i in itens if i.url not in datas or datas[i.url] != i.data]

    def _pular(self, fonte_id: str, erro: Exception) -> None:
        motivo = f"{type(erro).__name__}: {erro}"
        self.resumo.sites_pulados.setdefault(fonte_id, motivo)
        log.warning("%s: %s", fonte_id, motivo)

    def buscar(self, itens: Sequence[paginas.Item]) -> list[tuple[paginas.Item, paginas.Pagina]]:
        """Abre as páginas de notícia; os boletins são conferidos já aqui, sem IA."""
        lidas = []
        for item in itens:
            if item.fonte_id in self.resumo.sites_pulados:
                self.resumo.contagens["paginas_para_a_proxima"] += 1
                continue
            try:
                resposta = self.cliente.obter(item.url)
                if resposta.status_code in (401, 403, 429):
                    raise AcessoProibido(f"{item.url} (HTTP {resposta.status_code})")
            except (AcessoProibido, FalhaDeAcesso) as erro:
                self._pular(item.fonte_id, erro)
                self.resumo.contagens["paginas_para_a_proxima"] += 1
                continue
            if resposta.status_code >= 400:
                self.resumo.contagens["paginas_com_erro"] += 1
                continue
            self.resumo.contagens["paginas_abertas"] += 1
            if paginas.fontes()[item.fonte_id].get("oficial"):
                self._boletim(item, resposta.content)
            else:
                lidas.append((item, paginas.ler_noticia(resposta.text, item, str(resposta.url))))
        return lidas

    def _boletim(self, item: paginas.Item, conteudo: bytes) -> None:
        try:
            temas = paginas.leitor_de(paginas.fontes()[item.fonte_id])(conteudo)
        except Exception as erro:  # o pypdf levanta tipos variados para arquivo cortado
            log.warning("%s: boletim que não abre: %r", item.url, erro)
            self.resumo.contagens["paginas_com_erro"] += 1
            return
        veiculo = paginas.fontes()[item.fonte_id]["veiculo"]
        for tema in temas:
            lido = Lido(
                tema.tribunal,
                tema.tipo,
                tema.numero,
                tema.processo,
                julgado=(comparacao.estagio(tema.situacao) or 0) in (2, 3, 4),
                tese=tema.tese,
                situacao=tema.situacao,
                data_situacao=tema.data,
            )
            pagina = paginas.Pagina(
                item.fonte_id, veiculo, item.url, item.titulo, item.data, tema.texto
            )
            extras = {} if tema.legivel or not tema.tese else {"letras_trocadas_no_pdf": True}
            self._conferir(item, pagina, lido, extras)
        if not temas:
            pagina = paginas.Pagina(item.fonte_id, veiculo, item.url, item.titulo, item.data, "")
            motivo = ("boletim sem tema legível",)
            self._anotar(item, pagina, None, Resultado(NAO_SERVE, motivo), {})
        self.conexao.commit()

    def ler_com_ia(
        self,
        provedor: ProvedorLLM,
        lidas: list[tuple[paginas.Item, paginas.Pagina]],
        pedir_vez: Callable[[], AbstractContextManager[VezAberta]],
    ) -> None:
        """Lê as páginas; as que não couberem no tempo ficam para a próxima."""
        fila = [partial(self._noticia, provedor, *par) for par in lidas]
        self.resumo.contagens["paginas_para_a_proxima"] += self._com_a_vez(fila, pedir_vez)

    def _com_a_vez(
        self,
        tarefas: Sequence[Callable[[], None]],
        pedir_vez: Callable[[], AbstractContextManager[VezAberta]],
    ) -> int:
        """Faz com a vez na mão, devolvendo-a a quem espera, até o teto; diz quantos sobraram."""
        fila, teto = list(tarefas), self.opcoes.minutos_de_ia * 60
        while fila and self._gasto < teto and not self.resumo.sem_vez:
            try:
                with pedir_vez() as vez:
                    while fila and self._gasto < teto:
                        inicio = self.relogio()
                        fila.pop(0)()
                        self._gasto += self.relogio() - inicio
                        if vez.deve_devolver():
                            break
            except SemVez as motivo:
                self.resumo.sem_vez = str(motivo)
        return len(fila)

    def analisar_acervo(
        self,
        provedor: ProvedorLLM,
        pedir_vez: Callable[[], AbstractContextManager[VezAberta]],
    ) -> None:
        """No tempo que sobrou, três perguntas à IA sobre cada texto ainda não analisado."""

        def um(tribunal: str, banco: comparacao.NoBanco) -> None:
            lida = analise.analisar(self.conexao, provedor, tribunal, banco, self.exec_id)
            self.resumo.contagens["textos_analisados"] += 1
            self.resumo.contagens["textos_com_aviso"] += bool(lida and lida.avisos)

        if self.resumo.sem_vez or self._gasto >= self.opcoes.minutos_de_ia * 60:
            return
        textos = analise.pendentes(self.conexao, self.pasta, provedor.identificador)
        fila = [partial(um, *par) for par in textos]
        self.resumo.contagens["textos_a_analisar"] = self._com_a_vez(fila, pedir_vez)

    def _noticia(self, provedor: ProvedorLLM, item: paginas.Item, pagina: paginas.Pagina) -> None:
        try:
            lidos = extrair(provedor, pagina)
        except (RespostaInvalida, RuntimeError) as erro:
            self.resumo.contagens["paginas_sem_leitura"] += 1
            motivo = (f"a IA não leu a página: {erro}",)
            self._anotar(item, pagina, None, Resultado(NAO_SERVE, motivo), {})
            self.conexao.commit()
            return
        extras = {"modelo": provedor.identificador, "prompt_versao": PROMPT_VERSAO}
        for lido in lidos:
            self._localizar(item, pagina, lido, extras)
        if not lidos:
            motivo = ("a página não tem precedente como assunto",)
            self._anotar(item, pagina, None, Resultado(NAO_SERVE, motivo), extras)
        self.conexao.commit()

    def _localizar(
        self, item: paginas.Item, pagina: paginas.Pagina, lido: Lido, extras: dict[str, Any]
    ) -> None:
        """A notícia só diz onde está a tese que falta; não confirma nem contradiz o banco."""
        banco = comparacao.procurar(self.conexao, self.pasta, lido)
        mais = dict(extras)
        if banco is None or banco.external_id not in self._procurados:
            resultado = Resultado(NAO_SERVE, ("não é tema julgado e sem tese no banco",))
        elif (motivo := _nao_identifica(lido, banco)) is not None:
            resultado = Resultado(NAO_SERVE, (motivo,), banco.external_id)
        elif not lido.tese:
            resultado = Resultado(NAO_SERVE, ("a página não transcreve a tese",), banco.external_id)
        else:
            resultado = Resultado(LACUNA, (TESE_LOCALIZADA,), banco.external_id)
            if not banco.processos:
                mais["processo_nao_conferido"] = True
            if not tese_inteira(lido.tese, pagina.texto):
                mais["tese_incompleta"] = True
            if examinados := self._documentos(pagina, lido, banco):
                mais["documentos"] = examinados
        self._anotar(item, pagina, lido, resultado, mais)

    def _conferir(
        self, item: paginas.Item, pagina: paginas.Pagina, lido: Lido, extras: dict[str, Any]
    ) -> None:
        banco = comparacao.procurar(self.conexao, self.pasta, lido)
        resultado = comparacao.comparar(lido, banco)
        mais = dict(extras)
        if resultado.tipo == LACUNA and banco is not None:
            examinados = self._documentos(pagina, lido, banco)
            if examinados:
                mais["documentos"] = examinados
        if resultado.tipo == DIVERGE and banco is not None:
            mais["releitura_oficial"] = self._reler_oficial(banco)
        self._anotar(item, pagina, lido, resultado, mais)

    def _anotar(
        self,
        item: paginas.Item,
        pagina: paginas.Pagina,
        lido: Lido | None,
        resultado: Resultado,
        extras: dict[str, Any],
    ) -> None:
        self.resumo.resultados[resultado.tipo] += 1
        base = {
            "titulo": pagina.titulo,
            "veiculo": pagina.veiculo,
            "data_da_pagina": pagina.data,
            "data_na_lista": item.data,
            "url": item.url,
            "lida_em": agora_utc(),
            "sha256_pagina": pagina.sha256,
        }
        antes = self.vistas.get((item.url, _citado(lido.campos() if lido else {})))
        if (
            antes is not None
            and antes["sha256_pagina"] == pagina.sha256
            and antes["resultado"] == resultado.tipo
            and antes["motivo"] == "; ".join(resultado.motivos)
            and _adiado(antes.get("documentos")) == _adiado(extras.get("documentos"))
        ):
            return
        _gravar(self.conexao, self.exec_id, item.fonte_id, base, lido, resultado, extras)
        self.resumo.contagens["conferencias_gravadas"] += 1

    def _documentos(
        self, pagina: paginas.Pagina, lido: Lido, banco: comparacao.NoBanco
    ) -> list[dict[str, str]]:
        """Examina os PDFs que a página aponta, até um servir."""
        examinados = []
        for url in documento.links_de_documento(pagina.links)[:MAX_DOCUMENTOS]:
            if (urlsplit(url).hostname or "") in _SEM_RELEITURA:
                continue
            try:
                resposta = self.cliente.obter(url)
                if resposta.status_code >= 400:
                    raise FalhaDeAcesso(f"HTTP {resposta.status_code}")
            except (AcessoProibido, FalhaDeAcesso) as erro:
                veredito = PARA_A_PROXIMA if isinstance(erro, TetoDeAcessos) else "SEM ACESSO"
                examinados.append({"url": url, "veredito": veredito, "motivo": str(erro)})
                continue
            origem = (pagina.veiculo, pagina.url)
            exame = documento.tratar(
                self.conexao, self.pasta, resposta, url, origem, lido, banco, self.exec_id
            )
            self.resumo.contagens[f"documentos {exame.veredito.lower()}"] += 1
            examinados.append({"url": url, "veredito": exame.veredito, "motivo": exame.motivo})
            if exame.veredito == documento.USAVEL:
                break
        return examinados

    def _reler_oficial(self, banco: comparacao.NoBanco) -> str:
        """Relê a página de onde veio o texto guardado; o banco nunca muda por isso."""
        linha = self.conexao.execute(
            "SELECT c.url, c.fonte_id FROM versao_enunciado v JOIN captura c ON c.id = v.captura_id"
            " WHERE v.id = ?",
            (banco.versao_id,),
        ).fetchone()
        if linha is None:
            return "não relida: sem página de origem"
        url = str(linha["url"])
        if (urlsplit(url).hostname or "") in _SEM_RELEITURA:
            return "não relida: endereço bloqueado ou fora do site do tribunal"
        if url not in self._oficiais:
            try:
                resposta = self.cliente.obter(url)
                if resposta.status_code >= 400:
                    raise FalhaDeAcesso(f"HTTP {resposta.status_code}")
            except (AcessoProibido, FalhaDeAcesso) as erro:
                # guarda a falha: a mesma lista serve a muitos temas e não se insiste nela
                self._oficiais[url] = f"não relida: {type(erro).__name__}"
            else:
                self._oficiais[url] = _sem_espacos(texto_oficial(resposta))
        if self._oficiais[url].startswith("não relida: "):
            return self._oficiais[url]
        return conferir_no_oficial(self._oficiais[url], banco)

    def recomparar(self) -> None:
        """Compara de novo, sem acesso, o que já foi lido com o banco de agora."""
        for (url, _), antes in list(self.vistas.items()):
            if not antes["campos"]:
                continue
            lido = Lido(**antes["campos"])
            banco = comparacao.procurar(self.conexao, self.pasta, lido)
            fonte = next(f for f in paginas.fontes().values() if f["veiculo"] == antes["veiculo"])
            if not fonte.get("oficial") and (banco is None or not banco.tem_tese):
                continue
            resultado = comparacao.comparar(lido, banco)
            if not fonte.get("oficial") and resultado.tipo == DIVERGE:
                motivos = ("o banco já tem a tese, com outro texto",)
                resultado = Resultado(NAO_SERVE, motivos, resultado.external_id)
            motivo = "; ".join(resultado.motivos)
            if (antes["resultado"], antes["motivo"]) == (resultado.tipo, motivo):
                continue
            fixos: tuple[str, ...] = (
                "titulo",
                "veiculo",
                "data_da_pagina",
                "data_na_lista",
                "url",
                "lida_em",
            )
            fixos += ("sha256_pagina", "modelo", "prompt_versao", "letras_trocadas_no_pdf")
            base = {c: antes[c] for c in fixos if c in antes}
            extras = {"recomparado_em": agora_utc(), "resultado_anterior": antes["resultado"]}
            _gravar(self.conexao, self.exec_id, fonte["fonte_id"], base, lido, resultado, extras)
            self.resumo.contagens["resultados_mudados"] += 1
            log.info("%s: %s → %s", url, antes["resultado"], resultado.tipo)
        self.conexao.commit()

    def gravar_teses(self) -> None:
        """Teses que duas fontes transcrevem igual; a conferência seguinte já as vê no banco."""
        if not self.opcoes.com_boletins:
            return
        self.resumo.teses = duas_fontes.gravar(
            self.conexao, self.pasta, conferencias(self.conexao), self.cliente.obter, self.exec_id
        )
        if self.resumo.teses.gravadas:
            self.vistas = conferencias(self.conexao)
            self.recomparar()


def _nao_identifica(lido: Lido, banco: comparacao.NoBanco) -> str | None:
    """A página precisa citar o processo do banco; o STJ não o informa, e passa com marca."""
    if banco.processos:
        if processos(lido.processo) & banco.processos:
            return None
        return "a página não cita o processo do banco"
    return None if lido.tribunal == "STJ" else "o banco não tem o processo para conferir"


def tese_inteira(tese: str, texto: str) -> bool:
    """O trecho citado começa e acaba onde a citação começa e acaba, sem corte marcado."""
    onde = texto.find(tese)
    if onde < 0 or re.search(r"\[?\(?(?:…|\.\.\.)\)?\]?", tese):
        return False
    antes, depois = texto[:onde].rstrip(" "), texto[onde + len(tese) :].lstrip(" .;")
    return (not antes or antes[-1] in "“\"‘':\n") and (not depois or depois[0] in "”\"’'\n")


def verificar(
    conexao: sqlite3.Connection,
    pasta: Path,
    cliente: ClienteHttp,
    provedor: ProvedorLLM | None,
    exec_id: str,
    pedir_vez: Callable[[], AbstractContextManager[VezAberta]],
    opcoes: Opcoes | None = None,
) -> Resumo:
    """Uma rodada inteira de verificação; sem ``provedor``, só o que não usa a IA."""
    opcoes = opcoes or Opcoes()
    cliente.rodada = rodada_de_acesso(opcoes.teto_por_site)
    verificador = Verificador(conexao, pasta, cliente, exec_id, opcoes)
    verificador.recomparar()
    escolhidas = verificador.escolher()
    lidas = verificador.buscar(escolhidas)
    if provedor is not None and lidas:
        verificador.ler_com_ia(provedor, lidas, pedir_vez)
    verificador.gravar_teses()
    if provedor is not None and analise.LIGADA and not opcoes.alvos:
        verificador.analisar_acervo(provedor, pedir_vez)
    verificador.resumo.contagens["acessos"] = sum(cliente.rodada.acessos.values())
    return verificador.resumo


def _so_a_pagina_difere(conferencia: dict[str, Any]) -> bool:
    """A página oficial, relida, mostra o que o banco guarda: vale ela, e não a outra página."""
    motivo, releitura = f"; {conferencia['motivo']}", conferencia.get("releitura_oficial")
    if "; situação" in motivo:
        return False
    if "; data de '" in motivo:
        return releitura == DATAS_TAMBEM
    return releitura in (OFICIAL_CONFIRMA, DATAS_TAMBEM)


def situacao_das_conferencias(conexao: sqlite3.Connection) -> dict[str, Any]:
    """Para o relatório de qualidade: totais e as que precisam de olho humano, com o endereço."""
    so_da_pagina = set()
    localizadas: dict[str, str] = {}
    por_tipo: dict[str, set[str]] = {CONFIRMA: set(), LACUNA: set(), DIVERGE: set()}
    links: dict[str, dict[str, str]] = {LACUNA: {}, DIVERGE: {}}
    lacunas_antes = set()
    for ultima in conferencias(conexao).values():
        ext, tipo = ultima["external_id"], ultima["resultado"]
        if ext is None or tipo not in por_tipo:
            continue
        if tipo == DIVERGE and _so_a_pagina_difere(ultima):
            so_da_pagina.add(ext)
            continue
        por_tipo[tipo].add(ext)
        if ultima.get("resultado_anterior") == LACUNA and tipo == CONFIRMA:
            lacunas_antes.add(ext)
        if tipo in links:
            links[tipo][ext] = ultima["url"]
        if tipo == LACUNA and ultima["campos"].get("tese"):
            localizadas[ext] = ultima["url"]
    abertas = por_tipo[LACUNA]
    avisos = analise.avisos_abertos(conexao)
    return {
        "confirmados": len(por_tipo[CONFIRMA] - abertas - por_tipo[DIVERGE]),
        "lacunas_fechadas": sorted(lacunas_antes - abertas),
        "lacunas_abertas": dict(sorted(links[LACUNA].items())),
        "teses_localizadas": dict(sorted(localizadas.items())),
        "teses_por_duas_fontes": duas_fontes.gravadas(conexao),
        "divergencias_so_da_pagina": sorted(so_da_pagina - set(links[DIVERGE])),
        "divergencias": dict(sorted(links[DIVERGE].items())),
        "avisos_da_ia": {
            ext: "; ".join(analise.PERGUNTAS[c] for c in avisos[ext]) for ext in sorted(avisos)
        },
    }
