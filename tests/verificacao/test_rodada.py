"""A rodada inteira, sem rede e sem IA de verdade."""

import json
from collections.abc import Iterator
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from claw_precedentes import execucao
from claw_precedentes.coleta.http import ClienteHttp
from claw_precedentes.comum.llm.falso import ProvedorFalso
from claw_precedentes.config import Config
from claw_precedentes.ia.porteiro_cliente import SemVez
from claw_precedentes.registro import gravar_evento
from claw_precedentes.verificacao import analise, rodada, suspeitas
from claw_precedentes.verificacao.comparacao import NoBanco
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf
from tests.verificacao.apoio import (
    ACORDAO,
    EXEMPLOS,
    TESE,
    URL,
    boletim_pdf,
    criar_banco,
    por_enunciado,
    resposta_da_ia,
)

MIGALHAS = "https://www.migalhas.com.br/quentes/1/tst-fixa-tese"
BOLETIM = "https://www.tjba.jus.br/nugep/2026/Informativo-15-NUGEPNAC-2026.pdf"
FEED = "https://www.tst.jus.br/rss"


class _Vez:
    def deve_devolver(self) -> bool:
        return False


def _rotas(noticia: str) -> dict[str, httpx.Response]:
    url = "<url><loc>{}</loc><lastmod>2026-10-14</lastmod></url>"
    html = {"content-type": "text/html; charset=utf-8"}
    return {
        "https://conjur.com.br/sitemap_index.xml": httpx.Response(
            200, text="<loc>https://conjur.com.br/post-sitemap2.xml</loc>"
        ),
        "https://conjur.com.br/post-sitemap2.xml": httpx.Response(200, text=url.format(URL)),
        URL: httpx.Response(200, content=(EXEMPLOS / noticia).read_bytes(), headers=html),
        "https://conjur.com.br/arquivos/acordao.pdf": httpx.Response(
            200, content=gerar_pdf([ACORDAO[:3]])
        ),
        "https://www.migalhas.com.br/news-sitemap.xml": httpx.Response(
            403, headers={"cf-mitigated": "challenge"}
        ),
        FEED: httpx.Response(200, text="<item><title>Posse</title><link>x</link></item>"),
        "https://www.tjba.jus.br/nugep/informativos/": httpx.Response(
            200, text=f'<a href="{BOLETIM}">15</a>'
        ),
        BOLETIM: httpx.Response(200, content=boletim_pdf()),
    }


class _Cenario:
    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self.conexao, self.exec_id = criar_banco(pasta)
        self.pedidos: list[str] = []

    def rodar(
        self,
        noticia: str,
        respostas: list[str],
        pedir_vez: Any = lambda: nullcontext(_Vez()),
        opcoes: rodada.Opcoes | None = None,
    ) -> rodada.Resumo:
        rotas = _rotas(noticia)

        def responder(pedido: httpx.Request) -> httpx.Response:
            self.pedidos.append(str(pedido.url))
            return rotas.get(str(pedido.url), httpx.Response(404))

        cliente = ClienteHttp(
            Config(self.pasta, "robo@exemplo.invalid", 0, 0, 1, "INFO"),
            transporte=httpx.MockTransport(responder),
            dormir=lambda _: None,
        )
        exec_id = execucao.iniciar(self.conexao, "verificacao", "acervo")
        provedor = ProvedorFalso(respostas)
        return rodada.verificar(
            self.conexao, self.pasta, cliente, provedor, exec_id, pedir_vez, opcoes
        )

    def eventos(self) -> list[tuple[str, dict[str, Any]]]:
        return [
            (r["tipo_evento"], json.loads(r["dados_json"]))
            for r in self.conexao.execute(
                "SELECT tipo_evento, dados_json FROM evento"
                " WHERE json_extract(dados_json, '$.modulo') = 'verificacao' ORDER BY id"
            )
        ]

    def fotografia(self) -> dict[str, list[tuple[Any, ...]]]:
        tabelas = ("enunciado", "versao_enunciado", "evento", "captura", "salto_numeracao")
        return {
            t: [tuple(r) for r in self.conexao.execute(f"SELECT * FROM {t} ORDER BY id")]
            for t in tabelas
        }


@pytest.fixture
def cenario(tmp_path: Path) -> Iterator[_Cenario]:
    novo = _Cenario(tmp_path)
    yield novo
    novo.conexao.close()


