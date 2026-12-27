"""Fonte: planilha de repercussão geral que o dono exporta do painel do STF (brief 048).

O site do STF recusa o programa; a planilha chega pela mão do dono, em ``dados/entrada/stf/``, e
é lida do disco, sem nenhum acesso à rede. Uma linha por tema, colunas lidas pelo nome.

Tese, nesta ordem: coluna "Tese"; trecho entre aspas depois de "seguinte tese" na coluna "Decisão
julgamento tema", copiado letra por letra. Campo perto do limite de 4.000 caracteres é tratado
como cortado e nunca vira tese. ``_x000D_`` é a quebra de linha do Excel.

A planilha só muda o que ela contradiz: tese igual fica como está, tese só com palavra colada no
banco ganha versão nova, tese diferente vira ``DIVERGENCIA``. A situação só muda quando o
significado muda. Tudo entra numa transação só: planilha recusada não deixa nada no banco.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
import zipfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar_arquivo
from claw_precedentes.efeito import SITUACOES_EM_VIGOR, rotulo_da_situacao
from claw_precedentes.extracao_html import aparar_pontas
from claw_precedentes.identificador import formar
from claw_precedentes.leitura import repercussao_geral_negada
from claw_precedentes.padronizacao import sha256_bytes
from claw_precedentes.vocabulario import converter_situacao, ler_json

log = logging.getLogger(__name__)

MODULO = "coleta"
FONTE_ID = registro.FONTE_PLANILHA_STF
TRIBUNAL = "STF"
ESPECIE = "TEMA_RG"
PASTA_ENTRADA = "entrada/stf"
URL_PAINEL = "https://transparencia.stf.jus.br/extensions/repercussao_geral/repercussao_geral.html"
DESCRICAO = "STF, planilha de repercussão geral exportada do painel pelo dono"
METODO_TEXTO = "xlsx_celula+pontas"
LIMITE_CORTE = 3990
COLUNAS = {
    "numero": "Número tema",
    "titulo": "Título tema",
    "descricao": "Descrição tema",
    "tese": "Tese",
    "paradigma": "Processo paradigma",
    "situacao_rg": "Situação repercussão geral",
    "situacao_paradigma": "Situação Processo Paradigma",
    "link": "Link Processo",
    "suspensao": "Situação Suspensão Nacional",
    "suspensa_em": "Data Determinação Suspensão Nacional",
    "revogada_em": "Data Revogação Suspensão Nacional",
    "decisao": "Decisão julgamento tema",
}
SUSPENSAO_AUSENTE = ("Sem Suspensão Nacional", "")
PUBLICACAO_A_CONFERIR = "publicação do acórdão a conferir"
FONTES_DIVERGENTES = "fontes do STF divergentes"
_XML = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_ABERTURA = re.compile(r"seguinte tese\s*:?\s*[\"“]", re.IGNORECASE)
_FECHAMENTO = re.compile(
    r"[\"”](?=\s*\.?\s*(?:Tudo nos termos|Redigirá o acórdão|Plenário|\Z))", re.IGNORECASE
)


class FonteInvalida(RuntimeError):
    """A planilha não tem a forma esperada: nada é gravado."""


@dataclass(frozen=True)
class Tema:
    """Uma linha da planilha, com os nomes de ``COLUNAS``."""

    numero: int
    celulas: dict[str, str]

    @property
    def situacao(self) -> str:
        """Literal gravado: as duas colunas de situação da planilha, sem juízo."""
        rg = self.celulas["situacao_rg"].strip("*")
        return f"{rg}. Processo paradigma: {self.celulas['situacao_paradigma']}"

    @property
    def cancelado(self) -> bool:
        """Tema cancelado: o texto da coluna "Tese" é o motivo, e não tese."""
        return self.celulas["situacao_rg"].strip("*") == "Cancelado"

    @property
    def cortada(self) -> bool:
        """A coluna "Tese" chegou ao limite da célula e pode ter perdido o fim."""
        return len(self.celulas["tese"]) >= LIMITE_CORTE

    @property
    def tese(self) -> str | None:
        """Tese inteira, da coluna própria ou da decisão; ``None`` sem certeza."""
        if self.cancelado or self.cortada:
            return None
        return texto_da_celula(self.celulas["tese"]) or tese_da_decisao(self.celulas["decisao"])


def texto_da_celula(valor: str) -> str:
    """Texto da célula com a quebra de linha do Excel no lugar da marca, sem as pontas."""
    return aparar_pontas(valor.replace("_x000D_\n", "\n").replace("_x000D_", "\n"))


def tese_da_decisao(decisao: str) -> str | None:
    """Trecho entre aspas depois de "seguinte tese"; ``None`` sem abertura e fechamento claros.

    Só fecha a aspa que antecede "Tudo nos termos", "Redigirá o acórdão", "Plenário" ou o fim.
    """
    if len(decisao) >= LIMITE_CORTE:
        return None
    texto = texto_da_celula(decisao)
    aberturas = list(_ABERTURA.finditer(texto))
    if len(aberturas) != 1:
        return None
    fim = _FECHAMENTO.search(texto, aberturas[0].end())
    return aparar_pontas(texto[aberturas[0].end() : fim.start()]) or None if fim else None


def _linhas(caminho: Path) -> tuple[list[dict[str, str]], str | None]:
    """Linhas da primeira aba, por letra de coluna, e a data em que o STF gerou o arquivo."""
    try:
        with zipfile.ZipFile(caminho) as arquivo:
            nomes = arquivo.namelist()
            comuns: list[str] = []
            if "xl/sharedStrings.xml" in nomes:
                raiz = ElementTree.fromstring(arquivo.read("xl/sharedStrings.xml"))
                comuns = [_texto_xml(item) for item in raiz.iter(f"{_XML}si")]
            abas = sorted(n for n in nomes if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
            aba = ElementTree.fromstring(arquivo.read(abas[0]))
            criada = None
            if "docProps/core.xml" in nomes:
                nucleo = ElementTree.fromstring(arquivo.read("docProps/core.xml"))
                criada = nucleo.findtext("{http://purl.org/dc/terms/}created")
    except (zipfile.BadZipFile, ElementTree.ParseError, IndexError, KeyError) as erro:
        raise FonteInvalida(f"o arquivo não é uma planilha .xlsx legível: {erro}") from erro
    linhas = []
    for linha in aba.iter(f"{_XML}row"):
        celulas = {}
        for celula in linha.iter(f"{_XML}c"):
            interna, valor = celula.find(f"{_XML}is"), celula.findtext(f"{_XML}v")
            if interna is not None:
                valor = _texto_xml(interna)
            elif celula.get("t") == "s" and valor is not None:
                valor = comuns[int(valor)]
            if valor is not None:
                celulas[re.sub(r"\d", "", celula.get("r") or "")] = valor
        linhas.append(celulas)
    return linhas, criada


def _texto_xml(elemento: ElementTree.Element) -> str:
    return "".join(t.text or "" for t in elemento.iter(f"{_XML}t"))


def ler_planilha(caminho: Path) -> tuple[list[Tema], list[str], str | None]:
    """Temas em ordem de número, nomes das colunas e data da exportação."""
    linhas, criada = _linhas(caminho)
    cabecalho = {nome.strip(): letra for letra, nome in (linhas[0] if linhas else {}).items()}
    if faltam := [nome for nome in COLUNAS.values() if nome not in cabecalho]:
        raise FonteInvalida(f"a planilha não tem a coluna {', '.join(faltam)}")
    temas: dict[int, Tema] = {}
    for posicao, linha in enumerate(linhas[1:], start=2):
        if not linha:
            continue
        # "-" é como o painel mostra a célula vazia
        celulas = {c: linha.get(cabecalho[nome], "") for c, nome in COLUNAS.items()}
        celulas = {c: "" if v.strip() == "-" else v for c, v in celulas.items()}
        achado = re.fullmatch(r"\s*(\d+)(?:\.0+)?\s*", celulas["numero"])
        if achado is None:
            raise FonteInvalida(f"linha {posicao}: número de tema ilegível: {celulas['numero']!r}")
        numero = int(achado.group(1))
        if numero in temas:
            raise FonteInvalida(f"tema repetido na planilha: {numero}")
        temas[numero] = Tema(numero, celulas)
    if not temas:
        raise FonteInvalida("a planilha não tem nenhum tema")
    return [temas[n] for n in sorted(temas)], sorted(cabecalho), criada


def _data(serial: str) -> str | None:
    """Número de série do Excel → ``AAAA-MM-DD``; ``None`` quando a célula está vazia."""
    if not serial.strip():
        return None
    try:
        return (datetime(1899, 12, 30) + timedelta(days=float(serial))).date().isoformat()
    except (ValueError, OverflowError) as erro:
        raise FonteInvalida(f"data ilegível na planilha: {serial!r}") from erro


@cache
def _tabela() -> dict[str, Any]:
    return ler_json("situacao_planilha_stf")


@cache
def _situacoes_da_tabela() -> frozenset[tuple[str, str]]:
    return frozenset((e["rg"], e["paradigma"]) for e in _tabela()["entradas"])


@dataclass(frozen=True)
class _Guardado:
    texto: str | None
    texto_tipo: str | None
    campos: dict[str, Any]
    literal: str | None
    convertida: str | None


def _guardado(conexao: sqlite3.Connection, pasta: Path, external_id: str) -> _Guardado | None:
    """Texto e situação mais novos do tema; ``None`` se ele não está no banco."""
    if mais_recente(conexao, "enunciado", "external_id", external_id) is None:
        return None
    literal, convertida = registro.situacao_vigente(conexao, external_id)
    versao = mais_recente(conexao, "versao_enunciado", "external_id", external_id)
    if versao is None:
        return _Guardado(None, None, {}, literal, convertida)
    texto = (pasta / str(versao["caminho_txt"])).read_bytes().decode("utf-8")
    campos = json.loads(versao["campos_fonte_json"] or "{}")
    return _Guardado(texto, versao["texto_tipo"], campos, literal, convertida)


def _espacos(texto: str) -> tuple[str, list[bool]]:
    """Letras sem os espaços e, para cada uma, se há espaço antes dela."""
    letras, antes, espaco = [], [], False
    for c in texto:
        if c.isspace():
            espaco = True
            continue
        letras.append(c)
        antes.append(espaco)
        espaco = False
    return "".join(letras), antes


def comparar_tese(da_planilha: str, do_banco: str) -> str:
    """``igual``, ``colada`` (o banco juntou duas palavras) ou ``diferente`` em alguma letra.

    Falta de espaço ao lado de pontuação, como em "1.2.", é a quebra de linha que a página do
    STF não mostra, e conta como igual.
    """
    letras, daqui = _espacos(da_planilha)
    outras, de_la = _espacos(do_banco)
    if letras != outras:
        return "diferente"
    for i in range(1, len(letras)):
        if daqui[i] and not de_la[i] and letras[i - 1].isalpha() and letras[i].isalpha():
            return "colada"
    return "igual"


def _aviso(
    conexao: sqlite3.Connection,
    ext: str,
    motivo: str,
    dados: dict[str, Any],
    captura_id: int,
    exec_id: str,
) -> bool:
    """Grava ``DIVERGENCIA`` uma vez por conteúdo; devolve se gravou."""
    corpo = json.dumps([motivo, dados], ensure_ascii=False, sort_keys=True)
    chave = "sha256:" + hashlib.sha256(corpo.encode("utf-8")).hexdigest()
    ja = conexao.execute(
        "SELECT 1 FROM evento WHERE tipo_evento = 'DIVERGENCIA' AND external_id = ?"
        " AND fonte_id = ? AND json_extract(dados_json, '$.impressao') = ?",
        (ext, FONTE_ID, chave),
    ).fetchone()
    if ja is None:
        registro.gravar_evento(
            conexao,
            "DIVERGENCIA",
            {"motivo": motivo, "impressao": chave, **dados},
            exec_id,
            ext,
            FONTE_ID,
            captura_id,
        )
    return ja is None


def _suspensao(
    conexao: sqlite3.Connection, ext: str, tema: Tema, captura_id: int, exec_id: str
) -> bool:
    """Grava ``SUSPENSAO`` quando a suspensão nacional do tema mudou; devolve se gravou."""
    situacao = tema.celulas["suspensao"]
    if tema.cancelado:
        return False
    dados = {
        "situacao": situacao,
        "data": _data(tema.celulas["suspensa_em"]),
        "fim": _data(tema.celulas["revogada_em"]),
    }
    linha = conexao.execute(
        "SELECT dados_json FROM evento WHERE external_id = ? AND tipo_evento = 'SUSPENSAO'"
        " ORDER BY id DESC LIMIT 1",
        (ext,),
    ).fetchone()
    if json.loads(linha[0]) == dados if linha else situacao in SUSPENSAO_AUSENTE:
        return False
    registro.gravar_evento(conexao, "SUSPENSAO", dados, exec_id, ext, FONTE_ID, captura_id)
    return True


class _Gravacao:
    """Aplica os temas de uma planilha ao banco, numa execução."""

    def __init__(
        self, conexao: sqlite3.Connection, pasta: Path, captura_id: int, exec_id: str
    ) -> None:
        self.conexao, self.pasta = conexao, pasta
        self.captura_id, self.exec_id = captura_id, exec_id
        self.contagens: Counter[str] = Counter()
        self.listas: dict[str, list[int]] = {}

    def _anotar(self, lista: str, numero: int) -> None:
        self.listas.setdefault(lista, []).append(numero)

    def _versao(self, tema: Tema, texto: str, tipo: str, situacao: str | None) -> None:
        ext = formar(TRIBUNAL, ESPECIE, str(tema.numero))
        campos = {
            "titulo": texto_da_celula(tema.celulas["titulo"]),
            "questao": texto_da_celula(tema.celulas["descricao"]),
            "processosParadigma": tema.celulas["paradigma"],
            "url_processo": tema.celulas["link"],
            "url_pagina": URL_PAINEL,
            "metodo_texto": METODO_TEXTO,
            "coluna_do_texto": self._coluna(tema, tipo),
        }
        resultado = registro.registrar_versao(
            self.conexao,
            self.pasta,
            registro.Enunciado(ext, TRIBUNAL, ESPECIE, None, str(tema.numero), FONTE_ID),
            texto,
            tipo,
            campos,
            self.captura_id,
            self.exec_id,
            situacao=situacao,
        )
        self.contagens["enunciados_novos"] += int(resultado.novo_enunciado)
        self.contagens["versoes_novas"] += int(resultado.nova_versao)

    @staticmethod
    def _coluna(tema: Tema, tipo: str) -> str:
        if tipo != "TESE":
            return COLUNAS["descricao" if tema.celulas["descricao"] else "titulo"]
        return COLUNAS["tese" if tema.celulas["tese"] else "decisao"]

    def _texto(self, tema: Tema, guardado: _Guardado, ext: str) -> bool:
        """Grava ou compara a tese; devolve se o texto do banco foi conferido."""
        tese = tema.tese
        if tema.cortada:
            self._anotar("teses_cortadas", tema.numero)
            return False
        if tese is None:
            questao = texto_da_celula(tema.celulas["descricao"])
            return guardado.texto_tipo == "QUESTAO" and (
                comparar_tese(questao, guardado.texto or "") != "diferente"
            )
        if guardado.texto_tipo != "TESE":
            self._versao(tema, tese, "TESE", guardado.literal)
            self._anotar("teses_novas", tema.numero)
            return True
        achado = comparar_tese(tese, guardado.texto or "")
        if achado == "colada":
            self._versao(tema, tese, "TESE", guardado.literal)
            self._anotar("palavras_separadas", tema.numero)
        elif achado == "diferente":
            self._anotar("teses_diferentes", tema.numero)
            dados = {"tese_da_planilha": tese}
            self._divergir(ext, "tese diferente na planilha do STF", dados)
        return achado != "diferente"

    def _divergir(self, ext: str, motivo: str, dados: dict[str, Any]) -> None:
        gravou = _aviso(self.conexao, ext, motivo, dados, self.captura_id, self.exec_id)
        self.contagens["divergencias_novas"] += int(gravou)

    def _situacao(self, tema: Tema, guardado: _Guardado, ext: str) -> None:
        """Troca a situação só quando o significado muda; em dúvida, avisa e mantém."""
        novo = tema.situacao
        rg, paradigma = tema.celulas["situacao_rg"], tema.celulas["situacao_paradigma"]
        if (rg.strip("*"), paradigma) not in _situacoes_da_tabela():
            self._anotar("situacoes_desconhecidas", tema.numero)
            return
        negada_no_banco = repercussao_geral_negada(ESPECIE, guardado.literal, guardado.campos)
        negada_aqui = repercussao_geral_negada(ESPECIE, novo, {})
        convertida = converter_situacao(TRIBUNAL, novo)
        em_vigor = guardado.convertida in SITUACOES_EM_VIGOR and not negada_no_banco
        dados = {"situacao_da_planilha": novo, "situacao_mantida": guardado.literal}
        if em_vigor and convertida is None and not negada_aqui:
            if tema.numero in _tabela()["publicacao_a_conferir"]:
                self._anotar("publicacao_a_conferir", tema.numero)
                self._divergir(ext, PUBLICACAO_A_CONFERIR, dados)
                return
        if (em_vigor and guardado.texto_tipo == "TESE" and negada_aqui) or (
            negada_no_banco and not negada_aqui and not tema.cancelado
        ):
            self._anotar("fontes_divergentes", tema.numero)
            self._divergir(ext, FONTES_DIVERGENTES, dados)
            return
        antes = self._significado(guardado.literal, guardado.convertida, guardado.campos)
        if antes == self._significado(novo, convertida, guardado.campos):
            return
        enunciado = registro.Enunciado(ext, TRIBUNAL, ESPECIE, None, str(tema.numero), FONTE_ID)
        resultado = registro.registrar_sem_texto(
            self.conexao, enunciado, self.captura_id, self.exec_id, novo
        )
        self.contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)

    @staticmethod
    def _significado(
        literal: str | None, convertida: str | None, campos: dict[str, Any]
    ) -> tuple[str | None, str]:
        if repercussao_geral_negada(ESPECIE, literal, campos):
            convertida = None
        return convertida, rotulo_da_situacao(ESPECIE, literal, convertida, campos, None, [])

    def tema(self, tema: Tema) -> None:
        """Um tema: texto, situação, suspensão e presença."""
        ext = formar(TRIBUNAL, ESPECIE, str(tema.numero))
        guardado = _guardado(self.conexao, self.pasta, ext)
        if guardado is None:
            questao = texto_da_celula(tema.celulas["descricao"] or tema.celulas["titulo"])
            tese = tema.tese
            self._versao(tema, tese or questao, "TESE" if tese else "QUESTAO", tema.situacao)
            self._anotar("temas_novos", tema.numero)
            conferido = True
        else:
            conferido = self._texto(tema, guardado, ext)
            self._situacao(tema, guardado, ext)
        gravou = _suspensao(self.conexao, ext, tema, self.captura_id, self.exec_id)
        self.contagens["suspensoes_novas"] += int(gravou)
        registro.anotar_presenca(self.exec_id, ext, visto=conferido)


def arquivo_mais_novo(pasta_dados: Path) -> Path | None:
    """A planilha mais nova da pasta de entrada; ``None`` se não há nenhuma."""
    arquivos = [a for a in (pasta_dados / PASTA_ENTRADA).glob("*.xlsx") if a.name[0] not in "~."]
    return max(arquivos, key=lambda a: a.stat().st_mtime, default=None)


def ja_lida(conexao: sqlite3.Connection, caminho: Path) -> bool:
    """O conteúdo do arquivo já foi lido em alguma coleta."""
    sha = sha256_bytes(caminho.read_bytes())
    return (
        conexao.execute(
            "SELECT 1 FROM captura WHERE fonte_id = ? AND sha256_bytes = ?", (FONTE_ID, sha)
        ).fetchone()
        is not None
    )


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    if mais_recente(conexao, "fonte", "fonte_id", FONTE_ID) is not None:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.stf_planilha_rg",
            FONTE_ID,
            TRIBUNAL,
            DESCRICAO,
            "XLSX exportado à mão",
            json.dumps({"pagina": URL_PAINEL}),
            json.dumps({"acesso": "nenhum: arquivo entregue pelo dono"}, ensure_ascii=False),
        ),
    )


def _temas_na_ultima(conexao: sqlite3.Connection) -> int:
    linha = conexao.execute(
        "SELECT json_extract(contagens_json, '$.temas_lidos') FROM execucao_evento"
        " WHERE fonte_id = ? AND fase = 'CONCLUIDA' ORDER BY id DESC LIMIT 1",
        (FONTE_ID,),
    ).fetchone()
    return int(linha[0] or 0) if linha else 0


def coletar(conexao: sqlite3.Connection, pasta_dados: Path, caminho: Path) -> dict[str, Any]:
    """Lê a planilha inteira e grava só o que ela muda, tudo ou nada."""
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    try:
        temas, colunas, criada = ler_planilha(caminho)
        if len(temas) < (antes := _temas_na_ultima(conexao)):
            raise FonteInvalida(f"a planilha tem {len(temas)} temas, e a última tinha {antes}")
        _registrar_fonte(conexao)
        captura = guardar_arquivo(conexao, pasta_dados, FONTE_ID, URL_PAINEL, caminho, exec_id)
        gravacao = _Gravacao(conexao, pasta_dados, captura.id, exec_id)
        contagens = gravacao.contagens
        for tema in temas:
            gravacao.tema(tema)
        estrutura = {f"coluna:{nome}" for nome in colunas}
        registro.conferir_estrutura(conexao, FONTE_ID, exec_id, estrutura, len(temas), captura.id)
        contagens["temas_lidos"] = len(temas)
        extras: dict[str, Any] = {
            "exportada_em": criada,
            "colunas": colunas,
            "listas": gravacao.listas,
        }
        conexao.commit()
    except Exception as erro:
        descricao = str(erro) if isinstance(erro, FonteInvalida) else repr(erro)
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), descricao)
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, {**contagens, **extras})
    return {
        "execucao_id": exec_id,
        "arquivo": caminho.name,
        "maior_numero": temas[-1].numero,
        "contagens": dict(contagens),
        **extras,
        "situacao": dict(Counter(tema.situacao for tema in temas)),
    }
