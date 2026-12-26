"""STF com poucos acessos (brief 043): rodízio, teto, um robots.txt por rodada e presença."""

import json
import sqlite3
from collections import Counter
from collections.abc import Iterator
from functools import partial
from pathlib import Path

import httpx
import pytest

from claw_precedentes import cli, exportacao, registro
from claw_precedentes import config as modulo_config
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta import captura
from claw_precedentes.coleta.http import TETO_POR_RODADA, ClienteHttp, Rodada
from claw_precedentes.config import Config
from claw_precedentes.fontes import stf_paginas_sumulas, stf_sumulas, stf_temas_sem_tese

STF = "https://portal.stf.jus.br"
LISTA = f"{STF}/jurisprudencia/sumariosumulas.asp?base="
TEMA = (Path(__file__).parents[1] / "fixtures" / "stf" / "tema.html").read_text(encoding="utf-8")
N_VINCULANTES, N_SUMULAS, COM_TESE, SEM_TESE = 63, 736, 5, 163


class Site:
    """Site do STF inventado, com o tamanho do verdadeiro."""

    def __init__(self) -> None:
        self.sumulas = {n: "" for n in range(1, N_SUMULAS + 1)}
        self.com_tese = {*range(1, COM_TESE), COM_TESE + SEM_TESE}
        self.robots = 200
        self.pedidos: list[str] = []

    def paginas(self) -> list[str]:
        return [p for p in self.pedidos if "&sumula=" in p or "tema.asp" in p]

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if url.endswith("/robots.txt"):
            return httpx.Response(self.robots, text="User-agent: *\nDisallow: /processos")
        if url.endswith("retornartesesrepercussaogeral.asp"):
            com = pedido.content == b"tipo=com"
            teses = [{"numeroTema": n, "descricaoTese": f"Tese {n}."} for n in self.com_tese]
            return httpx.Response(200, json=teses if com else [])
        if "tema.asp?num=" in url:
            numero = url.rsplit("=", 1)[1]
            return self._html(TEMA.replace("NUMERO", numero))
        if url.startswith(LISTA):
            base, _, numero = url.removeprefix(LISTA).partition("&sumula=")
            rotulo = "Súmula Vinculante" if base == "26" else "Súmula"
            if numero:
                return self._html(
                    f'<div class="titulo">{rotulo} {numero}</div>'
                    f'<div class="parCOM"><p>Texto inventado {numero}.</p></div>'
                )
            itens = dict.fromkeys(range(1, N_VINCULANTES + 1), "")
            if base == "30":
                itens = self.sumulas
            return self._html(
                "".join(
                    f'<div class="sumula-item"><a href="sumariosumulas.asp?base={base}'
                    f'&amp;sumula={n}">{rotulo} {n} {marca}</a></div>'
                    for n, marca in itens.items()
                )
            )
        return self._html('<div id="ultima-atualizacao">Última Atualização: 1/1/2026</div>')

    @staticmethod
    def _html(corpo: str) -> httpx.Response:
        tipo = {"content-type": "text/html"}
        return httpx.Response(200, content=f"<html>{corpo}</html>".encode(), headers=tipo)


Ambiente = tuple[sqlite3.Connection, Path, Site]


@pytest.fixture
def ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Ambiente]:
    monkeypatch.setattr(modulo_config, "INTERVALO_MINIMO", {})  # sem espera nos testes
    caminho = tmp_path / cli.NOME_BANCO
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    site = Site()
    config = Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    monkeypatch.setattr(cli, "carregar_config", lambda: config)
    monkeypatch.setattr(cli, "configurar_log", lambda config: None)
    monkeypatch.setattr(cli, "ORDEM_TODAS", cli.SITE_DO_STF)
    transporte = httpx.MockTransport(site.responder)
    monkeypatch.setattr(
        cli, "cliente_da_fonte", partial(captura.cliente_da_fonte, transporte=transporte)
    )
    yield conexao, tmp_path, site
    conexao.close()


def _rodada(site: Site) -> list[str]:
    """Uma rodada das quatro fontes; devolve os acessos feitos."""
    site.pedidos.clear()
    assert cli.main(["coletar", "todas"]) == 0
    return list(site.pedidos)


def _carga(site: Site) -> None:
    """Primeira carga completa, como a que o banco verdadeiro já tem."""
    for fonte in cli.SITE_DO_STF:
        opcao = ["--completo"] if fonte in ("stf-sumulas", "stf-temas-sem-tese") else []
        assert cli.main(["coletar", fonte, *opcao]) == 0
    site.pedidos.clear()


def _tipos(conexao: sqlite3.Connection) -> Counter[str]:
    return Counter(t for (t,) in conexao.execute("SELECT tipo_evento FROM evento"))


