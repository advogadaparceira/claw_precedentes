"""Relatório de qualidade sobre banco sintético (brief 041)."""

import json
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from claw_precedentes import classificacao, cli, execucao, qualidade, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar, guardar_falha
from claw_precedentes.config import Config

MODELO = "ollama:falso"
Banco = tuple[sqlite3.Connection, Path]


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[Banco]:
    caminho = tmp_path / cli.NOME_BANCO
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    conexao.execute(
        "INSERT INTO fonte (criado_em, fonte_id, court_name, descricao, solucao_tecnica,"
        " enderecos_json, regras_acesso_json) VALUES ('2026-12-01T00:00:00.000Z', 'fonte-boa',"
        " 'TJSC', 'Fonte inventada', 'HTML', '{}', '{}')"
    )
    conexao.commit()
    yield conexao, tmp_path
    conexao.close()


def _coletar(banco: Banco, numeros: range, tribunal: str = "TJSC") -> None:
    conexao, pasta = banco
    exec_id = execucao.iniciar(conexao, "coleta", "fonte-boa")
    pedido = httpx.Request("GET", "https://exemplo.invalid/p")
    resposta = httpx.Response(200, content=b"x", request=pedido)
    captura = guardar(conexao, pasta, "fonte-boa", str(pedido.url), resposta, exec_id)
    for n in numeros:
        ext = f"{tribunal}:SUMULA:{n}"
        enunciado = registro.Enunciado(ext, tribunal, "SUMULA", None, str(n), "fonte-boa")
        registro.registrar_versao(
            conexao, pasta, enunciado, f"Texto {n}.", "ENUNCIADO", {}, captura.id, exec_id
        )
    execucao.concluir(conexao, exec_id, "coleta", "fonte-boa", {})


def _responder(
    banco: Banco, external_id: str, area: str | None, prompt: str = classificacao.PROMPT_VERSAO
) -> None:
    conexao, _ = banco
    (versao_id,) = conexao.execute(
        "SELECT MAX(id) FROM versao_enunciado WHERE external_id = ?", (external_id,)
    ).fetchone()
    dados = {"versao_id": versao_id, "modelo": MODELO, "prompt_versao": prompt}
    if area is None:
        dados |= {"aceita": False, "motivo": "trecho ausente: x"}
    else:
        dados |= {"aceita": True, "legal_category_2": [area, "civil_parte_geral"]}
    registro.gravar_evento(conexao, "CLASSIFICACAO", dados, None, external_id=external_id)
    conexao.commit()


def _medir(banco: Banco, fontes: tuple[str, ...] = ("fonte-boa",), **opcoes: object) -> dict:  # type: ignore[type-arg]
    dias = opcoes.pop("dias", 0)
    assert isinstance(dias, int)
    agora = datetime.now(UTC) + timedelta(days=dias)
    return qualidade.medir(*banco, MODELO, fontes, agora, **opcoes)  # type: ignore[arg-type]


def test_tudo_certo(banco: Banco) -> None:
    _coletar(banco, range(1, 3))
    for n in (1, 2):
        _responder(banco, f"TJSC:SUMULA:{n}", "tributario")
    dados = _medir(banco)
    assert dados["pontos"] == []
    destino = qualidade.gravar(dados, banco[1])
    texto = destino.read_text(encoding="utf-8")
    assert texto.startswith("TUDO CERTO\n")
    assert json.loads(destino.with_suffix(".json").read_text(encoding="utf-8")) == dados
    assert "primeiro relatório" in texto
    # no seguinte aparece a diferença
    _coletar(banco, range(3, 4))
    dados = _medir(banco)
    assert dados["diferencas"] == {"TJSC SUMULA": 1}
    assert "TJSC SUMULA +1" in qualidade.texto(dados)
    assert dados["pontos"] == ["1 texto ainda sem classificação"]


