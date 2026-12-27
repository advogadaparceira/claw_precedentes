"""Planilha de repercussão geral entregue pelo dono (brief 048), com dados inventados."""

import json
import sqlite3
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import httpx
import pytest

from claw_precedentes import cli, execucao, exportacao, qualidade, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.config import Config
from claw_precedentes.fontes import stf_planilha_rg as fonte
from claw_precedentes.vocabulario import converter_situacao, ler_json

TEMAS: list[dict[str, str]] = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "stf" / "planilha_rg.json").read_text("utf-8")
)["temas"]
COM = "Com repercussão geral (lista de teses)"
SEM = "Sem repercussão geral (lista de teses)"
NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
Ambiente = tuple[sqlite3.Connection, Path]


def _planilha(
    destino: Path, temas: list[dict[str, str]], sem: str = "", criada: str = "2030-01-02T03:04:05Z"
) -> Path:
    """Escreve um ``.xlsx`` mínimo; metade das células vai para a tabela comum de textos."""
    colunas = [c for c in fonte.COLUNAS.values() if c != sem]
    comuns: list[str] = []
    linhas = []
    for n, valores in enumerate([colunas, *([t.get(c, "-") for c in colunas] for t in temas)], 1):
        celulas = []
        for i, valor in enumerate(valores):
            texto, onde = escape(valor), f"{chr(65 + i)}{n}"
            if i % 2:
                celulas.append(f'<c r="{onde}" t="s"><v>{len(comuns)}</v></c>')
                comuns.append(f"<si><t>{texto}</t></si>")
            else:
                celulas.append(f'<c r="{onde}" t="inlineStr"><is><t>{texto}</t></is></c>')
        linhas.append(f'<row r="{n}">{"".join(celulas)}</row>')
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w") as arquivo:
        aba = f"<worksheet {NS}><sheetData>{''.join(linhas)}</sheetData></worksheet>"
        arquivo.writestr("xl/worksheets/sheet1.xml", aba)
        arquivo.writestr("xl/sharedStrings.xml", f"<sst {NS}>{''.join(comuns)}</sst>")
        arquivo.writestr(
            "docProps/core.xml",
            '<p xmlns:d="http://purl.org/dc/terms/"><d:created>' + criada + "</d:created></p>",
        )
    return destino


def _no_banco(
    ambiente: Ambiente, numero: int, texto: str, situacao: str, tipo: str = "TESE", **campos: Any
) -> None:
    conexao, pasta = ambiente
    fonte_id = "stf-repercussao-geral"
    exec_id = execucao.iniciar(conexao, "coleta", fonte_id)
    pedido = httpx.Request("GET", "https://exemplo.invalid/stf")
    resposta = httpx.Response(200, content=b"x", request=pedido)
    captura = guardar(conexao, pasta, fonte_id, str(pedido.url), resposta, exec_id)
    ext = f"STF:TEMA_RG:{numero}"
    enunciado = registro.Enunciado(ext, "STF", "TEMA_RG", None, str(numero), fonte_id)
    registro.registrar_versao(
        conexao, pasta, enunciado, texto, tipo, campos, captura.id, exec_id, situacao=situacao
    )
    execucao.concluir(conexao, exec_id, "coleta", fonte_id, {})


@pytest.fixture
def ambiente(tmp_path: Path) -> Iterator[Ambiente]:
    caminho = tmp_path / cli.NOME_BANCO
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    yield conexao, tmp_path
    conexao.close()


@pytest.fixture
def cheio(ambiente: Ambiente) -> Ambiente:
    """O banco como o site do STF o deixou, antes da planilha."""
    questao = "QUESTAO"
    # a página do STF junta as linhas sem espaço
    _no_banco(ambiente, 1, "Tese um, com item:1. primeiro item.2. segundo item.", COM)
    _no_banco(ambiente, 2, "Discute-se a questão dois.", "Mérito julgado", questao)
    _no_banco(ambiente, 3, "O adicional é devido a quem trabalha emprédio alugado.", COM)
    _no_banco(ambiente, 4, "Discute-se a questão quatro.", "Analisada Preliminar", questao)
    _no_banco(
        ambiente, 5, "?", "Cancelado", questao, campos={"Repercussão geral:": "Não há repercussão"}
    )
    _no_banco(ambiente, 6, "A questão seis é infraconstitucional.", COM)
    return ambiente


