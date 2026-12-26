"""Fonte: temas de repercussão geral do STF que não estão na lista de teses (brief 024).

Os números vêm dos saltos registrados pela fonte ``stf-repercussao-geral`` (temas sem tese).
Para cada um, lê a página pública do tema (``/jurisprudenciaRepercussao/tema.asp?num=<n>``,
permitida pelo ``robots.txt``, que só proíbe ``/processos``).

A página é montada por classes: ``tema-numero``, ``tema-titulo-link``, ``tema-descricao``
("Descrição: …"), ``tema-assuntos`` e campos rotulados (``div.tema-campo`` seguido de ``<p>``):
leading case, ministro, repercussão geral, datas e situação.

Texto (``html_v1`` + pontas): a descrição, sem o rótulo "Descrição:" (``QUESTAO``); sem
descrição, sem texto. Situação: o valor literal de "Situação:". Os demais campos vão para
``campos_fonte_json``. Para cada salto coletado grava-se uma vez um evento ``LIGACAO`` entre o
salto e o tema; o salto não é apagado.

Cada rodada lê os saltos novos e um grupo de ``GRUPO`` temas, os lidos há mais tempo (brief 043).
Tema que já ganhou tese na fonte ``stf-repercussao-geral`` não é mais lido aqui: a questão
entraria como versão mais nova e encobriria a tese.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import (
    AcessoProibido,
    ClienteHttp,
    FalhaDeAcesso,
    TetoDeAcessos,
)
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.fontes.stf_paginas_sumulas import (
    escolher_rodizio,
    leitura_mais_antiga,
    ultimas_leituras,
)
from claw_precedentes.identificador import formar

log = logging.getLogger(__name__)

TRIBUNAL = "STF"
ESPECIE = "TEMA_RG"
MODULO = "coleta"
FONTE_ID = "stf-temas-sem-tese"
GRUPO = 40
URL_TEMA = "https://portal.stf.jus.br/jurisprudenciaRepercussao/tema.asp?num={numero}"
METODO_TEXTO = f"{METODO_HTML}+pontas"
DESCRICAO = "STF — temas de repercussão geral sem tese pela página de cada tema"

_CAMPO = re.compile(r'(?is)<div class="tema-campo">(.*?)</div>\s*<p[^>]*>(.*?)</p>')


class FonteInvalida(RuntimeError):
    """A página do tema não tem a estrutura esperada."""


@dataclass
class TemaLido:
    """Tema lido da página."""

    numero: int
    titulo: str
    descricao: str
    assuntos: str
    campos: dict[str, str] = field(default_factory=dict)

    @property
    def situacao(self) -> str:
        """Valor literal de "Situação:" (vazio se ausente)."""
        return self.campos.get("Situação:", "")


def _limpo(fragmento: str) -> str:
    return re.sub(r"\s+", " ", texto_html_v1(fragmento)).strip()


def ler_tema(fonte: str, numero: int) -> TemaLido:
    """Campos da página de um tema."""
    achado = re.search(r'(?is)<div class="tema-numero">.*?<a[^>]*>\s*(\d+)\s*</a>', fonte)
    if achado is None:
        raise FonteInvalida(f"tema {numero}: página sem o número do tema")
    if int(achado.group(1)) != numero:
        raise FonteInvalida(f"tema {numero}: a página mostra o tema {achado.group(1)}")
    titulo = re.search(r'(?is)<div class="tema-titulo-link">.*?<a[^>]*>(.*?)</a>', fonte)
    descricao_html = re.search(r'(?is)<div class="tema-descricao">\s*<p[^>]*>(.*?)</p>', fonte)
    descricao = aparar_pontas(texto_html_v1(descricao_html.group(1))) if descricao_html else ""
    descricao = aparar_pontas(re.sub(r"\A\s*Descrição:\s*", "", descricao))
    assuntos = re.search(r'(?is)<p class="tema-assuntos--p">(.*?)</p>', fonte)
    tema = TemaLido(
        numero,
        _limpo(titulo.group(1)) if titulo else "",
        descricao,
        _limpo(assuntos.group(1)) if assuntos else "",
    )
    for rotulo, valor in _CAMPO.findall(fonte):
        tema.campos.setdefault(_limpo(rotulo), _limpo(valor))
    return tema


def numeros_sem_tese(conexao: sqlite3.Connection) -> list[tuple[int, int]]:
    """(número, id do salto) dos temas registrados como salto na lista de teses."""
    linhas = conexao.execute(
        "SELECT numero, MIN(id) FROM salto_numeracao WHERE court_name = ? AND especie = ?"
        " GROUP BY numero",
        (TRIBUNAL, ESPECIE),
    ).fetchall()
    return sorted((int(n), int(i)) for n, i in linhas)


def _ids_com(conexao: sqlite3.Connection, consulta: str) -> set[int]:
    return {
        int(ext.rsplit(":", 1)[1])
        for (ext,) in conexao.execute(consulta, (f"{TRIBUNAL}:{ESPECIE}:%",))
    }


def _com_tese(conexao: sqlite3.Connection) -> set[int]:
    """Temas cuja última versão de texto já é a tese."""
    return _ids_com(
        conexao,
        "SELECT external_id FROM versao_enunciado WHERE texto_tipo = 'TESE' AND id IN"
        " (SELECT MAX(id) FROM versao_enunciado WHERE external_id LIKE ? GROUP BY external_id)",
    )


def _rotulos_conhecidos(conexao: sqlite3.Connection, numeros: set[int]) -> set[str]:
    """Rótulos de campo já vistos nas páginas destes temas.

    Um grupo não mostra todos os rótulos do site; sem isso, cada grupo pareceria uma página nova.
    """
    return {
        f"campo:{rotulo}"
        for ext, campos in conexao.execute(
            "SELECT external_id, campos_fonte_json FROM versao_enunciado WHERE texto_tipo ="
            " 'QUESTAO' AND external_id LIKE ?",
            (f"{TRIBUNAL}:{ESPECIE}:%",),
        )
        if int(ext.rsplit(":", 1)[1]) in numeros
        for rotulo in json.loads(campos).get("campos", {})
    }


def _obter(cliente: ClienteHttp, url: str) -> httpx.Response:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    return resposta


def _registrar_fonte(conexao: sqlite3.Connection) -> None:
    enderecos = json.dumps({"tema": URL_TEMA})
    vigente = mais_recente(conexao, "fonte", "fonte_id", FONTE_ID)
    if vigente is not None and vigente["enderecos_json"] == enderecos:
        return
    conexao.execute(
        "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
        " solucao_tecnica, enderecos_json, regras_acesso_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            "fontes.stf_temas_sem_tese",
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


def _ligar(
    conexao: sqlite3.Connection,
    external_id: str,
    numero: int,
    salto_id: int,
    exec_id: str,
    captura_id: int,
) -> bool:
    ja = conexao.execute(
        "SELECT 1 FROM evento WHERE tipo_evento = 'LIGACAO' AND external_id = ?"
        " AND json_extract(dados_json, '$.salto_id') = ?",
        (external_id, salto_id),
    ).fetchone()
    if ja is not None:
        return False
    registro.gravar_evento(
        conexao,
        "LIGACAO",
        {
            "salto_id": salto_id,
            "numero": numero,
            "motivo": "tema sem tese coletado pela página do tema (brief 024)",
        },
        exec_id,
        external_id=external_id,
        fonte_id=FONTE_ID,
        captura_id=captura_id,
    )
    return True


def coletar(
    conexao: sqlite3.Connection, pasta_dados: Path, cliente: ClienteHttp, completo: bool = False
) -> dict[str, Any]:
    """Coleta a página dos temas novos e do grupo do rodízio; ``completo`` lê todos."""
    _registrar_fonte(conexao)
    conexao.commit()
    exec_id = execucao.iniciar(conexao, MODULO, FONTE_ID)
    contagens: Counter[str] = Counter()
    situacoes: Counter[str] = Counter()
    faltas: dict[int, str] = {}
    numeros = numeros_sem_tese(conexao)
    saltos = dict(numeros)
    no_banco = _ids_com(conexao, "SELECT external_id FROM enunciado WHERE external_id LIKE ?")
    com_tese = _com_tese(conexao)
    enderecos = {n: URL_TEMA.format(numero=n) for n in saltos if n not in com_tese}
    novos = [n for n in enderecos if n not in no_banco]
    conhecidos = {n: url for n, url in enderecos.items() if n in no_banco}
    grupo = len(conhecidos) if completo else GRUPO
    a_ler = novos + escolher_rodizio(conhecidos, ultimas_leituras(conexao, FONTE_ID), grupo)
    parou: int | None = None
    try:
        lidos: list[tuple[TemaLido, int, int, str]] = []
        for numero in a_ler:
            salto_id, url = saltos[numero], enderecos[numero]
            try:
                resposta = _obter(cliente, url)
                captura = guardar(conexao, pasta_dados, FONTE_ID, url, resposta, exec_id)
                conexao.commit()
                lidos.append((ler_tema(resposta.text, numero), salto_id, captura.id, url))
            except TetoDeAcessos as erro:
                parou = numero
                log.warning("%s: parou antes do tema %d: %s", FONTE_ID, numero, erro)
                break
            except FonteInvalida as erro:
                faltas[numero] = str(erro)
                contagens["itens_com_erro"] += 1
                if registro.registrar_rejeicao(
                    conexao,
                    "QUEBRA_COLETA",
                    {"motivo": str(erro), "numero": numero},
                    exec_id,
                    fonte_id=FONTE_ID,
                    posicao=numero,
                    impressao_item="sha256:" + hashlib.sha256(str(erro).encode()).hexdigest(),
                ):
                    contagens["eventos_erro_novos"] += 1
        registro.conferir_estrutura(
            conexao,
            FONTE_ID,
            exec_id,
            {f"campo:{c}" for tema, _, _, _ in lidos for c in tema.campos}
            | _rotulos_conhecidos(conexao, set(enderecos)),
            len(saltos),
        )
        if parou is not None:
            contagens["parou_no_teto"] = 1
            execucao.ponto(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), f"tema {parou}")
        vistos = {tema.numero for tema, _, _, _ in lidos} | set(faltas)
        for numero in sorted(set(saltos) & no_banco - vistos):
            registro.anotar_presenca(exec_id, formar(TRIBUNAL, ESPECIE, str(numero)), visto=False)
            contagens["fora_do_grupo"] += 1
        for tema, salto_id, captura_id, url in lidos:
            numero = tema.numero
            situacao = tema.situacao or "Sem situação na página do tema"
            situacoes[situacao] += 1
            contagens["temas_lidos"] += 1
            external_id = formar(TRIBUNAL, ESPECIE, str(numero))
            enunciado = registro.Enunciado(
                external_id, TRIBUNAL, ESPECIE, None, str(numero), FONTE_ID
            )
            campos = {
                "titulo": tema.titulo,
                "assuntos": tema.assuntos,
                "campos": tema.campos,
                "url_tema": url,
                "metodo_texto": METODO_TEXTO,
            }
            if tema.descricao:
                resultado = registro.registrar_versao(
                    conexao,
                    pasta_dados,
                    enunciado,
                    tema.descricao,
                    "QUESTAO",
                    campos,
                    captura_id,
                    exec_id,
                    situacao=situacao,
                )
            else:
                contagens["sem_texto"] += 1
                resultado = registro.registrar_sem_texto(
                    conexao, enunciado, captura_id, exec_id, situacao=situacao
                )
            contagens["enunciados_novos"] += int(resultado.novo_enunciado)
            contagens["versoes_novas"] += int(resultado.nova_versao)
            contagens["mudancas_situacao"] += int(resultado.mudanca_situacao)
            if _ligar(conexao, external_id, numero, salto_id, exec_id, captura_id):
                contagens["ligacoes_novas"] += 1
        mais_antiga = leitura_mais_antiga(conhecidos, ultimas_leituras(conexao, FONTE_ID, exec_id))
        extras: dict[str, Any] = {"leitura_mais_antiga": mais_antiga}
        conexao.commit()
    except Exception as erro:
        execucao.falhar(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), _descrever_erro(erro))
        raise
    execucao.concluir(conexao, exec_id, MODULO, FONTE_ID, {**contagens, **extras})
    return {
        "execucao_id": exec_id,
        "url": URL_TEMA,
        "maior_numero": max(n for n, _ in numeros) if numeros else None,
        "contagens": dict(contagens),
        **extras,
        "situacao": dict(situacoes),
        "faltas": faltas,
    }


def inspecionar(cliente: ClienteHttp) -> dict[str, Any]:
    """Lê as páginas de três temas conhecidos sem tese, sem gravar no banco."""
    exemplos = []
    for numero in (38, 79, 97):
        tema = ler_tema(_obter(cliente, URL_TEMA.format(numero=numero)).text, numero)
        exemplos.append(
            {"numero": numero, "situacao": tema.situacao, "descricao": tema.descricao[:300]}
        )
    return {"url": URL_TEMA, "exemplos": exemplos}
