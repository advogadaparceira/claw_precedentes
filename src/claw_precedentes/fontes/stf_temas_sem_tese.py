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
Tema que já ganhou tese na fonte ``stf-repercussao-geral`` não é mais lido aqui.

Tese (brief 045): tema julgado e sem tese de fonte oficial no banco tem lida também a página de
andamento (``stf_andamento``), a única que a mostra. A questão nunca entra por cima de uma tese.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import execucao, registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar, guardar_falha
from claw_precedentes.coleta.http import (
    AcessoBloqueado,
    AcessoProibido,
    ClienteHttp,
    FalhaDeAcesso,
    TetoDeAcessos,
)
from claw_precedentes.extracao_html import METODO_HTML, aparar_pontas, texto_html_v1
from claw_precedentes.fontes import stf_andamento
from claw_precedentes.fontes.stf_paginas_sumulas import (
    escolher_rodizio,
    leitura_mais_antiga,
    ultimas_leituras,
)
from claw_precedentes.identificador import formar
from claw_precedentes.leitura import estado_da_rg

log = logging.getLogger(__name__)

TRIBUNAL = "STF"
ESPECIE = "TEMA_RG"
MODULO = "coleta"
FONTE_ID = "stf-temas-sem-tese"
GRUPO = 40
URL_TEMA = "https://portal.stf.jus.br/jurisprudenciaRepercussao/tema.asp?num={numero}"
METODO_TEXTO = f"{METODO_HTML}+pontas"
DESCRICAO = "STF — temas de repercussão geral sem tese pela página de cada tema"

SITUACOES_JULGADAS = ("mérito julgado", "acórdão de mérito publicado", "trânsito em julgado")
"""Começos da situação de um tema julgado: só esses têm a página de andamento lida."""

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
    endereco_do_andamento: str | None = None

    @property
    def situacao(self) -> str:
        """Valor literal de "Situação:" (vazio se ausente)."""
        return self.campos.get("Situação:", "")

    @property
    def julgado(self) -> bool:
        """O mérito foi julgado: a tese pode estar na página de andamento."""
        return self.situacao.casefold().startswith(SITUACOES_JULGADAS)


@dataclass(frozen=True)
class _Lido:
    """Tema lido na rodada e, se houver, a página de andamento com a captura dela."""

    tema: TemaLido
    salto_id: int
    captura_id: int
    url: str
    andamento: stf_andamento.Andamento | None = None
    captura_do_andamento: int | None = None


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
    tema.endereco_do_andamento = stf_andamento.endereco_do_andamento(
        fonte, URL_TEMA.format(numero=numero), numero
    )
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


def _fontes_das_teses(conexao: sqlite3.Connection) -> dict[int, str]:
    """Fonte da tese dos temas cuja última versão de texto já é a tese."""
    return {
        int(ext.rsplit(":", 1)[1]): str(fonte_id)
        for ext, fonte_id in conexao.execute(
            "SELECT v.external_id, c.fonte_id FROM versao_enunciado v JOIN captura c"
            " ON c.id = v.captura_id WHERE v.texto_tipo = 'TESE' AND v.id IN (SELECT MAX(id)"
            " FROM versao_enunciado WHERE external_id LIKE ? GROUP BY external_id)",
            (f"{TRIBUNAL}:{ESPECIE}:%",),
        )
    }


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


def _com_o_andamento(
    conexao: sqlite3.Connection, pasta: Path, cliente: ClienteHttp, exec_id: str, lido: _Lido
) -> _Lido:
    """Segue o link da página do tema; página não reconhecida vai para ``_falhas``."""
    url = lido.tema.endereco_do_andamento
    if url is None:
        return lido
    try:
        resposta = cliente.obter(url)
    except AcessoBloqueado:
        raise
    except AcessoProibido as erro:
        raise stf_andamento.FonteInvalida(f"o robots.txt proíbe {erro}") from erro
    if resposta.status_code == 404:
        raise stf_andamento.FonteInvalida(f"tema {lido.tema.numero}: {url} não existe (404)")
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url}: HTTP {resposta.status_code}")
    try:
        andamento = stf_andamento.ler_andamento(resposta.text, lido.tema.numero)
    except stf_andamento.FonteInvalida as erro:
        guardar_falha(pasta, FONTE_ID, resposta, str(erro))
        raise
    captura = guardar(conexao, pasta, FONTE_ID, url, resposta, exec_id)
    conexao.commit()
    return replace(lido, andamento=andamento, captura_do_andamento=captura.id)