def _linhas(ambiente: Ambiente) -> dict[int, dict[str, Any]]:
    linhas = exportacao.linhas_canonicas(*ambiente)
    return {int(linha["numero"]): linha for linha in linhas}


def _contar(conexao: sqlite3.Connection) -> list[int]:
    tabelas = ("captura", "enunciado", "versao_enunciado", "evento")
    return [conexao.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tabelas]


def test_primeira_leitura(cheio: Ambiente, tmp_path: Path) -> None:
    resultado = fonte.coletar(*cheio, _planilha(tmp_path / "p.xlsx", TEMAS))
    listas = resultado["listas"]
    assert listas == {
        "teses_novas": [2],
        "palavras_separadas": [3],
        "fontes_divergentes": [6],
        "temas_novos": [7],
    }
    linhas = _linhas(cheio)
    # só faltava a quebra de linha: o texto do site fica
    assert len(linhas[1]["versoes"]) == 1 and linhas[1]["origem"]["conferido_em"]
    assert linhas[2]["texto"] == 'É devida a "parcela única" prevista em lei'
    assert [v["texto_tipo"] for v in linhas[2]["versoes"]] == ["QUESTAO", "TESE"]
    assert linhas[2]["conta_como_vinculante"] is True
    assert linhas[2]["origem"]["fonte_nome"] == fonte.DESCRICAO
    assert linhas[2]["origem"]["sitio"] == "transparencia.stf.jus.br"
    assert linhas[2]["origem"]["capturado_em"]
    assert linhas[3]["texto"] == TEMAS[2]["Tese"]
    assert linhas[4]["situacao"]["rotulo"] == "Repercussão geral reconhecida, mérito pendente"
    assert linhas[4]["suspensao_nacional"] == {
        "situacao": "Suspensão Nacional Vigente",
        "data": "2026-11-11",
        "fim": None,
    }
    assert linhas[5]["situacao"]["rotulo"] == "Cancelado" and linhas[5]["texto"] == "?"
    # fontes do STF divergentes: fica como estava, com o aviso
    assert linhas[6]["conta_como_vinculante"] is True
    avisos = [e["dados"]["motivo"] for e in linhas[6]["eventos"] if e["tipo"] == "DIVERGENCIA"]
    assert avisos == [fonte.FONTES_DIVERGENTES]
    assert linhas[7]["texto"] == "Tese sete" and linhas[7]["conta_como_vinculante"] is False
    assert linhas[7]["situacao"]["rotulo"] == "Julgado: aguardando a publicação do acórdão"


def test_segunda_leitura_nao_grava(cheio: Ambiente, tmp_path: Path) -> None:
    conexao, _ = cheio
    fonte.coletar(*cheio, _planilha(tmp_path / "p.xlsx", TEMAS))
    assert fonte.ja_lida(conexao, tmp_path / "p.xlsx")
    antes = _contar(conexao)
    outra = _planilha(tmp_path / "q.xlsx", TEMAS, criada="2030-02-02T00:00:00Z")
    assert not fonte.ja_lida(conexao, outra)
    fonte.coletar(*cheio, outra)  # conteúdo igual em outro arquivo: só a captura é nova
    assert _contar(conexao) == [antes[0] + 1, *antes[1:]]


def test_fim_da_suspensao(cheio: Ambiente, tmp_path: Path) -> None:
    fonte.coletar(*cheio, _planilha(tmp_path / "p.xlsx", TEMAS))
    temas = [dict(t) for t in TEMAS]
    temas[3]["Situação Suspensão Nacional"] = "Suspensão Nacional Cancelada"
    temas[3]["Data Revogação Suspensão Nacional"] = "46340"
    fonte.coletar(*cheio, _planilha(tmp_path / "q.xlsx", temas))
    suspensao = _linhas(cheio)[4]["suspensao_nacional"]
    assert suspensao["situacao"].endswith("Cancelada") and suspensao["fim"] == "2026-11-14"