def _contagens(conexao: sqlite3.Connection, fonte_id: str) -> dict[str, object]:
    (texto,) = conexao.execute(
        "SELECT contagens_json FROM execucao_evento WHERE fonte_id = ? AND fase = 'CONCLUIDA'"
        " ORDER BY id DESC",
        (fonte_id,),
    ).fetchone()
    dados: dict[str, object] = json.loads(texto)
    return dados


def test_ordem_e_teto_na_rodada_verdadeira() -> None:
    assert cli.ORDEM_TODAS[:4] == (
        "stf-repercussao-geral",
        "stf-sumulas-vinculantes",
        "stf-temas-sem-tese",
        "stf-sumulas",
    )
    assert TETO_POR_RODADA["portal.stf.jus.br"] == 200


def test_rodada_curta_cobre_tudo_em_19_vezes_sem_falso_desaparecimento(ambiente: Ambiente) -> None:
    conexao, _, site = ambiente
    _carga(site)
    antes = _tipos(conexao)
    lidas: set[str] = set()
    for n in range(19):
        acessos = _rodada(site)
        assert len(acessos) == 1 + 3 + 64 + 40 + 41
        assert sum(a.endswith("/robots.txt") for a in acessos) == 1
        novas = {a for a in acessos if "base=30&sumula=" in a} - lidas
        assert len(novas) == (40 if n < 18 else 16)
        lidas |= novas
    assert len(lidas) == N_SUMULAS
    assert _tipos(conexao) == antes  # nada sumiu, nada mudou, nenhuma página "nova"


def test_ordem_do_rodizio_e_a_da_leitura(ambiente: Ambiente) -> None:
    conexao, _, site = ambiente
    _carga(site)
    _rodada(site)
    primeiras = [p for p in site.paginas() if "base=30" in p]
    assert primeiras == [f"{LISTA}30&sumula={n}" for n in range(1, 41)]
    _rodada(site)
    assert [p for p in site.paginas() if "base=30" in p][0] == f"{LISTA}30&sumula=41"
    mais_antiga = _contagens(conexao, "stf-sumulas")["leitura_mais_antiga"]
    (da_81,) = conexao.execute(
        "SELECT criado_em FROM captura WHERE url = ?", (f"{LISTA}30&sumula=81",)
    ).fetchone()
    assert mais_antiga == da_81