def test_fontes_com_falha_e_paradas(banco: Banco) -> None:
    conexao, _ = banco
    _coletar(banco, range(1, 2))
    _responder(banco, "TJSC:SUMULA:1", "tributario")
    exec_id = execucao.iniciar(conexao, "coleta", "fonte-boa")
    execucao.falhar(conexao, exec_id, "coleta", "fonte-boa", {}, "bloqueada")
    dados = _medir(banco, ("fonte-boa", "fonte-nunca"), dias=15)
    (falha,) = dados["fontes_com_falha"]
    assert (falha["fonte_id"], falha["motivo"], falha["semanas"]) == ("fonte-boa", "bloqueada", 2)
    assert [f["fonte_id"] for f in dados["fontes_paradas"]] == ["fonte-boa", "fonte-nunca"]
    assert qualidade.primeira_linha(dados) == "ATENÇÃO: 2 pontos"
    assert falha["pagina_guardada"] is None
    pedido = httpx.Request("GET", "https://exemplo.invalid/p.html")
    guardar_falha(banco[1], "fonte-boa", httpx.Response(200, content=b"x", request=pedido), "?")
    dados = _medir(banco, dias=15)
    caminho = dados["fontes_com_falha"][0]["pagina_guardada"]
    assert (banco[1] / caminho).read_bytes() == b"x"
    assert caminho in qualidade.texto(dados)
    # no limite de 14 dias ainda não é parada
    assert _medir(banco, dias=14)["fontes_paradas"] == []


def test_fila_segunda_tentativa_e_recusados(banco: Banco) -> None:
    _coletar(banco, range(1, 6))
    segunda = classificacao.PROMPT_SEGUNDA
    _responder(banco, "TJSC:SUMULA:1", None)
    _responder(banco, "TJSC:SUMULA:1", "trabalho", segunda)
    _responder(banco, "TJSC:SUMULA:2", None)
    _responder(banco, "TJSC:SUMULA:2", None, segunda)
    _responder(banco, "TJSC:SUMULA:3", None)
    _responder(banco, "TJSC:SUMULA:4", "tributario")
    dados = _medir(banco)
    ia = dados["classificacao"]
    assert (ia["textos"], ia["classificados"], ia["na_fila"]) == (5, 2, 1)
    assert ia["na_fila_da_segunda_tentativa"] == 1
    assert ia["recusados_duas_vezes"] == ["TJSC:SUMULA:2"]
    assert (ia["respostas"], ia["rejeitadas"]) == (4, 3)
    assert ia["rejeitadas_por_motivo"] == {"trecho ausente": 3}
    assert ia["por_area"] == {"trabalho": 1, "tributario": 1}
    assert ia["por_tribunal"] == {"TJSC": {"trabalho": 1, "tributario": 1}}
    assert "1 texto novo recusado 2x" in dados["pontos"]
    assert "75,0%" in qualidade.texto(dados)
    # recusado já conhecido continua no relatório, mas deixa de ser ponto
    qualidade.gravar(dados, banco[1])
    dados = _medir(banco)
    assert dados["classificacao"]["recusados_duas_vezes"] == ["TJSC:SUMULA:2"]
    assert not any("recusado" in ponto for ponto in dados["pontos"])


def test_casos_suspeitos_pela_area_rara() -> None:
    def grupo(tribunal: str, total: int, raros: int) -> list[tuple[str, str, str]]:
        return [
            (f"{tribunal}:SUMULA:{n}", tribunal, "trabalho" if n < raros else "tributario")
            for n in range(total)
        ]

    # 1 em 200 é 0,5%: raro; 2 em 200 é 1%: não; tribunal com 199 não entra
    assert [c["external_id"] for c in qualidade._suspeitos(grupo("STJ", 200, 1))] == [
        "STJ:SUMULA:0"
    ]
    assert qualidade._suspeitos(grupo("STJ", 200, 2)) == []
    assert qualidade._suspeitos(grupo("STJ", 199, 1)) == []
    assert len(qualidade._suspeitos(grupo("STJ", 5000, 40))) == 20