def test_planilha_recusada_nao_grava_nada(cheio: Ambiente, tmp_path: Path) -> None:
    conexao, _ = cheio
    fonte.coletar(*cheio, _planilha(tmp_path / "p.xlsx", TEMAS))
    antes = _contar(conexao)
    (tmp_path / "texto.xlsx").write_text("não é planilha")
    for arquivo, motivo in (
        (_planilha(tmp_path / "a.xlsx", TEMAS, sem="Tese"), "não tem a coluna Tese"),
        (_planilha(tmp_path / "b.xlsx", [*TEMAS, TEMAS[0]]), "tema repetido"),
        (_planilha(tmp_path / "c.xlsx", TEMAS[:-1]), "6 temas, e a última tinha 7"),
        (_planilha(tmp_path / "d.xlsx", []), "nenhum tema"),
        (tmp_path / "texto.xlsx", "não é uma planilha"),
    ):
        with pytest.raises(fonte.FonteInvalida, match=motivo):
            fonte.coletar(*cheio, arquivo)
    assert _contar(conexao) == antes


def test_texto_cortado_e_tese_diferente(cheio: Ambiente, tmp_path: Path) -> None:
    temas = [dict(t) for t in TEMAS]
    temas[0]["Tese"] = "Tese um, com item: " + "a" * fonte.LIMITE_CORTE
    temas[2]["Tese"] = "O adicional não é devido a quem trabalha em prédio alugado."
    resultado = fonte.coletar(*cheio, _planilha(tmp_path / "p.xlsx", temas))
    assert resultado["listas"]["teses_cortadas"] == [1]
    assert resultado["listas"]["teses_diferentes"] == [3]
    linhas = _linhas(cheio)
    assert all(len(linhas[n]["versoes"]) == 1 for n in (1, 3))
    assert [e["tipo"] for e in linhas[3]["eventos"]].count("DIVERGENCIA") == 1


@pytest.mark.parametrize(
    ("decisao", "tese"),
    [
        ("Fixada a seguinte tese: “A ‘b’ da lei”. Plenário, 1.1.2030.", "A ‘b’ da lei"),
        ('Foi fixada a seguinte tese: "Um “dois” três". Redigirá o acórdão X.', "Um “dois” três"),
        ("a seguinte tese: “1. Um._x000D_\n2. Dois”", "1. Um.\n2. Dois"),
        ("a seguinte tese: “Sem fim claro”, nos termos do voto. Plenário.", None),
        ("a seguinte tese: “Aspa que não fecha. Tudo nos termos do voto.", None),
        ("a seguinte tese: Sem aspas. Plenário.", None),
        ("a seguinte tese: “Uma”. Plenário. a seguinte tese: “Outra”. Plenário.", None),
        ("a seguinte tese: “Longa”. Plenário." + " " * fonte.LIMITE_CORTE, None),
        ("Decisão sem tese.", None),
    ],
)
def test_tese_dentro_da_decisao(decisao: str, tese: str | None) -> None:
    assert fonte.tese_da_decisao(decisao) == tese


def test_comparar_tese() -> None:
    assert fonte.comparar_tese("a  b.\n1. c", "a b.1. c") == "igual"
    assert fonte.comparar_tese("os efeitos", "osefeitos") == "colada"
    assert fonte.comparar_tese("osefeitos", "os efeitos") == "igual"  # o banco já está melhor
    assert fonte.comparar_tese("os efeitos", "os defeitos") == "diferente"


def test_publicacao_a_conferir_nao_tira(ambiente: Ambiente, tmp_path: Path) -> None:
    lista = ler_json("situacao_planilha_stf")["publicacao_a_conferir"]
    numero = lista[0]
    _no_banco(ambiente, numero, "Tese inventada.", COM)
    _no_banco(ambiente, 9, "Outra tese inventada.", COM)
    julgado = {**TEMAS[6], "Decisão julgamento tema": "-"}
    temas = [
        {**julgado, "Número tema": str(numero), "Tese": "Tese inventada."},
        {**julgado, "Número tema": "9", "Tese": "Outra tese inventada."},
    ]
    resultado = fonte.coletar(*ambiente, _planilha(tmp_path / "p.xlsx", temas))
    assert resultado["listas"]["publicacao_a_conferir"] == [numero]
    linhas = _linhas(ambiente)
    assert linhas[numero]["conta_como_vinculante"] is True
    assert linhas[9]["conta_como_vinculante"] is False  # fora da lista, espera a publicação


