"""Tribunais pela consulta pública do Pangea/BNP (brief 045), com dados inventados."""

import json
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from claw_precedentes import cli, exportacao, qualidade, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import (
    TETO_POR_RODADA,
    ClienteHttp,
    FalhaDeAcesso,
    Rodada,
    TetoDeAcessos,
)
from claw_precedentes.config import Config
from claw_precedentes.fontes import pangea_bnp
from claw_precedentes.fontes import pangea_bnp_tribunais as modulo
from claw_precedentes.vocabulario import ler_json

EXEMPLOS: list[dict[str, Any]] = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "pangea_bnp" / "tribunais.json").read_text("utf-8")
)
SITE = "pangeabnp.pdpj.jus.br"
TJGO = modulo.FONTES["pangea-bnp-tjgo"]
TRF1 = modulo.FONTES["pangea-bnp-trf1"]


class Servico:
    """Consulta pública inventada para vários órgãos e espécies."""

    def __init__(self) -> None:
        self.itens = [
            {"id": f"{i['orgao']}-{i['tipo']}-{i['nr']}", "ultimaAtualizacao": "15/10/2026", **i}
            for i in EXEMPLOS
        ]
        self.status = 200
        self.total_a_mais = 0
        self.buscas: list[dict[str, Any]] = []

    def item(self, tipo: str, numero: int) -> dict[str, Any]:
        return next(i for i in self.itens if (i["tipo"], i["nr"]) == (tipo, numero))

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        if pedido.url.path == "/robots.txt":
            return httpx.Response(200, text="<!DOCTYPE html><html>página</html>")
        assert "authorization" not in pedido.headers and "cookie" not in pedido.headers
        busca = json.loads(pedido.content)["filtro"]
        self.buscas.append(busca)
        if self.status != 200:
            return httpx.Response(self.status)
        achados = [
            i for i in self.itens if i["orgao"] in busca["orgaos"] and i["tipo"] in busca["tipos"]
        ]
        inicio = (busca["pagina"] - 1) * busca["tamanhoPagina"]
        return httpx.Response(
            200,
            json={
                "resultados": achados[inicio : inicio + busca["tamanhoPagina"]],
                "total": len(achados) + self.total_a_mais,
            },
        )


Ambiente = tuple[sqlite3.Connection, Path, Servico, ClienteHttp]


@pytest.fixture
def ambiente(tmp_path: Path) -> Iterator[Ambiente]:
    caminho = tmp_path / cli.NOME_BANCO
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    servico = Servico()
    cliente = ClienteHttp(
        Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO"),
        transporte=httpx.MockTransport(servico.responder),
        dormir=lambda _: None,
    )
    yield conexao, tmp_path, servico, cliente
    cliente.fechar()
    conexao.close()


def _linhas(conexao: sqlite3.Connection, pasta: Path) -> dict[str, dict[str, Any]]:
    return {i["external_id"]: i for i in exportacao.linhas_canonicas(conexao, pasta)}


def _total(conexao: sqlite3.Connection) -> tuple[int, ...]:
    tabelas = ("enunciado", "versao_enunciado", "evento")
    return tuple(conexao.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tabelas)


