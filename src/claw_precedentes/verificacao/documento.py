"""Documento oficial achado pela notícia: o que ele precisa ter para a tese dele ser usada.

Só acórdão completo, com tribunal, processo, relator e data coerentes com o banco, fornece tese.
Voto, minuta, boletim e documento com dado faltando ficam guardados, sem uso, em "a conferir".
Processo em segredo de justiça não é guardado.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from claw_precedentes import registro
from claw_precedentes.banco.conexao import agora_utc, mais_recente
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.extracao_pdf import PdfSemTexto, textos_das_paginas
from claw_precedentes.verificacao.comparacao import NoBanco
from claw_precedentes.verificacao.extracao import SINAL, Lido, copiar, palavras, processos
from claw_precedentes.verificacao.paginas import data_iso, sem_acento

USAVEL = "USÁVEL"
A_CONFERIR = "A CONFERIR"
SEGREDO = "SEGREDO DE JUSTIÇA"
MARCA = "autenticação não conferida"
_LINK = re.compile(r"(?i)\.pdf(?:$|[?#])|downloadpeca")
_TRIBUNAIS = {
    "STF": "supremo tribunal federal",
    "STJ": "superior tribunal de justica",
    "TST": "tribunal superior do trabalho",
}
_RELATOR = ("Ministro:", "Relator(a)", "relator", "Relator (a)")


@dataclass(frozen=True)
class Exame:
    """O que o documento vale; ``tese`` é o pedaço dele, só quando é usável."""

    veredito: str
    motivo: str
    tese: str = ""


def links_de_documento(links: tuple[tuple[str, str], ...]) -> list[str]:
    """Endereços de PDF da página, sem repetição, os do tribunal primeiro."""
    pdfs = dict.fromkeys(url for url, _ in links if _LINK.search(url))
    return sorted(pdfs, key=lambda url: not (urlsplit(url).hostname or "").endswith(".jus.br"))


def _relator(banco: NoBanco, campos: dict[str, object]) -> str:
    aninhados = campos.get("campos")
    fontes = [campos, aninhados if isinstance(aninhados, dict) else {}]
    valor = next((str(f[c]) for f in fontes for c in _RELATOR if f.get(c)), "")
    return re.sub(r"^(min(istr[oa])?\.?|des\.?)\s+", "", sem_acento(valor)).strip()


def examinar(texto: str, lido: Lido, banco: NoBanco) -> Exame:
    """Confere o documento contra o banco e procura nele a tese que a notícia citou."""
    simples = sem_acento(texto)
    if re.search(r"segredo de justica|tramita em sigilo", simples):
        return Exame(SEGREDO, "processo em segredo de justiça")
    if not re.search(r"\bacordam\b", simples) or "acordao" not in simples:
        return Exame(A_CONFERIR, "não é o acórdão completo (voto, minuta, boletim ou extrato)")
    faltam = []
    nome = _TRIBUNAIS.get(lido.tribunal)
    if nome is None or nome not in " ".join(simples.split()):
        faltam.append("tribunal")
    if not processos(texto) & (banco.processos or processos(lido.processo)):
        faltam.append("processo")
    relator = _relator(banco, banco.campos)
    if not relator or relator not in " ".join(simples.split()):
        faltam.append("relator")
    datas = {data_iso(m[0]) for m in re.finditer(r"\d{1,2}[/.]\d{1,2}[/.]\d{4}", texto)}
    datas |= {data_iso(m[0]) for m in re.finditer(r"\d{1,2}º? de \w+ de \d{4}", texto)}
    esperadas = {*banco.datas.values(), data_iso(lido.data_julgamento)} - {None}
    if not datas & esperadas:
        faltam.append("data")
    if faltam:
        return Exame(A_CONFERIR, "faltando ou diferente do banco: " + ", ".join(faltam))
    copia = copiar(lido.tese, texto) if lido.tese else None
    if copia is None:
        return Exame(A_CONFERIR, "a tese citada na notícia não está no documento")
    tese = " ".join(copia[0].split())
    if any(SINAL in p for p, _, _ in palavras(tese)):
        return Exame(A_CONFERIR, "o PDF troca letras por sinais")
    return Exame(USAVEL, "acórdão completo e coerente com o banco", tese)


def _registrar_fonte(conexao: sqlite3.Connection, tribunal: str, veiculo: str, url: str) -> str:
    """Fonte com nome que diz de onde o arquivo veio, nunca só o tribunal."""
    dominio = urlsplit(url).hostname or ""
    apelido = re.sub(r"[^a-z0-9]+", "-", sem_acento(veiculo)).strip("-")
    do_tribunal = dominio.endswith(f"{tribunal.lower()}.jus.br")
    fonte_id = (
        f"{registro.PREFIXO_COPIA}{tribunal.lower()}-{'tribunal' if do_tribunal else apelido}"
    )
    if mais_recente(conexao, "fonte", "fonte_id", fonte_id) is None:
        descricao = f"Acórdão do {tribunal}, " + (
            "no site do tribunal" if do_tribunal else f"cópia no {veiculo}"
        )
        conexao.execute(
            "INSERT INTO fonte (criado_em, ferramenta, fonte_id, court_name, descricao,"
            " solucao_tecnica, enderecos_json, regras_acesso_json)"
            " VALUES (?, 'verificacao.documento', ?, ?, ?, 'PDF', '{}', '{\"robots_txt\": true}')",
            (agora_utc(), fonte_id, tribunal, descricao),
        )
    return fonte_id


def tratar(
    conexao: sqlite3.Connection,
    pasta: Path,
    resposta: httpx.Response,
    url: str,
    pagina: tuple[str, str],
    lido: Lido,
    banco: NoBanco,
    exec_id: str,
) -> Exame:
    """Examina o PDF, guarda-o (salvo segredo de justiça) e grava a tese se for usável.

    ``pagina`` é o veículo e o endereço da notícia que trouxe o documento.
    """
    veiculo, url_noticia = pagina
    try:
        exame = examinar("\n".join(textos_das_paginas(resposta.content)), lido, banco)
    except (PdfSemTexto, ValueError) as erro:
        exame = Exame(A_CONFERIR, f"PDF incompleto ou sem texto: {erro}")
    except Exception as erro:  # o pypdf levanta tipos variados para arquivo cortado
        exame = Exame(A_CONFERIR, f"PDF que não abre: {type(erro).__name__}")
    if exame.veredito == SEGREDO:
        return exame
    fonte_id = _registrar_fonte(conexao, lido.tribunal, veiculo, url)
    captura = guardar(conexao, pasta, fonte_id, url, resposta, exec_id)
    if exame.veredito == USAVEL and not banco.tem_tese:
        numero = banco.external_id.rsplit(":", 1)[1]
        registro.registrar_versao(
            conexao,
            pasta,
            registro.Enunciado(
                banco.external_id, lido.tribunal, banco.especie, None, numero, fonte_id
            ),
            exame.tese,
            "TESE",
            {
                **{c: v for c, v in banco.campos.items() if c in ("campos", "titulo")},
                "autenticacao": MARCA,
                "metodo_texto": "pdf_pypdf_v1",
                "noticia": url_noticia,
                "url_pagina": url,
            },
            captura.id,
            exec_id,
            situacao=banco.situacao,
        )
        registro.reconverter_situacao(conexao, banco.external_id, exec_id)
    return exame