def test_situacao_fora_da_tabela_nao_muda_o_banco(ambiente: Ambiente, tmp_path: Path) -> None:
    _no_banco(ambiente, 1, "Tese inventada.", COM)
    tema = {**TEMAS[0], "Tese": "Tese inventada.", "Situação Processo Paradigma": "Coisa nova"}
    resultado = fonte.coletar(*ambiente, _planilha(tmp_path / "p.xlsx", [tema]))
    assert resultado["listas"]["situacoes_desconhecidas"] == [1]
    assert _linhas(ambiente)[1]["conta_como_vinculante"] is True


def test_toda_combinacao_da_tabela_tem_conversao() -> None:
    familia = ler_json("conversao_situacao")["familias"]["STF"]
    for entrada in ler_json("situacao_planilha_stf")["entradas"]:
        assert f"{entrada['rg']}. Processo paradigma: {entrada['paradigma']}" in familia
    pagina = "Acórdão de Repercussão Geral publicado - Publicado em: 01/01/2030"
    assert converter_situacao("STF", pagina) == "afetado"


def test_site_do_stf_nao_desfaz_a_planilha(cheio: Ambiente, tmp_path: Path) -> None:
    fonte.coletar(*cheio, _planilha(tmp_path / "p.xlsx", TEMAS))
    antes = _linhas(cheio)
    _no_banco(cheio, 3, "O adicional é devido a quem trabalha emprédio alugado.", COM)
    # a página ainda mostra só a questão do tema 2
    publicado = "Acórdão de mérito publicado - Publicado em: 01/01/2030"
    _no_banco(cheio, 2, "Discute-se a questão dois.", publicado, "QUESTAO")
    depois = _linhas(cheio)
    for numero in (2, 3):
        assert depois[numero]["versoes"] == antes[numero]["versoes"]
        assert depois[numero]["conta_como_vinculante"] is True
    _no_banco(cheio, 3, "O adicional é indevido.", COM)
    assert _linhas(cheio)[3]["texto"] == "O adicional é indevido."


def test_comando_e_relatorio(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = Config(tmp_path, "robo@exemplo.invalid", 0, 0, 1, "INFO")
    monkeypatch.setattr(cli, "carregar_config", lambda: config)
    monkeypatch.setattr(cli, "configurar_log", lambda config: None)
    comando = ["coletar", "stf-planilha-rg"]
    assert cli.main(comando) == 0 and "pulado" in capsys.readouterr().out
    pasta = tmp_path / fonte.PASTA_ENTRADA
    _planilha(pasta / "velha.xlsx", TEMAS[:2])
    assert cli.main(comando) == 0 and "temas_lidos: 2" in capsys.readouterr().out
    assert cli.main(comando) == 0 and "já lida" in capsys.readouterr().out
    assert cli.main([*comando, "--arquivo", str(tmp_path / "x.xlsx")]) == 1
    ruim = _planilha(tmp_path / "ruim.xlsx", TEMAS[:1])
    assert cli.main([*comando, "--arquivo", str(ruim)]) == 1
    assert "nada foi gravado" in capsys.readouterr().err
    assert cli.main(["qualidade"]) == 0
    capsys.readouterr()
    relatorio = max((tmp_path / "relatorios").glob("qualidade_*.md")).read_text("utf-8")
    assert "**Planilha do STF:** exportada em 02/01/2030" in relatorio


def test_planilha_nao_conta_como_fonte_parada(cheio: Ambiente) -> None:
    from datetime import UTC, datetime

    _, paradas = qualidade._fontes(*cheio, (fonte.FONTE_ID, "outra"), datetime.now(UTC))
    assert [p["fonte_id"] for p in paradas] == ["outra"]