def test_uma_consulta_por_tribunal_e_segunda_leitura_sem_gravar(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    resumo = TJGO.coletar(conexao, pasta, cliente)
    (busca,) = servico.buscas
    assert (busca["orgaos"], busca["tipos"], busca["cancelados"]) == (
        ["TJGO"],
        ["SUM", "IAC"],
        True,
    )
    assert resumo["contagens"]["enunciados_novos"] == 11
    antes = _total(conexao)
    segunda = TJGO.coletar(conexao, pasta, cliente)["contagens"]
    assert _total(conexao) == antes
    assert segunda["versoes_novas"] == segunda["mudancas_situacao"] == 0


def test_o_que_entra_na_exportacao(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    TJGO.coletar(conexao, pasta, cliente)
    linhas = _linhas(conexao, pasta)
    sumula = linhas["TJGO:SUMULA:1"]
    assert (sumula["texto"], sumula["texto_tipo"]) == (
        "Verbete inventado um.\nSegunda linha.",
        "ENUNCIADO",
    )
    assert "Pangea/BNP" in sumula["origem"]["fonte_nome"]
    assert linhas["TJGO:SUMULA:5"]["situacao"]["rotulo"] == "Superado"
    tese = linhas["TJGO:IAC:1"]
    assert (tese["texto"], tese["texto_tipo"]) == ("Tese inventada um.", "TESE")
    assert tese["conta_como_vinculante"] is True
    assert linhas["TJGO:IAC:3"]["texto_tipo"] == "QUESTAO"
    assert [e for e, i in linhas.items() if i["conta_como_vinculante"]] == ["TJGO:IAC:1"]
    assert "TJGO:IAC:4" not in linhas  # registro de teste do serviço


def test_texto_com_problema_nao_e_gravado(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    servico.item("IAC", 1)["tese"] = "a" * 4000
    resumo = TJGO.coletar(conexao, pasta, cliente)
    assert resumo["a_conferir"] == {
        "TJGO:SUMULA:2": "caracteres estragados",
        "TJGO:SUMULA:6": "mesmo texto do número 7",
        "TJGO:SUMULA:7": "mesmo texto do número 6",
        "TJGO:IAC:1": "texto cortado pelo Pangea/BNP",
        "TJGO:IAC:2": "andamento no lugar da tese",
    }
    tipos = dict(conexao.execute("SELECT external_id, texto_tipo FROM versao_enunciado"))
    assert tipos["TJGO:IAC:1"] == tipos["TJGO:IAC:2"] == "QUESTAO"
    assert not {"TJGO:SUMULA:2", "TJGO:SUMULA:6", "TJGO:SUMULA:7", "TJGO:IAC:5"} & set(tipos)
    assert not any(i["conta_como_vinculante"] for i in _linhas(conexao, pasta).values())
    dados = qualidade.medir(conexao, pasta, "falso", [TJGO.FONTE_ID], datetime.now(UTC))
    assert dados["pangea_bnp_tribunais"] == resumo["a_conferir"]
    assert "Textos com problema no Pangea/BNP" in qualidade.texto(dados)


def test_situacao_fora_da_tabela_nao_e_convertida(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    resumo = TJGO.coletar(conexao, pasta, cliente)
    assert resumo["situacoes_desconhecidas"] == {"Situação inventada": 1}
    rotulo = _linhas(conexao, pasta)["TJGO:SUMULA:8"]["situacao"]["rotulo"]
    assert rotulo == "Situação não confirmada"


def test_salto_na_numeracao_das_sumulas(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    assert TJGO.coletar(conexao, pasta, cliente)["contagens"]["saltos_novos"] == 1


def test_oficial_nunca_e_trocado(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    resposta = httpx.Response(
        200, text="oficial", request=httpx.Request("GET", "https://x.invalid")
    )
    captura = guardar(conexao, pasta, "tjgo-sumulas", "https://x.invalid", resposta, "e")
    oficial = registro.Enunciado("TJGO:SUMULA:1", "TJGO", "SUMULA", None, "1", "tjgo-sumulas")
    registro.registrar_versao(
        conexao, pasta, oficial, "Texto oficial.", "ENUNCIADO", {}, captura.id, "e", "Vigente"
    )
    contagens = TJGO.coletar(conexao, pasta, cliente)["contagens"]
    assert contagens["ja_tem_fonte_oficial"] == 1
    assert _linhas(conexao, pasta)["TJGO:SUMULA:1"]["texto"] == "Texto oficial."


def test_questao_nao_entra_por_cima_da_tese(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    TJGO.coletar(conexao, pasta, cliente)
    servico.item("IAC", 1).pop("tese")
    assert TJGO.coletar(conexao, pasta, cliente)["contagens"]["versoes_novas"] == 0
    assert _linhas(conexao, pasta)["TJGO:IAC:1"]["texto_tipo"] == "TESE"


def test_total_diferente_ou_item_estranho_para(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    servico.total_a_mais = 1
    with pytest.raises(pangea_bnp.FonteInvalida, match="total declarado"):
        TJGO.coletar(conexao, pasta, cliente)
    servico.total_a_mais = 0
    servico.item("SUM", 1)["nr"] = None
    with pytest.raises(pangea_bnp.FonteInvalida, match="sem número"):
        TJGO.coletar(conexao, pasta, cliente)
    assert _total(conexao)[0] == 0


@pytest.mark.parametrize("status", [401, 403, 429])
def test_bloqueio_encerra_para_todos_na_rodada(ambiente: Ambiente, status: int) -> None:
    conexao, pasta, servico, cliente = ambiente
    servico.status = status
    with pytest.raises(FalhaDeAcesso):
        TJGO.coletar(conexao, pasta, cliente)
    feitas = len(servico.buscas)
    with pytest.raises((FalhaDeAcesso, RuntimeError)):
        TRF1.coletar(conexao, pasta, cliente)
    assert len(servico.buscas) == feitas


def test_teto_dos_tribunais_nao_conta_o_stf(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    do_stf = Rodada()
    cliente.rodada = modulo.rodada_dos_tribunais(do_stf)
    TRF1.coletar(conexao, pasta, cliente)
    assert do_stf.acessos[SITE] == 0
    assert do_stf.tetos[SITE] == TETO_POR_RODADA[SITE] == 120
    assert cliente.rodada.tetos == {SITE: 60}
    assert cliente.rodada.robots is do_stf.robots
    cliente.rodada.acessos[SITE] = 60
    with pytest.raises(TetoDeAcessos):
        TRF1.coletar(conexao, pasta, cliente)


def test_fontes_na_linha_de_comando_e_na_ordem() -> None:
    ordem = cli.ORDEM_TODAS
    inicio = ordem.index("pangea-bnp-stf-rg") + 1
    assert ordem[inicio : inicio + len(modulo.FONTES)] == tuple(modulo.FONTES)
    assert set(modulo.FONTES) <= set(cli.FONTES_STF)
    assert TRF1.orgao == "TRF01" and modulo.FONTES["pangea-bnp-trt13"].orgao == "TRT13"
    assert all("Pangea/BNP" in f.ajuda for f in modulo.FONTES.values())


def test_so_especies_aprovadas_e_nenhuma_fonte_antiga_muda() -> None:
    """IRDR ficou abaixo de 95% na medição; as fontes que já existiam seguem como eram."""
    assert {t for tipos in modulo.TRIBUNAIS.values() for t in tipos} == {"SUM", "IAC"}
    antigas = set(cli.FONTES_STF) - set(modulo.FONTES)
    assert not {f for f in antigas if registro.e_reserva(f)} - {"pangea-bnp-stf-rg"}
    corpo = pangea_bnp.filtro(1)["filtro"]
    assert (corpo["orgaos"], corpo["tipos"]) == (["STF"], ["RG"])
    familias = ler_json("conversao_situacao")["familias"]
    assert familias["TRT"].get("Não admitido", "fora") == "fora"