def test_leitura_que_falhou_nao_conta_para_o_rodizio(ambiente: Ambiente) -> None:
    conexao, pasta, site = ambiente
    _carga(site)
    original = site.responder

    def quebrar(pedido: httpx.Request) -> httpx.Response:
        if str(pedido.url).endswith("base=30&sumula=3"):
            return httpx.Response(200, text="<html>outra coisa</html>")
        return original(pedido)

    config = Config(pasta, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    with (
        ClienteHttp(config, transporte=httpx.MockTransport(quebrar)) as cliente,
        pytest.raises(stf_paginas_sumulas.FonteInvalida, match="39 páginas lidas de 40"),
    ):
        stf_sumulas.coletar(conexao, pasta, cliente)
    _rodada(site)
    assert f"{LISTA}30&sumula=3" in site.pedidos


def test_sumula_nova_mudanca_na_lista_e_desaparecimento(ambiente: Ambiente) -> None:
    conexao, _, site = ambiente
    _carga(site)
    antes = _tipos(conexao)
    site.sumulas[737] = ""
    site.sumulas[600] = "<em>(cancelada)</em>"
    del site.sumulas[700]
    acessos = _rodada(site)
    assert f"{LISTA}30&sumula=737" in acessos
    assert f"{LISTA}30&sumula=600" not in acessos
    assert _tipos(conexao) - antes == Counter(COLETA=1, MUDANCA_SITUACAO=1, DESAPARECIMENTO=1)
    (sumida,) = conexao.execute(
        "SELECT external_id FROM evento WHERE tipo_evento = 'DESAPARECIMENTO'"
    ).fetchone()
    assert sumida == "STF:SUMULA:700"
    (dados,) = conexao.execute(
        "SELECT dados_json FROM evento WHERE tipo_evento = 'MUDANCA_SITUACAO'"
        " AND external_id = 'STF:SUMULA:600'"
    ).fetchone()
    assert json.loads(dados)["situacao_convertida"] == "cancelado"
    assert _contagens(conexao, "stf-sumulas")["so_na_lista"] == 695


def test_tema_que_ganhou_tese_nao_e_encoberto_pela_questao(ambiente: Ambiente) -> None:
    conexao, _, site = ambiente
    _carga(site)
    site.com_tese.add(COM_TESE)
    acessos = _rodada(site)
    assert stf_temas_sem_tese.URL_TEMA.format(numero=COM_TESE) not in acessos
    tipos = conexao.execute(
        "SELECT texto_tipo FROM versao_enunciado WHERE external_id = ? ORDER BY id",
        (f"STF:TEMA_RG:{COM_TESE}",),
    ).fetchall()
    assert [t for (t,) in tipos] == ["QUESTAO", "TESE"]
    assert _tipos(conexao)["DESAPARECIMENTO"] == 0


def test_tema_novo_entra_alem_do_grupo(ambiente: Ambiente) -> None:
    _, _, site = ambiente
    _carga(site)
    site.com_tese.add(COM_TESE + SEM_TESE + 2)  # o tema do meio vira salto novo
    novo = stf_temas_sem_tese.URL_TEMA.format(numero=COM_TESE + SEM_TESE + 1)
    temas = [a for a in _rodada(site) if "tema.asp" in a]
    assert temas[0] == novo
    assert len(temas) == 41


def test_robots_negado_gera_um_acesso_so(
    ambiente: Ambiente, capsys: pytest.CaptureFixture[str]
) -> None:
    _, pasta, site = ambiente
    _carga(site)
    site.robots = 403
    assert _rodada(site) == [f"{STF}/robots.txt"]
    assert "com falha ou puladas: 4" in capsys.readouterr().out
    (relatorio,) = (pasta / "relatorios").glob("coletar_todas_*.json")
    assert json.loads(relatorio.read_text(encoding="utf-8"))["acessos_ao_stf"] == 1


def test_teto_termina_com_o_que_leu(ambiente: Ambiente) -> None:
    conexao, _, site = ambiente
    # banco vazio: tudo é novo, e a rodada para no teto
    assert len(_rodada(site)) == 200
    fases = conexao.execute(
        "SELECT fase, ponto_retomada FROM execucao_evento WHERE fonte_id = 'stf-temas-sem-tese'"
        " ORDER BY id"
    ).fetchall()
    # 1 robots + 3 + 64: sobram 132 acessos para os temas, do 5 ao 136
    assert [tuple(f) for f in fases] == [
        ("INICIADA", None),
        ("PONTO", "tema 137"),
        ("CONCLUIDA", None),
    ]
    assert _contagens(conexao, "stf-temas-sem-tese")["temas_lidos"] == 132
    (erro,) = conexao.execute(
        "SELECT erro FROM execucao_evento WHERE fonte_id = 'stf-sumulas' AND fase = 'ERRO'"
    ).fetchone()
    assert "TetoDeAcessos" in erro
    # a seguinte continua de onde parou
    temas = [a for a in _rodada(site) if "tema.asp" in a]
    assert temas[0].endswith("num=137")
    assert _tipos(conexao)["DESAPARECIMENTO"] == 0


def test_teto_nas_sumulas_guarda_o_ponto(ambiente: Ambiente) -> None:
    conexao, pasta, site = ambiente
    config = Config(pasta, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO")
    with ClienteHttp(config, transporte=httpx.MockTransport(site.responder)) as cliente:
        cliente.rodada = Rodada(tetos={"portal.stf.jus.br": 12})
        resultado = stf_sumulas.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["sumulas_lidas"] == 10
    (ponto,) = conexao.execute(
        "SELECT ponto_retomada FROM execucao_evento WHERE fase = 'PONTO'"
    ).fetchone()
    assert ponto == "súmula 11"
    assert conexao.execute("SELECT COUNT(*) FROM enunciado").fetchone()[0] == 10


def test_completo_so_existe_nas_fontes_em_rodizio(ambiente: Ambiente) -> None:
    _, _, site = ambiente
    assert cli.main(["coletar", "stf-sumulas", "--completo"]) == 0
    assert len(site.pedidos) == N_SUMULAS + 2
    with pytest.raises(SystemExit):
        cli.main(["coletar", "tjsp-sumulas", "--completo"])


def test_presenca_sem_leitura_nao_cria_enunciado(ambiente: Ambiente) -> None:
    conexao, _, _ = ambiente
    registro.anotar_presenca("x", "STF:SUMULA:1")
    registro.descartar_memoria("x")
    assert conexao.execute("SELECT COUNT(*) FROM enunciado").fetchone()[0] == 0


def test_tema_fora_do_grupo_nao_conta_como_conferido(ambiente: Ambiente) -> None:
    conexao, pasta, site = ambiente
    _carga(site)

    def conferidos() -> dict[str, str]:
        linhas = exportacao.linhas_canonicas(conexao, pasta)
        return {d["external_id"]: d["origem"]["conferido_em"] for d in linhas}

    antes = conferidos()
    _rodada(site)
    depois = conferidos()
    parados = {ext for ext in antes if antes[ext] == depois[ext]}
    assert len(parados) == SEM_TESE - 40
    assert all(ext.startswith("STF:TEMA_RG:") for ext in parados)
    # a súmula fora do grupo foi vista na lista oficial
    assert depois["STF:SUMULA:700"] > antes["STF:SUMULA:700"]