def test_passos_origem_e_ultima_classificacao(banco: Banco) -> None:
    conexao, _ = banco
    _coletar(banco, range(1, 2))
    _responder(banco, "TJSC:SUMULA:1", "tributario")
    execucao.iniciar(conexao, "classificacao", "acervo")
    dados = _medir(banco, passos_com_falha=["cópia de segurança"])
    assert dados["pontos"][0] == "o passo “cópia de segurança” da rodada falhou"
    assert "sem registro de fim" in dados["pontos"][1]
    assert [e["fonte_id"] for e in dados["execucoes_sem_fim"]] == ["acervo"]
    exec_id = execucao.iniciar(conexao, "classificacao", "acervo")
    execucao.falhar(conexao, exec_id, "classificacao", "acervo", {}, cli.OLLAMA_FECHADO)
    (ponto,) = _medir(banco)["pontos"]
    assert "Ollama está fechado" in ponto
    # uma rodada boa depois encerra o assunto; a antiga continua listada
    exec_id = execucao.iniciar(conexao, "classificacao", "acervo")
    execucao.concluir(conexao, exec_id, "classificacao", "acervo", {})
    dados = _medir(banco)
    assert dados["pontos"] == [] and len(dados["execucoes_sem_fim"]) == 1
    assert dados["sem_origem"] == []


def test_registro_sem_origem_completa(banco: Banco) -> None:
    conexao, pasta = banco
    exec_id = execucao.iniciar(conexao, "coleta", "sem-ficha")
    pedido = httpx.Request("GET", "https://exemplo.invalid/q")
    resposta = httpx.Response(200, content=b"y", request=pedido)
    captura = guardar(conexao, pasta, "sem-ficha", str(pedido.url), resposta, exec_id)
    enunciado = registro.Enunciado("TJSP:SUMULA:9", "TJSP", "SUMULA", None, "9", "sem-ficha")
    registro.registrar_versao(
        conexao, pasta, enunciado, "Texto.", "ENUNCIADO", {}, captura.id, exec_id
    )
    execucao.concluir(conexao, exec_id, "coleta", "sem-ficha", {})
    dados = _medir(banco, ())
    assert dados["sem_origem"] == ["TJSP:SUMULA:9"]
    assert "1 registro sem origem completa" in dados["pontos"]


def test_comando_so_le_e_mostra_a_primeira_linha(
    banco: Banco, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    conexao, pasta = banco
    _coletar(banco, range(1, 2))
    config = Config(pasta, "x", 0, 0, 1, "INFO")
    monkeypatch.setattr(cli, "carregar_config", lambda: config)
    antes = conexao.total_changes, (pasta / cli.NOME_BANCO).read_bytes()
    assert cli.main(["qualidade", "--passo-com-falha", "coleta"]) == 0
    assert (conexao.total_changes, (pasta / cli.NOME_BANCO).read_bytes()) == antes
    assert capsys.readouterr().out.startswith("ATENÇÃO: ")
    assert len(list((pasta / "relatorios").glob("qualidade_*"))) == 2


def test_fontes_da_rodada_tem_o_nome_do_banco() -> None:
    nomes = cli._fontes_da_rodada()
    assert len(nomes) == len(set(nomes)) == len(cli.ORDEM_TODAS)
    assert "pangea-trt1-sum" in nomes and "tst-repetitivos" in nomes


def test_leitura_mais_antiga_das_fontes_em_rodizio(banco: Banco) -> None:
    conexao, _ = banco
    fontes = ("fonte-boa", "stf-sumulas", "stf-temas-sem-tese")
    assert _medir(banco, fontes)["rodizio"] == []
    for fonte, contagens in (
        ("stf-sumulas", {"leitura_mais_antiga": "2026-01-02T03:04:05.000Z"}),
        ("stf-temas-sem-tese", {}),  # coleta anterior ao rodízio: leu tudo
    ):
        exec_id = execucao.iniciar(conexao, "coleta", fonte)
        execucao.concluir(conexao, exec_id, "coleta", fonte, contagens)  # type: ignore[arg-type]
    dados = qualidade.medir(*banco, MODELO, fontes, datetime(2026, 7, 1, tzinfo=UTC))
    casos = {f["fonte_id"]: f for f in dados["rodizio"]}
    assert casos["stf-sumulas"]["dias"] == 179
    assert not any("releitura" in p for p in dados["pontos"])
    assert "stf-sumulas em 02/01/2026" in qualidade.texto(dados)
    dados = qualidade.medir(*banco, MODELO, fontes, datetime(2026, 7, 3, 4, tzinfo=UTC))
    assert "1 fonte com página sem releitura há mais de 180 dias" in dados["pontos"]
