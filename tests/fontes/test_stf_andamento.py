"""Página de andamento do STF (brief 045): leitura e convivência com a questão. Dados inventados."""

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from claw_precedentes import config as modulo_config
from claw_precedentes import exportacao, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import PASTA_FALHAS, guardar
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.config import Config
from claw_precedentes.fontes import stf_andamento
from claw_precedentes.fontes import stf_temas_sem_tese as fonte

PASTA = Path(__file__).parents[1] / "fixtures" / "stf"
ANDAMENTO = (PASTA / "andamento.html").read_text(encoding="utf-8")
TESE = "É inventada a tese do tema, nos termos do art. 1º.\nII - O segundo item também."
JULGADO = "Trânsito em Julgado - 14/03/2026"
HA = "Há repercussão geral com reafirmação de JurisprudênciaEm definição"


def test_tese_descricao_e_andamentos() -> None:
    lido = stf_andamento.ler_andamento(ANDAMENTO, 7)
    assert lido.tese == TESE
    assert lido.descricao == "Recurso inventado em que se discute o tema."
    assert lido.andamentos == [
        {"data": "16/02/2026", "texto": "Julgado mérito de tema com repercussão geral"},
        {"data": "06/03/2026", "texto": "Publicado acórdão de mérito"},
    ]


@pytest.mark.parametrize(
    "bloco",
    [
        "<p><strong>Tese:</strong> Tese única.</p>",
        "<p>Tese: Tese única.</p>",
        "<table><tr><td>Tese:</td><td>Tese única.</td></tr></table>",
        '<div class="campo">Tese:</div><p>Tese única.</p><div class="campo">Relator:</div><p>X</p>',
        "<div><b>Tese:</b><br>Tese única.<br></div>",
    ],
)
def test_formas_de_mostrar_a_tese(bloco: str) -> None:
    assert stf_andamento.ler_andamento(f"<h1>Tema 7</h1>{bloco}", 7).tese == "Tese única."


@pytest.mark.parametrize(
    "bloco",
    [
        "<p>Descrição: só a questão.</p>",
        "<p><b>Tese:</b> -</p>",
        "<div>Tese:</div><div>Nota:</div>",
    ],
)
def test_pagina_sem_tese(bloco: str) -> None:
    assert stf_andamento.ler_andamento(f"<h1>Tema 7</h1>{bloco}", 7).tese is None


@pytest.mark.parametrize(
    "pagina",
    [
        "<h1>Tema 70</h1><p>Tese: X.</p>",  # outro tema
        "<h1>Tema 7</h1><p>Tese: Uma.</p><p>Tese: Outra.</p>",
        "<h1>Tema 7</h1><div>Tese:</div><p>Um bloco.</p><p>Outro bloco.</p>",
        "<h1>Tema 7</h1><p>Segue a tese: X.</p>",  # rótulo fora do começo do bloco
        f"<h1>Tema 7</h1><p>Tese: {'x' * 20_001}</p>",
    ],
)
def test_estrutura_desconhecida(pagina: str) -> None:
    with pytest.raises(stf_andamento.FonteInvalida):
        stf_andamento.ler_andamento(pagina, 7)


class Site:
    """Páginas do tema 7: a do tema (``tema.asp``) e a de andamento."""

    def __init__(self) -> None:
        self.situacao, self.rg = JULGADO, HA
        self.andamento = ANDAMENTO
        self.robots = "User-agent: *\nDisallow: /processos"
        self.pedidos: list[str] = []

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido.url.path)
        if pedido.url.path == "/robots.txt":
            return httpx.Response(200, text=self.robots)
        if pedido.url.path.endswith("verAndamentoProcesso.asp"):
            assert pedido.url.params["numeroTema"] == "7"
            return httpx.Response(200, html=self.andamento)
        link = (
            '"verAndamentoProcesso.asp?incidente=1&numeroProcesso=2&classeProcesso=RE&numeroTema=7"'
        )
        return httpx.Response(
            200,
            html=f'<div class="tema-numero"><a href={link}>7</a></div>'
            f'<div class="tema-titulo-link"><a href={link}>Título.</a></div>'
            '<div class="tema-descricao"><p>Descrição: Questão longa.</p></div>'
            f'<div class="tema-campo">Repercussão geral:</div><p>{self.rg}</p>'
            f'<div class="tema-campo">Situação:</div><p>{self.situacao}</p>',
        )