def test_lacuna_fica_registrada_sem_guardar_a_pagina(cenario: _Cenario) -> None:
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id)
    antes = cenario.fotografia()
    resumo = cenario.rodar("noticia_com_tese.html", [resposta_da_ia()])
    assert resumo.resultados == {"LACUNA": 2, "NÃO SERVE": 1}
    assert "verificacao-migalhas" in resumo.sites_pulados
    noticia = next(d for t, d in cenario.eventos() if d["url"] == URL)
    assert noticia["campos"]["tese"] == TESE
    assert noticia["veiculo"] == "Conjur" and noticia["sha256_pagina"].startswith("sha256:")
    assert noticia["documentos"][0]["veredito"] == "A CONFERIR"
    depois = cenario.fotografia()
    for tabela, linhas in antes.items():
        assert depois[tabela][: len(linhas)] == linhas
    assert depois["versao_enunciado"] == antes["versao_enunciado"]
    guardados = [p.read_bytes() for p in cenario.pasta.rglob("*") if p.is_file()]
    assert not any(b"Clique" in g for g in guardados)


def test_segunda_rodada_nao_grava_nem_reabre(cenario: _Cenario) -> None:
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id)
    cenario.rodar("noticia_com_tese.html", [resposta_da_ia()])
    antes = cenario.fotografia()
    cenario.pedidos.clear()
    resumo = cenario.rodar("noticia_com_tese.html", [])
    assert cenario.fotografia() == antes
    assert resumo.contagens["paginas_abertas"] == 0
    assert URL not in cenario.pedidos and BOLETIM not in cenario.pedidos


def test_lacuna_fechada_pela_coleta_e_recomparada_sem_acesso(cenario: _Cenario) -> None:
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id)
    cenario.rodar("noticia_com_tese.html", [resposta_da_ia()])
    situacao = rodada.situacao_das_conferencias(cenario.conexao)
    assert list(situacao["lacunas_abertas"]) == ["STF:TEMA_RG:9001"]
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id, TESE, "TESE")
    cenario.rodar("noticia_com_tese.html", [])
    situacao = rodada.situacao_das_conferencias(cenario.conexao)
    assert situacao["lacunas_abertas"] == {}


def test_divergencia_vira_evento_e_nao_muda_o_texto(cenario: _Cenario) -> None:
    trocada = TESE.replace("taxa", "tarifa")
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id, trocada, "TESE")
    versoes = cenario.fotografia()["versao_enunciado"]
    cenario.rodar("noticia_com_tese.html", [resposta_da_ia()])
    divergencia = next(d for t, d in cenario.eventos() if t == "DIVERGENCIA" and d["url"] == URL)
    assert "taxa → tarifa" in divergencia["motivo"]
    assert divergencia["releitura_oficial"] == "não relida: FalhaDeAcesso"
    assert cenario.pedidos.count("https://exemplo.invalid/tema") == 1
    assert cenario.fotografia()["versao_enunciado"] == versoes


def test_pagina_sem_tese_confirma_ou_nao_serve(cenario: _Cenario) -> None:
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id, situacao="Afetado")
    resposta = resposta_da_ia(julgado=False, tese="", data_julgamento="")
    cenario.rodar("noticia_sem_tese.html", [resposta])
    noticia = next(d for t, d in cenario.eventos() if d["url"] == URL)
    assert noticia["resultado"] == "CONFIRMA"


def test_sem_a_vez_a_pagina_fica_para_a_proxima(cenario: _Cenario) -> None:
    def ocupado() -> Any:
        raise SemVez("ocupado", "modelo")

    resumo = cenario.rodar("noticia_com_tese.html", [], ocupado)
    assert resumo.sem_vez is not None
    assert resumo.contagens["paginas_para_a_proxima"] == 1
    assert not any(d["url"] == URL for _, d in cenario.eventos())


def test_a_ia_que_falha_nao_para_a_rodada(cenario: _Cenario) -> None:
    resumo = cenario.rodar("noticia_com_tese.html", ["isto não é JSON"])
    assert resumo.contagens["paginas_sem_leitura"] == 1


