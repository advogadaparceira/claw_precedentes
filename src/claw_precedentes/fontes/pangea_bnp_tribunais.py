"""Fonte: consulta pública do Pangea/BNP, do CNJ, para tribunais que o banco não tinha (045 e 047).

Mesma busca de ``pangea_bnp``: uma consulta por tribunal, com as espécies juntas e os cancelados.
Só entra a tese das espécies em que, nos tribunais que o banco já tem, 95% dos textos ou mais são
iguais aos oficiais na leitura. Medição de 26/12/2026: súmulas 100%, IAC 97,4%, IRDR 90%.
O IRDR entra só com número, situação e questão: a tese dele não vai para o banco em campo nenhum.

Texto: ``tese`` pela regra ``html_v1`` + pontas (o serviço põe ``<br>``). Texto com problema não é
gravado: o IAC entra só com a questão, a súmula entra sem texto, e os dois vão para ``a_conferir``.
A questão nunca entra por cima de uma tese, e enunciado que já tem texto de outra fonte não muda.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from functools import cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import AcessoProibido, ClienteHttp, FalhaDeAcesso, Rodada
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.fontes import pangea_bnp
from claw_precedentes.fontes.pangea_bnp import FonteInvalida
from claw_precedentes.identificador import formar
from claw_precedentes.leitura import motivo_sem_tese
from claw_precedentes.vocabulario import converter_situacao, familia_do_tribunal, ler_json

log = logging.getLogger(__name__)

MODULO = "coleta"
METODO_TEXTO = f"{METODO_HTML}+pontas (campo tese do Pangea/BNP)"
METODO_QUESTAO = f"{METODO_HTML}+pontas (campo questao do Pangea/BNP)"
TETO_DA_RODADA = 60
"""Acessos por rodada para todos estes tribunais, sem contar os do STF."""
ESPECIES = {"SUM": "SUMULA", "IAC": "IAC", "IRDR": "IRDR"}
FORA = ("highlight",)
FORA_DO_IRDR = ("highlight", "historico", "tese")
"""O realce da busca repete a tese; o histórico é a atualização interna do serviço."""
QUESTAO_A_CONFERIR = "a conferir com o tribunal"
TRIBUNAIS: dict[str, tuple[str, ...]] = {
    "TJGO": ("SUM", "IAC", "IRDR"),
    "TJPE": ("SUM", "IAC", "IRDR"),
    "TJMA": ("IAC", "IRDR"),
    "TJRN": ("IAC", "IRDR"),
    "TJSE": ("IAC", "IRDR"),
    "TJAP": ("IAC", "IRDR"),
    "TJSC": ("IAC", "IRDR"),
    "TJES": ("SUM", "IAC", "IRDR"),
    "TJPA": ("SUM", "IAC", "IRDR"),
    "TJCE": ("IAC", "IRDR"),
    "TJBA": ("IAC", "IRDR"),
    "TRF1": ("IAC", "IRDR"),
    "TRF2": ("IAC", "IRDR"),
    "TRF3": ("SUM", "IAC", "IRDR"),
    "TRT13": ("IAC", "IRDR"),
    "TRT22": ("IAC", "IRDR"),
    "TJMT": ("IRDR",),
    "TRT16": ("IRDR",),
    "STM": ("IRDR",),
}
"""Espécies de cada tribunal; o TJPB fica fora: o banco tem mais IRDR pela página dele."""

_ESTRAGADO = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ufffd¿]|Ã[\x80-\xbf]|â€")
_CORTADA = re.compile(
    r"\s(?:[aeo]s?|d[aeo]s?|n[ao]s?|em|que|com|para|por|ou|um|uma)\Z", re.IGNORECASE
)
"""Termina em artigo ou preposição: o serviço cortou o texto."""
_REGISTRO_DE_TESTE = re.compile(r"(?i)teste\b.{0,20}")


@dataclass(frozen=True)
class Precedente:
    """Resultado da busca já lido; ``problema`` diz por que o texto não pode ser usado."""

    external_id: str
    especie: str
    numero: int
    situacao: str
    texto: str
    questao: str
    problema: str | None
    atualizado_em: date
    bruto: dict[str, Any]

    @property
    def escolha(self) -> tuple[str, str]:
        """(texto, tipo) a gravar; texto vazio quando não há o que usar."""
        if self.texto and self.problema is None:
            return self.texto, "ENUNCIADO" if self.especie == "SUMULA" else "TESE"
        if self.especie == "IRDR":
            return ("" if self.problema else self.questao), "QUESTAO"
        questao = "" if _ESTRAGADO.search(self.questao) else self.questao
        return ("" if self.especie == "SUMULA" else questao), "QUESTAO"


@cache
def _comecos() -> tuple[tuple[str, str], ...]:
    return tuple((c["comeco"], c["motivo"]) for c in ler_json("textos_do_pangea_bnp")["comecos"])


def _texto(valor: object) -> str:
    texto = aparar_pontas(texto_html_v1(str(valor or "")))
    return "" if texto.casefold() in pangea_bnp.SEM_TEXTO else texto


def problema_do_texto(external_id: str, bruto: str, texto: str) -> str | None:
    """Por que o texto não serve como tese ou enunciado; ``None`` se serve ou está vazio."""
    if not texto:
        return None
    if len(bruto) >= pangea_bnp.LIMITE_TEXTO - pangea_bnp.FOLGA_DO_LIMITE:
        return "texto cortado pelo Pangea/BNP"
    if _ESTRAGADO.search(texto):
        return "caracteres estragados"
    normal = " ".join(texto.split()).casefold()
    for comeco, motivo in _comecos():
        if normal.startswith(comeco):
            return motivo
    return motivo_sem_tese(external_id, "TESE", None, texto)


def problema_da_questao(bruto: str, questao: str) -> str | None:
    """Por que a questão de um IRDR não serve; ``None`` se serve ou está vazia."""
    if _ESTRAGADO.search(questao):
        return "questão com caracteres estragados"
    limite = pangea_bnp.LIMITE_TEXTO - pangea_bnp.FOLGA_DO_LIMITE
    return "questão cortada" if len(bruto) >= limite or _CORTADA.search(questao) else None


def _na_leitura(texto: str) -> str:
    """Só letras e números, sem acento nem maiúscula."""
    simples = unicodedata.normalize("NFKD", texto).casefold()
    return "".join(c for c in simples if c.isalnum())


def ler_precedente(
    item: dict[str, Any], tribunal: str, orgao: str, tipos: tuple[str, ...]
) -> Precedente:
    """Um resultado da busca; levanta ``FonteInvalida`` se faltar o essencial."""
    if item.get("orgao") != orgao or item.get("tipo") not in tipos:
        raise FonteInvalida(f"resultado de outro órgão ou espécie: {item.get('id')!r}")
    numero, situacao = item.get("nr"), str(item.get("situacao") or "").strip()
    if not isinstance(numero, int) or numero < 1 or not situacao:
        raise FonteInvalida(f"resultado sem número ou situação: {item.get('id')!r}")
    try:
        atualizado = datetime.strptime(str(item.get("ultimaAtualizacao")), "%d/%m/%Y").date()
    except ValueError as erro:
        raise FonteInvalida(f"{item.get('id')}: data de atualização inválida: {erro}") from erro
    especie = ESPECIES[item["tipo"]]
    external_id = formar(tribunal, especie, str(numero))
    texto, questao = _texto(item.get("tese")), _texto(item.get("questao"))
    fora: tuple[str, ...] = FORA
    problema = problema_do_texto(external_id, str(item.get("tese") or ""), texto)
    if especie == "IRDR":
        texto, fora = "", FORA_DO_IRDR
        problema = problema_da_questao(str(item.get("questao") or ""), questao)
    return Precedente(
        external_id,
        especie,
        numero,
        situacao,
        texto,
        questao,
        problema,
        atualizado,
        {k: v for k, v in item.items() if k not in fora},
    )


def _usado(p: Precedente) -> str:
    return p.questao if p.especie == "IRDR" else p.texto


def marcar_repetidos(precedentes: list[Precedente]) -> list[Precedente]:
    """O mesmo texto (no IRDR, a questão) em números diferentes: nenhum dos dois é usado."""
    grupos: dict[tuple[str, str], list[int]] = defaultdict(list)
    for p in precedentes:
        if usado := _usado(p):
            grupos[(p.especie, _na_leitura(usado))].append(p.numero)
    marcados = []
    for p in precedentes:
        outros = [n for n in grupos.get((p.especie, _na_leitura(_usado(p))), []) if n != p.numero]
        if outros and p.problema is None:
            o_que = "mesma questão" if p.especie == "IRDR" else "mesmo texto"
            motivo = f"{o_que} do número {', '.join(map(str, outros))}"
            p = Precedente(**{**p.__dict__, "problema": motivo})
        marcados.append(p)
    return marcados


def rodada_dos_tribunais(do_stf: Rodada) -> Rodada:
    """Rodada que divide tudo com a consulta do STF, menos o teto, que é só destes tribunais."""
    dominio = urlsplit(pangea_bnp.URL_PESQUISA).netloc
    return Rodada(
        tetos={dominio: TETO_DA_RODADA},
        robots=do_stf.robots,
        bloqueios=do_stf.bloqueios,
        ultimo_acesso=do_stf.ultimo_acesso,
    )


def _descrever_erro(erro: Exception) -> str:
    if isinstance(erro, AcessoProibido | FalhaDeAcesso):
        return f"fonte pulada: {type(erro).__name__}: {erro}"
    return repr(erro)


@dataclass(frozen=True)
class FonteBnp:
    """Consulta de um tribunal, com a mesma forma dos módulos de fonte."""

    TRIBUNAL: str
    tipos: tuple[str, ...]

    @property
    def FONTE_ID(self) -> str:  # noqa: N802 - mesmo nome dos módulos de fonte
        """Identificador da fonte."""
        return f"{registro.PREFIXO_RESERVA}{self.TRIBUNAL.lower()}"

    @property
    def orgao(self) -> str:
        """Sigla no Pangea/BNP (``TRF1`` → ``TRF01``)."""
        return re.sub(r"\ATRF(\d)\Z", r"TRF0\1", self.TRIBUNAL)

    @property
    def ajuda(self) -> str:
        """Descrição curta para a linha de comando."""
        nomes = {"SUM": "súmulas", "IAC": "IAC", "IRDR": "IRDR sem a tese"}
        return f"{self.TRIBUNAL}: {' e '.join(nomes[t] for t in self.tipos)} pelo Pangea/BNP"

    def _registrar_fonte(self, conexao: sqlite3.Connection) -> None:
        enderecos = json.dumps(
            {
                "pesquisa": pangea_bnp.URL_PESQUISA,
                "pagina": pangea_bnp.URL_SITIO,
                "tipos": self.tipos,
            }
        )
        vigente = mais_recente(conexao, "fonte", "fonte_id", self.FONTE_ID)
        if vigente is not None and vigente["enderecos_json"] == enderecos:
            return
        conexao.execute(
            "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
            " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                agora_utc(),
                "fontes.pangea_bnp_tribunais",
                self.FONTE_ID,
                self.TRIBUNAL,
                f"{pangea_bnp.ORIGEM} — {self.ajuda.split(' pelo ')[0]}",
                "JSON",
                enderecos,
                json.dumps({"robots_txt": True, "sessao": False, "login": False}),
            ),
        )

    def _ler_tudo(
        self, conexao: sqlite3.Connection, pasta: Path, cliente: ClienteHttp, exec_id: str
    ) -> tuple[list[Precedente], dict[str, int]]:
        """Todos os resultados e a captura de cada um; confere o total declarado."""
        lidos: list[Precedente] = []
        capturas: dict[str, int] = {}
        pagina, total = 1, None
        while True:
            corpo = pangea_bnp.filtro(pagina, orgao=self.orgao, tipos=self.tipos)
            resposta = pangea_bnp.pesquisar(cliente, corpo)
            captura = guardar(
                conexao, pasta, self.FONTE_ID, pangea_bnp.URL_PESQUISA, resposta, exec_id
            )
            conexao.commit()
            itens, declarado = pangea_bnp.ler_itens(resposta.text)
            if total is not None and declarado != total:
                raise FonteInvalida(f"o total mudou durante a leitura: {total} → {declarado}")
            total = declarado
            for item in itens:
                precedente = ler_precedente(item, self.TRIBUNAL, self.orgao, self.tipos)
                if precedente.external_id in capturas:
                    raise FonteInvalida(f"enunciado repetido: {precedente.external_id}")
                capturas[precedente.external_id] = captura.id
                lidos.append(precedente)
            if not itens or pagina * pangea_bnp.TAMANHO_PAGINA >= total:
                break
            pagina += 1
        if len(lidos) != total or not lidos:
            raise FonteInvalida(f"total declarado {total} ≠ {len(lidos)} enunciados lidos")
        return marcar_repetidos(lidos), capturas

    def _gravar(
        self,
        conexao: sqlite3.Connection,
        pasta: Path,
        p: Precedente,
        captura_id: int,
        exec_id: str,
        contagens: Counter[str],
    ) -> None:
        numero = str(p.numero)
        enunciado = registro.Enunciado(
            p.external_id, self.TRIBUNAL, p.especie, None, numero, self.FONTE_ID
        )
        texto, tipo = p.escolha
        ultima = mais_recente(conexao, "versao_enunciado", "external_id", p.external_id)
        if ultima is not None and tipo == "QUESTAO" and ultima["texto_tipo"] != "QUESTAO":
            texto = ""  # a questão nunca entra por cima da tese já guardada
        if texto:
            campos = {
                "origem": pangea_bnp.ORIGEM,
                "documento_pangea": p.bruto,
                "url_pagina": pangea_bnp.URL_SITIO,
                "metodo_texto": METODO_TEXTO,
                "problema_do_texto": p.problema,
            }
            if p.especie == "IRDR":
                campos |= {"metodo_texto": METODO_QUESTAO, "marca_da_questao": QUESTAO_A_CONFERIR}
            resultado = registro.registrar_versao(
                conexao, pasta, enunciado, texto, tipo, campos, captura_id, exec_id, p.situacao
            )
        else:
            contagens["sem_texto"] += int(ultima is None)
            resultado = registro.registrar_sem_texto(
                conexao, enunciado, captura_id, exec_id, p.situacao
            )
        contagens["enunciados_novos"] += int(resultado.novo_enunciado)
        contagens["versoes_novas"] += int(resultado.nova_versao)
        contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)

    def _registro_de_teste(
        self,
        conexao: sqlite3.Connection,
        p: Precedente,
        captura_id: int,
        exec_id: str,
        contagens: Counter[str],
    ) -> bool:
        """Registro de teste do próprio serviço ("TESTE IAC 4"): fica só o aviso."""
        if p.texto or _REGISTRO_DE_TESTE.fullmatch(p.questao) is None:
            return False
        contagens["itens_com_erro"] += 1
        gravou = registro.registrar_rejeicao(
            conexao,
            "QUEBRA_COLETA",
            {"motivo": f"registro de teste da fonte: {p.questao!r}", "enunciado": p.external_id},
            exec_id,
            fonte_id=self.FONTE_ID,
            posicao=p.numero,
            impressao_item="sha256:" + hashlib.sha256(p.questao.encode("utf-8")).hexdigest(),
            captura_id=captura_id,
        )
        contagens["eventos_erro_novos"] += int(gravou)
        return True

    def coletar(
        self,
        conexao: sqlite3.Connection,
        pasta_dados: Path,
        cliente: ClienteHttp,
        hoje: date | None = None,
    ) -> dict[str, Any]:
        """Lê as espécies do tribunal e grava o que o banco não tem por outra fonte."""
        self._registrar_fonte(conexao)
        conexao.commit()
        exec_id = execucao.iniciar(conexao, MODULO, self.FONTE_ID)
        contagens: Counter[str] = Counter()
        a_conferir: dict[str, str] = {}
        familia = familia_do_tribunal(self.TRIBUNAL)
        conhecidas = ler_json("conversao_situacao")["familias"][familia]
        desconhecidas: Counter[str] = Counter()
        try:
            lidos, capturas = self._ler_tudo(conexao, pasta_dados, cliente, exec_id)
            registro.conferir_estrutura(
                conexao,
                self.FONTE_ID,
                exec_id,
                {f"campo:{campo}" for p in lidos for campo in p.bruto},
                len(lidos),
                max(capturas.values()),
            )
            for p in lidos:
                contagens["itens_lidos"] += 1
                captura_id = capturas[p.external_id]
                if self._registro_de_teste(conexao, p, captura_id, exec_id, contagens):
                    continue
                de_quem = registro.fonte_do_texto(conexao, p.external_id)
                if de_quem is not None and not registro.e_reserva(de_quem):
                    contagens["ja_tem_fonte_oficial"] += 1
                    continue
                if p.problema is not None:
                    a_conferir[p.external_id] = p.problema
                if p.situacao not in conhecidas and converter_situacao(familia, p.situacao) is None:
                    desconhecidas[p.situacao] += 1
                self._gravar(conexao, pasta_dados, p, captura_id, exec_id, contagens)
            if "SUM" in self.tipos:
                saltos = registro.registrar_saltos(
                    conexao,
                    self.TRIBUNAL,
                    "SUMULA",
                    {p.numero for p in lidos if p.especie == "SUMULA"},
                    f"não aparece no Pangea/BNP ({self.orgao} SUM)",
                    (hoje or date.today()).isoformat(),
                    f"fontes.{self.FONTE_ID}",
                )
                contagens["saltos_novos"] = len(saltos)
            conexao.commit()
        except Exception as erro:
            execucao.falhar(
                conexao, exec_id, MODULO, self.FONTE_ID, dict(contagens), _descrever_erro(erro)
            )
            raise
        extras: dict[str, Any] = {
            "leitura": "completa",
            "atualizacao_mais_nova": max(p.atualizado_em for p in lidos).isoformat(),
            "a_conferir": a_conferir,
            "situacoes_desconhecidas": dict(desconhecidas),
        }
        execucao.concluir(conexao, exec_id, MODULO, self.FONTE_ID, {**contagens, **extras})
        return {
            "execucao_id": exec_id,
            "url": pangea_bnp.URL_PESQUISA,
            "maior_numero": max(p.numero for p in lidos),
            "contagens": dict(contagens),
            **extras,
            "situacao": dict(Counter(p.situacao for p in lidos)),
        }

    def inspecionar(self, cliente: ClienteHttp) -> dict[str, Any]:
        """Lê a primeira página e mostra o total e três enunciados, sem gravar no banco."""
        corpo = pangea_bnp.filtro(1, orgao=self.orgao, tipos=self.tipos)
        itens, total = pangea_bnp.ler_itens(pangea_bnp.pesquisar(cliente, corpo).text)
        lidos = [ler_precedente(i, self.TRIBUNAL, self.orgao, self.tipos) for i in itens]
        return {
            "url": pangea_bnp.URL_PESQUISA,
            "total": total,
            "situacoes": dict(Counter(p.situacao for p in lidos)),
            "exemplos": [
                {"id": p.external_id, "problema": p.problema, "texto": p.escolha[0][:300]}
                for p in lidos[:3]
            ],
        }


FONTES: dict[str, FonteBnp] = {
    fonte.FONTE_ID: fonte for fonte in (FonteBnp(t, tipos) for t, tipos in TRIBUNAIS.items())
}
