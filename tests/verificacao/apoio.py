"""Banco, páginas e documentos inventados, usados pelos testes da verificação."""

import json
import sqlite3
from pathlib import Path
from typing import Any

import httpx

from claw_precedentes import cli, execucao, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.verificacao.paginas import Item, Pagina, ler_noticia
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf

EXEMPLOS = Path(__file__).parents[1] / "fixtures" / "verificacao"
URL = "https://conjur.com.br/2026-out-14/stf-define-regra-sobre-barcos-tema-9-001/"
TESE = (
    "1. É inconstitucional a cobrança de taxa sobre barco de papel."
    " 2. A isenção alcança a dobradura feita em casa."
)
QUESTAO = "Saber se a taxa municipal alcança barcos de papel dobrados em casa."
CAMPOS: dict[str, Any] = {"campos": {"Leading Case:": "RE 9900001", "Ministro:": "MIN. FULANA"}}
ACORDAO = [
    "SUPREMO TRIBUNAL FEDERAL",
    "RECURSO EXTRAORDINÁRIO 9.900.001",
    "RELATORA: MIN. FULANA",
    "ACÓRDÃO",
    "Vistos, relatados e discutidos estes autos, acordam os Ministros em dar provimento",
    "ao recurso e fixar a tese: “1. É inconstitucional a cobrança de taxa sobre barco",
    "de papel. 2. A isenção alcança a dobradura feita em casa.”",
    "Brasília, 14 de outubro de 2026.",
]


def item(url: str = URL, titulo: str = "") -> Item:
    return Item("verificacao-conjur", url, titulo, "2026-10-14")


def pagina(nome: str) -> Pagina:
    return ler_noticia((EXEMPLOS / nome).read_text(encoding="utf-8"), item(), URL)


def resposta_da_ia(**campos: Any) -> str:
    base = {
        "tribunal": "STF",
        "tipo": "tema",
        "numero": "9001",
        "processo": "RE 9.900.001",
        "data_julgamento": "14/10/2026",
        "julgado": True,
        "tese": TESE,
    }
    return json.dumps({"precedentes": [base | campos]}, ensure_ascii=False)


def criar_banco(pasta: Path) -> tuple[sqlite3.Connection, str]:
    caminho = pasta / cli.NOME_BANCO
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    return conexao, execucao.iniciar(conexao, "coleta", "fonte-teste")


def por_enunciado(
    conexao: sqlite3.Connection,
    pasta: Path,
    exec_id: str,
    texto: str = QUESTAO,
    tipo: str = "QUESTAO",
    situacao: str | None = "Mérito julgado",
    fonte_id: str = "fonte-teste",
    campos: dict[str, Any] | None = None,
    url: str = "https://exemplo.invalid/tema",
) -> registro.ResultadoRegistro:
    """Põe o Tema 9001 do STF no banco, como a coleta poria."""
    pedido = httpx.Request("GET", url)
    resposta = httpx.Response(200, text=texto, request=pedido)
    captura = guardar(conexao, pasta, fonte_id, str(pedido.url), resposta, exec_id)
    enunciado = registro.Enunciado("STF:TEMA_RG:9001", "STF", "TEMA_RG", None, "9001", fonte_id)
    resultado = registro.registrar_versao(
        conexao, pasta, enunciado, texto, tipo, campos or CAMPOS, captura.id, exec_id, situacao
    )
    conexao.commit()
    return resultado


def boletim_pdf() -> bytes:
    """Boletim com um tema do STF e um do STJ, no formato de 2026."""
    return gerar_pdf(
        [
            [
                "SUMÁRIO",
                "Supremo Tribunal Federal – Repercussão Geral",
                "Tema 9001 – Merito julgado (RE 9900001)..........................2",
                "Superior Tribunal de Justiça – Recursos Repetitivos",
                "Tema 9002 – Afetado (REsp 8800002/XX)..........................2",
            ],
            [
                "Tema: 9001",
                "Merito julgado | 14.10.2026",
                "Questão submetida a julgamento: taxa sobre barco de papel.",
                "Tese firmada: E inconstitucional a cobranca de taxa sobre barco de papel.",
                "SUPERIOR TRIBUNAL DE JUSTIÇA – RECURSOS REPETITIVOS",
                "Tema: 9002",
                "Afetado | 15.10.2026",
                "Questão submetida a julgamento: taxa sobre pipa.",
            ],
        ]
    )