@pytest.mark.parametrize(
    ("oficial", "esperado"),
    [
        (f"{TESE}; 20/11/2026", rodada.DATAS_TAMBEM),
        (f"{TESE}; 21/11/2026", rodada.OFICIAL_CONFIRMA),
        ("outro texto; 20/11/2026", "o texto guardado não foi encontrado na página oficial"),
    ],
)
def test_releitura_oficial_confere_texto_e_datas(oficial: str, esperado: str) -> None:
    banco = NoBanco("x", "TEMA_RG", TESE, "TESE", None, frozenset(), {3: "2026-11-20"})
    assert rodada.conferir_no_oficial("".join(oficial.split()), banco) == esperado


def test_diferenca_so_da_pagina_nao_vira_alarme(cenario: _Cenario) -> None:
    casos = {
        "1": ("texto (página → banco): a → o", rodada.OFICIAL_CONFIRMA),
        "2": ("data de 'Afetação': página x, banco y", rodada.DATAS_TAMBEM),
        "3": ("data de 'Afetação': página x, banco y", rodada.OFICIAL_CONFIRMA),
        "4": ("situação: a página diz julgado", rodada.DATAS_TAMBEM),
    }
    for numero, (motivo, releitura) in casos.items():
        dados = {"modulo": "verificacao", "resultado": "DIVERGE", "motivo": motivo, "url": numero}
        dados |= {"releitura_oficial": releitura, "campos": {"numero": numero}}  # type: ignore[dict-item]
        gravar_evento(cenario.conexao, "DIVERGENCIA", dados, None, external_id=numero)
    situacao = rodada.situacao_das_conferencias(cenario.conexao)
    assert situacao["divergencias_so_da_pagina"] == ["1", "2"]
    assert list(situacao["divergencias"]) == ["3", "4"]


def _aviso(**negativas: str) -> str:
    perguntas = analise.PERGUNTAS
    return json.dumps(
        {c: {"resposta": c not in negativas, "trecho": negativas.get(c, "")} for c in perguntas}
    )


def test_o_tempo_que_sobra_analisa_o_acervo_uma_vez(cenario: _Cenario) -> None:
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id, TESE, "TESE")
    aviso = _aviso(completo="feita em casa.")
    resumo = cenario.rodar("noticia_com_tese.html", [resposta_da_ia(), aviso])
    assert resumo.contagens["textos_com_aviso"] == 1
    assert resumo.contagens["textos_a_analisar"] == 0
    situacao = rodada.situacao_das_conferencias(cenario.conexao)
    assert situacao["avisos_da_ia"] == {"STF:TEMA_RG:9001": "o texto parece cortado"}
    suspeita = suspeitas.montar(cenario.conexao, cenario.pasta, datetime.now(UTC))[0]
    assert suspeitas.AVISO_DA_IA in suspeita.motivos
    antes = cenario.fotografia()
    cenario.rodar("noticia_com_tese.html", [])
    assert cenario.fotografia() == antes


def test_analise_para_no_teto_de_minutos_e_some_com_texto_novo(cenario: _Cenario) -> None:
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id, TESE, "TESE")
    cenario.rodar(
        "noticia_com_tese.html", [resposta_da_ia()], opcoes=rodada.Opcoes(minutos_de_ia=0)
    )
    assert rodada.situacao_das_conferencias(cenario.conexao)["avisos_da_ia"] == {}
    cenario.rodar("noticia_com_tese.html", [resposta_da_ia(), _aviso(completo="feita em casa.")])
    assert rodada.situacao_das_conferencias(cenario.conexao)["avisos_da_ia"]
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id, TESE + " Fim.", "TESE")
    assert rodada.situacao_das_conferencias(cenario.conexao)["avisos_da_ia"] == {}


def test_documento_adiado_pelo_teto_volta_na_outra_rodada(cenario: _Cenario) -> None:
    por_enunciado(cenario.conexao, cenario.pasta, cenario.exec_id)
    apertado = rodada.Opcoes(teto_por_site=4)  # robots, duas listas e a notícia; o PDF não cabe
    cenario.rodar("noticia_com_tese.html", [resposta_da_ia()], opcoes=apertado)

    def ultimo() -> str:
        noticias = [d for _, d in cenario.eventos() if d["url"] == URL]
        return str(noticias[-1]["documentos"][0]["veredito"])

    assert ultimo() == rodada.PARA_A_PROXIMA
    cenario.rodar("noticia_com_tese.html", [resposta_da_ia()])
    assert ultimo() == "A CONFERIR"
    antes = cenario.fotografia()
    cenario.rodar("noticia_com_tese.html", [])
    assert cenario.fotografia() == antes