Ambiente = tuple[sqlite3.Connection, Path, Site, ClienteHttp]


@pytest.fixture
def ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Ambiente]:
    monkeypatch.setattr(modulo_config, "INTERVALO_MINIMO", {})
    migracao = abrir_para_migracao(tmp_path / "banco.db")
    aplicar(migracao)
    migracao.close()
    conexao = abrir(tmp_path / "banco.db")
    site = Site()
    cliente = ClienteHttp(
        Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO"),
        transporte=httpx.MockTransport(site.responder),
        dormir=lambda _: None,
    )
    monkeypatch.setattr(fonte, "numeros_sem_tese", lambda _: [(7, 7)])
    yield conexao, tmp_path, site, cliente
    cliente.fechar()
    conexao.close()


def _linha(ambiente: Ambiente) -> dict[str, Any]:
    (linha,) = exportacao.linhas_canonicas(ambiente[0], ambiente[1])
    return linha


def _coletar(ambiente: Ambiente) -> dict[str, Any]:
    conexao, pasta, site, cliente = ambiente
    site.pedidos.clear()
    contagens: dict[str, Any] = fonte.coletar(conexao, pasta, cliente)["contagens"]
    return contagens


def _tese_do_pangea(ambiente: Ambiente, texto: str = TESE) -> None:
    """O tema já tem a tese trazida pela fonte de reserva, com a situação dela."""
    conexao, pasta, _, _ = ambiente
    pedido = httpx.Request("POST", "https://exemplo.invalid/bnp")
    captura = guardar(
        conexao,
        pasta,
        "pangea-bnp-stf-rg",
        str(pedido.url),
        httpx.Response(200, content=b"x", request=pedido),
        "e1",
    )
    registro.registrar_versao(
        conexao,
        pasta,
        registro.Enunciado("STF:TEMA_RG:7", "STF", "TEMA_RG", None, "7", "pangea-bnp-stf-rg"),
        texto,
        "TESE",
        {"campos": {"Repercussão geral:": "Há repercussão geral"}},
        captura.id,
        "e1",
        situacao="Há repercussão geral. Leading case: transitado em julgado",
    )
    conexao.commit()


def test_tema_julgado_ganha_a_tese_do_stf(ambiente: Ambiente) -> None:
    _, _, site, _ = ambiente
    site.situacao = "Acórdão de Repercussão Geral publicado - Publicado em: 01/01/2026"
    assert "teses_no_andamento" not in _coletar(ambiente)
    assert not any("verAndamento" in p for p in site.pedidos)  # tema não julgado: não segue o link
    assert _linha(ambiente)["texto_tipo"] == "QUESTAO"
    site.situacao = JULGADO
    contagens = _coletar(ambiente)
    assert (contagens["teses_no_andamento"], contagens["versoes_novas"]) == (1, 1)
    linha = _linha(ambiente)
    assert (linha["texto"], linha["texto_tipo"]) == (TESE, "TESE")
    assert linha["conta_como_vinculante"] is True
    assert linha["origem"]["sitio"] == "portal.stf.jus.br"
    assert "verAndamentoProcesso.asp" in linha["origem"]["url_pagina"]
    assert [v["texto_tipo"] for v in linha["versoes"]] == ["QUESTAO", "TESE"]


def test_tema_ja_julgado_no_banco_so_com_a_questao(ambiente: Ambiente) -> None:
    """O caso do Tema 1444: mesma situação literal de antes, sem conversão na tabela antiga."""
    site = ambiente[2]
    pagina, site.andamento = site.andamento, "<h1>Tema 7</h1>"
    _coletar(ambiente)
    assert _linha(ambiente)["conta_como_vinculante"] is False
    site.andamento = pagina
    _coletar(ambiente)
    assert _linha(ambiente)["conta_como_vinculante"] is True