def _gravar_tese(
    conexao: sqlite3.Connection,
    pasta: Path,
    enunciado: registro.Enunciado,
    lido: _Lido,
    campos: dict[str, Any],
    exec_id: str,
) -> registro.ResultadoRegistro:
    """Tese da página de andamento, com a origem dela.

    Enquanto o STF mostra a repercussão geral "Em definição", vale a situação que já estava no
    banco: a página ainda não diz se ela foi reconhecida.
    """
    assert lido.andamento is not None and lido.andamento.tese is not None
    assert lido.captura_do_andamento is not None
    definida = "há repercussão geral" in lido.tema.campos.get("Repercussão geral:", "").casefold()
    situacao = lido.tema.situacao
    if not definida:
        situacao = registro.ultima_situacao(conexao, enunciado.external_id) or situacao
    resultado = registro.registrar_versao(
        conexao,
        pasta,
        enunciado,
        lido.andamento.tese,
        "TESE",
        {
            **campos,
            "questao": lido.tema.descricao,
            "andamentos": lido.andamento.andamentos,
            "url_pagina": lido.tema.endereco_do_andamento,
        },
        lido.captura_do_andamento,
        exec_id,
        situacao=situacao,
    )
    if definida and registro.reconverter_situacao(conexao, enunciado.external_id, exec_id):
        resultado.mudanca_situacao = True
    return resultado


def _so_a_situacao(
    conexao: sqlite3.Connection,
    enunciado: registro.Enunciado,
    lido: _Lido,
    campos: dict[str, Any],
    situacao: str,
    exec_id: str,
) -> registro.ResultadoRegistro:
    """O banco já tem a tese: a questão não entra, e a situação só se a página a contradiz."""
    ext = enunciado.external_id
    (guardados,) = conexao.execute(
        "SELECT campos_fonte_json FROM versao_enunciado WHERE external_id = ?"
        " ORDER BY id DESC LIMIT 1",
        (ext,),
    ).fetchone()
    agora = estado_da_rg(situacao, campos)
    if agora in (None, estado_da_rg(registro.ultima_situacao(conexao, ext), json.loads(guardados))):
        registro.anotar_presenca(exec_id, ext)
        return registro.ResultadoRegistro()
    return registro.registrar_sem_texto(conexao, enunciado, lido.captura_id, exec_id, situacao)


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
    teses = _fontes_das_teses(conexao)
    da_lista = {n for n, f in teses.items() if f != FONTE_ID and not registro.e_reserva(f)}
    enderecos = {n: URL_TEMA.format(numero=n) for n in saltos if n not in da_lista}
    novos = [n for n in enderecos if n not in no_banco]
    conhecidos = {n: url for n, url in enderecos.items() if n in no_banco}
    grupo = len(conhecidos) if completo else GRUPO
    a_ler = novos + escolher_rodizio(conhecidos, ultimas_leituras(conexao, FONTE_ID), grupo)
    parou: int | None = None
    try:
        lidos: list[_Lido] = []
        for numero in a_ler:
            salto_id, url = saltos[numero], enderecos[numero]
            try:
                resposta = _obter(cliente, url)
                captura = guardar(conexao, pasta_dados, FONTE_ID, url, resposta, exec_id)
                conexao.commit()
                lidos.append(_Lido(ler_tema(resposta.text, numero), salto_id, captura.id, url))
                if lidos[-1].tema.julgado and teses.get(numero) != FONTE_ID:
                    lidos[-1] = _com_o_andamento(conexao, pasta_dados, cliente, exec_id, lidos[-1])
            except TetoDeAcessos as erro:
                parou = numero
                log.warning("%s: parou antes do tema %d: %s", FONTE_ID, numero, erro)
                break
            except (FonteInvalida, stf_andamento.FonteInvalida) as erro:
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
            {f"campo:{c}" for lido in lidos for c in lido.tema.campos}
            | _rotulos_conhecidos(conexao, set(enderecos)),
            len(saltos),
        )
        if parou is not None:
            contagens["parou_no_teto"] = 1
            execucao.ponto(conexao, exec_id, MODULO, FONTE_ID, dict(contagens), f"tema {parou}")
        vistos = {lido.tema.numero for lido in lidos} | set(faltas)
        for numero in sorted(set(saltos) & no_banco - vistos):
            registro.anotar_presenca(exec_id, formar(TRIBUNAL, ESPECIE, str(numero)), visto=False)
            contagens["fora_do_grupo"] += 1
        for lido in lidos:
            tema, captura_id = lido.tema, lido.captura_id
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
                "url_tema": lido.url,
                "metodo_texto": METODO_TEXTO,
            }
            if lido.andamento is not None and lido.andamento.tese is not None:
                contagens["teses_no_andamento"] += 1
                resultado = _gravar_tese(conexao, pasta_dados, enunciado, lido, campos, exec_id)
            elif numero in teses:
                resultado = _so_a_situacao(conexao, enunciado, lido, campos, situacao, exec_id)
            elif tema.descricao:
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
            if _ligar(conexao, external_id, numero, lido.salto_id, exec_id, captura_id):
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