def test_negada_continua_sem_contar(ambiente: Ambiente) -> None:
    ambiente[2].rg = "Não há repercussão geral (questão infraconstitucional)"
    _coletar(ambiente)
    linha = _linha(ambiente)
    assert linha["texto_tipo"] == "TESE" and linha["conta_como_vinculante"] is False
    assert linha["situacao"]["rotulo"] == "Repercussão geral negada"


def test_tese_do_stf_vale_mais_que_a_da_reserva_mesmo_igual(ambiente: Ambiente) -> None:
    conexao = ambiente[0]
    _tese_do_pangea(ambiente)
    assert _linha(ambiente)["origem"]["fonte_id"] == "pangea-bnp-stf-rg"
    _coletar(ambiente)
    linha = _linha(ambiente)
    assert linha["origem"]["fonte_id"] == fonte.FONTE_ID
    assert len(linha["versoes"]) == 2 and linha["conta_como_vinculante"] is True
    # a tese já é do STF: a página de andamento não é lida de novo, e nada mais muda
    antes = conexao.execute("SELECT COUNT(*) FROM evento").fetchone()
    _coletar(ambiente)
    assert not any("verAndamento" in p for p in ambiente[2].pedidos)
    assert conexao.execute("SELECT COUNT(*) FROM evento").fetchone() == antes


def test_questao_nunca_entra_por_cima_da_tese(ambiente: Ambiente) -> None:
    site = ambiente[2]
    site.andamento = "<h1>Tema 7</h1><p>Descrição: sem tese.</p>"
    _tese_do_pangea(ambiente)
    antes = _linha(ambiente)
    contagens = _coletar(ambiente)
    assert contagens["versoes_novas"] == contagens["mudancas_situacao"] == 0
    linha = _linha(ambiente)
    assert (linha["texto"], linha["situacao"]) == (antes["texto"], antes["situacao"])
    # situação do STF que contradiz a guardada vale, sem tocar no texto
    site.situacao = "Cancelado"
    _coletar(ambiente)
    linha = _linha(ambiente)
    assert linha["texto"] == TESE and linha["conta_como_vinculante"] is False


def test_repercussao_em_definicao_mantem_a_situacao_do_banco(ambiente: Ambiente) -> None:
    """O caso do Tema 392: julgado, mas a página ainda diz "Em definição"."""
    ambiente[2].rg = "Em definição"
    _tese_do_pangea(ambiente)
    _coletar(ambiente)
    linha = _linha(ambiente)
    assert linha["origem"]["fonte_id"] == fonte.FONTE_ID
    assert linha["situacao"]["literal"].startswith("Há repercussão geral. Leading case")
    assert linha["conta_como_vinculante"] is True


@pytest.mark.parametrize("motivo", ["estrutura", "robots"])
def test_andamento_ilegivel_nao_grava_tese_nem_para_a_fonte(
    ambiente: Ambiente, motivo: str
) -> None:
    conexao, pasta, site, _ = ambiente
    if motivo == "robots":
        site.robots = "User-agent: *\nDisallow: /jurisprudenciaRepercussao/verAndamento"
    else:
        site.andamento = "<h1>Tema 7</h1><p>Tese: Uma.</p><p>Tese: Outra.</p>"
    contagens = _coletar(ambiente)
    assert contagens["itens_com_erro"] == contagens["eventos_erro_novos"] == 1
    assert _linha(ambiente)["texto_tipo"] == "QUESTAO"
    fichas = list((pasta / PASTA_FALHAS / fonte.FONTE_ID).glob("*.ficha.json"))
    assert len(fichas) == (1 if motivo == "estrutura" else 0)
    if fichas:
        assert "textos diferentes" in json.loads(fichas[0].read_text("utf-8"))["erro"]
    assert _coletar(ambiente)["itens_com_erro"] == 1
    (erros,) = conexao.execute(
        "SELECT COUNT(*) FROM evento WHERE tipo_evento = 'QUEBRA_COLETA'"
    ).fetchone()
    assert erros == 1
