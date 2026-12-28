import hashlib
import json
import sqlite3
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from claw_precedentes import execucao, exportacao, leitura, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao, agora_utc
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar

AGORA = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
EXEMPLO = Path(__file__).parent / "fixtures" / "exportacao" / "exemplo_canonico.json"


def _fonte(
    conexao: sqlite3.Connection, fonte_id: str, descricao: str, enderecos: dict[str, str]
) -> None:
    conexao.execute(
        "INSERT INTO fonte (criado_em, fonte_id, court_name, descricao, solucao_tecnica,"
        " enderecos_json, regras_acesso_json) VALUES (?, ?, 'STJ', ?, 'HTML', ?, '{}')",
        (agora_utc(), fonte_id, descricao, json.dumps(enderecos)),
    )


def _registrar(
    conexao: sqlite3.Connection,
    pasta: Path,
    external_id: str,
    texto: str | None,
    tipo: str = "TESE",
    situacao: str | None = None,
    campos: dict[str, object] | None = None,
    fonte_id: str = "fonte-teste",
    url: str = "https://exemplo.invalid/pagina",
) -> str:
    """Uma coleta concluída com um só enunciado; devolve o id da execução."""
    exec_id = execucao.iniciar(conexao, "coleta", fonte_id)
    pedido = httpx.Request("GET", url)
    resposta = httpx.Response(200, content=b"<html>outra</html>", request=pedido)
    captura = guardar(conexao, pasta, fonte_id, url, resposta, exec_id)
    tribunal, especie, numero = external_id.split(":")
    enunciado = registro.Enunciado(external_id, tribunal, especie, None, numero, fonte_id)
    if texto is None:
        registro.registrar_sem_texto(conexao, enunciado, captura.id, exec_id, situacao)
    else:
        registro.registrar_versao(
            conexao, pasta, enunciado, texto, tipo, campos or {}, captura.id, exec_id, situacao
        )
    execucao.concluir(conexao, exec_id, "coleta", fonte_id, {})
    return exec_id


def _linhas(conexao: sqlite3.Connection, pasta: Path) -> dict[str, dict[str, Any]]:
    return {x["external_id"]: x for x in exportacao.linhas_canonicas(conexao, pasta)}


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[tuple[sqlite3.Connection, Path]]:
    caminho = tmp_path / "b.db"
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    _fonte(conexao, "fonte-teste", "Nome antigo", {})
    _fonte(conexao, "fonte-teste", "Fonte inventada", {"pagina": "https://exemplo.invalid/lista"})
    exec_id = execucao.iniciar(conexao, "coleta", "fonte-teste")
    pedido = httpx.Request("GET", "https://exemplo.invalid/pagina")
    resposta = httpx.Response(200, content=b"<html>pagina inventada</html>", request=pedido)
    captura = guardar(conexao, tmp_path, "fonte-teste", str(pedido.url), resposta, exec_id)
    sumula = registro.Enunciado("STJ:SUMULA:1", "STJ", "SUMULA", None, "1", "fonte-teste")
    registro.registrar_versao(
        conexao,
        tmp_path,
        sumula,
        "Texto errado.",
        "ENUNCIADO",
        {"a": 1},
        captura.id,
        exec_id,
        situacao="Sem marca",
    )
    registro.registrar_versao(
        conexao,
        tmp_path,
        sumula,
        "Texto certo.",
        "ENUNCIADO",
        {"a": 2},
        captura.id,
        exec_id,
        situacao="CANCELADA",
    )
    errada, certa = [r[0] for r in conexao.execute("SELECT id FROM versao_enunciado ORDER BY id")]
    registro.marcar_erro_de_extracao(conexao, errada, certa, exec_id)
    tema = registro.Enunciado("STF:TEMA_RG:2", "STF", "TEMA_RG", None, "2", "fonte-teste")
    registro.registrar_versao(
        conexao,
        tmp_path,
        tema,
        "Tese inventada.",
        "TESE",
        {},
        captura.id,
        exec_id,
        situacao="Situação inventada",
    )
    controversia = registro.Enunciado(
        "STJ:CONTROVERSIA:3", "STJ", "CONTROVERSIA", None, "3", "fonte-teste"
    )
    registro.registrar_versao(
        conexao, tmp_path, controversia, "Questão.", "QUESTAO", {}, captura.id, exec_id
    )
    sem_texto = registro.Enunciado("STJ:SUMULA:4", "STJ", "SUMULA", None, "4", "fonte-teste")
    registro.registrar_sem_texto(conexao, sem_texto, captura.id, exec_id, situacao="REVOGADA")
    conexao.commit()
    yield conexao, tmp_path
    conexao.close()


def test_canonico_ignora_versao_errada(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    linhas = {x["external_id"]: x for x in exportacao.linhas_canonicas(conexao, pasta)}
    sumula = linhas["STJ:SUMULA:1"]
    assert sumula["texto"] == "Texto certo."
    assert len(sumula["versoes"]) == 1
    assert sumula["situacao"]["literal"] == "CANCELADA"
    assert sumula["pandora"]["legal_case_type"] == "sumula"
    assert linhas["STJ:SUMULA:4"]["texto"] is None
    assert {"campo": "main_text", "motivo": "a fonte mostra o enunciado sem texto"} in linhas[
        "STJ:SUMULA:4"
    ]["perdas"]
    assert linhas["STJ:CONTROVERSIA:3"]["pandora"]["legal_case_type"] is None


def test_exemplo_do_contrato_tem_as_mesmas_chaves(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    exemplo = json.loads(EXEMPLO.read_text(encoding="utf-8"))
    for linha in exportacao.linhas_canonicas(conexao, pasta):
        assert set(linha) == set(exemplo)
        assert set(linha["situacao"]) == set(exemplo["situacao"])
        assert set(linha["pandora"]) == set(exemplo["pandora"])
        assert set(linha["origem"]) == set(exemplo["origem"])
        assert linha["contrato_versao"] == exemplo["contrato_versao"] == "1.2"
        if linha["versoes"]:
            assert set(linha["versoes"][0]) == set(exemplo["versoes"][0])


def test_exportar_canonico_registra_entrega(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    antes = conexao.execute("SELECT COUNT(*) FROM versao_enunciado").fetchone()[0]
    resultado = exportacao.exportar_canonico(conexao, pasta, AGORA)
    assert resultado.caminho.name == "canonico_20261201-120000.jsonl"
    assert len(resultado.caminho.read_text(encoding="utf-8").splitlines()) == 4
    assert resultado.contagens["contagens"]["enunciados"] == 4
    entrega = conexao.execute("SELECT consumidor, caminho_saida FROM entrega").fetchone()
    assert tuple(entrega) == ("canonico", "exportacoes/canonico_20261201-120000.jsonl")
    assert conexao.execute("SELECT COUNT(*) FROM versao_enunciado").fetchone()[0] == antes
    with pytest.raises(exportacao.ExportacaoRecusada):
        exportacao.exportar_canonico(conexao, pasta, AGORA)


def test_exportar_pandora(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    resultado = exportacao.exportar_pandora(conexao, pasta, AGORA)
    arquivos = sorted((resultado.caminho / "raw" / "legal_case").iterdir())
    assert [a.name.rsplit("_v", 1)[0] for a in arquivos] == ["STF_TEMA_RG_2", "STJ_SUMULA_1"]
    tema = arquivos[0].read_text(encoding="utf-8")
    assert tema.startswith('---\ncourt_name: "STF"\nlegal_case_type: "tese"\n')
    assert 'binding_thesis_text: "Tese inventada."' in tema
    assert 'external_source: "claw_precedentes"' in tema
    assert tema.endswith("---\nTese inventada.\n")
    sumula = arquivos[1].read_text(encoding="utf-8")
    assert 'precedent_status_source: "CANCELADA"' in sumula
    assert "document_category" not in sumula and "document_id" not in sumula
    nao = resultado.contagens["nao_exportados"]
    assert nao == {
        "STJ:CONTROVERSIA: candidata a tema, e não tese: só na exportação canônica": 1,
        "sem texto": 1,
    }


def test_registro_sem_texto_tem_origem_completa(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    origem = _linhas(conexao, pasta)["STJ:SUMULA:4"]["origem"]
    assert origem["fonte_id"] == "fonte-teste"
    assert origem["fonte_nome"] == "Fonte inventada"
    assert origem["sitio"] == "exemplo.invalid"
    assert origem["url"] == "https://exemplo.invalid/pagina"
    assert origem["url_pagina"] == "https://exemplo.invalid/lista"
    assert origem["capturado_em"] and origem["capturado_em_brasilia"]


@pytest.mark.parametrize(
    ("utc", "brasilia"),
    [
        ("2026-12-01T20:10:33.036Z", "01/12/2026 17:10:33"),
        ("2026-12-02T02:59:59.999Z", "01/12/2026 23:59:59"),
        ("2026-12-02T03:00:00.000Z", "02/12/2026 00:00:00"),
        ("2027-01-01T01:30:00Z", "31/12/2026 22:30:00"),
        (None, None),
    ],
)
def test_fuso_de_brasilia(utc: str | None, brasilia: str | None) -> None:
    assert exportacao.em_brasilia(utc) == brasilia


def test_pagina_dos_campos_vence_e_modelo_nao_e_pagina(
    banco: tuple[sqlite3.Connection, Path],
) -> None:
    conexao, pasta = banco
    _fonte(conexao, "modelo", "Fonte com modelo", {"pagina": "https://exemplo.invalid/?n=<n>"})
    pagina, lista = "https://exemplo.invalid/p", "https://exemplo.invalid/l"
    _registrar(conexao, pasta, "TJSP:IRDR:1", "Tese.", campos={"url_pagina": pagina})
    _registrar(conexao, pasta, "TJSP:IRDR:2", "Tese.", campos={"url_lista": lista})
    _registrar(conexao, pasta, "TJSP:IRDR:3", "Tese.", fonte_id="modelo")
    linhas = _linhas(conexao, pasta)
    assert [linhas[f"TJSP:IRDR:{n}"]["origem"]["url_pagina"] for n in (1, 2, 3)] == [
        pagina,
        lista,
        None,
    ]


def test_registro_do_pangea_diz_pangea(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    _fonte(conexao, "pangea-trt2-irdr", "Pangea inventado — TRT2 IRDR", {})
    _registrar(
        conexao,
        pasta,
        "TRT02:IRDR:1",
        "Tese inventada.",
        campos={"documento_pangea": {"questao": "Questão inventada?"}},
        fonte_id="pangea-trt2-irdr",
        url="https://pangea.exemplo.invalid/api",
    )
    linha = _linhas(conexao, pasta)["TRT02:IRDR:1"]
    assert linha["origem"]["fonte_nome"] == "Pangea inventado — TRT2 IRDR"
    assert linha["origem"]["sitio"] == "pangea.exemplo.invalid"
    assert linha["origem"]["url_pagina"] is None
    assert linha["questao"] == "Questão inventada?"
    assert linha["alcance"] == {"tipo": "TRIBUNAL", "tribunal": "TRT02"}


def test_exportacao_recusada_sem_origem(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    _registrar(conexao, pasta, "TJSP:IRDR:1", "Tese.", fonte_id="sem-ficha")
    for exportar in (exportacao.exportar_canonico, exportacao.exportar_pandora):
        with pytest.raises(exportacao.ExportacaoRecusada, match=r"TJSP:IRDR:1 \(falta fonte_nome"):
            exportar(conexao, pasta, AGORA)
    assert not (pasta / "exportacoes").exists()
    assert conexao.execute("SELECT COUNT(*) FROM entrega").fetchone()[0] == 0


@pytest.mark.parametrize(
    ("tribunal", "fonte", "tipo", "campos", "esperado"),
    [
        ("STF", "f", "QUESTAO", {}, "Texto."),
        ("STJ", "f", "TESE", {"questaoSubmetidaAJulgamento": "Q?"}, "Q?"),
        ("STJ", "f", "TESE", {"questaoSubmetidaAJulgamento": " "}, None),
        ("TRF4", "f", "TESE", {"campos": [{"rotulo": "Controvérsia:", "valor": "Q?"}]}, "Q?"),
        ("TRF5", "f", "TESE", {"questao": "Q?"}, "Q?"),
        ("TJDFT", "f", "TESE", {"questao": "Q?"}, "Q?"),
        ("TJSP", "f", "TESE", {"questao": "Q?"}, None),
        ("STF", "f", "TESE", None, None),
    ],
)
def test_questao(
    tribunal: str, fonte: str, tipo: str, campos: dict[str, Any] | None, esperado: str | None
) -> None:
    assert exportacao.questao_de(tribunal, fonte, "Texto.", tipo, campos) == esperado


def test_se_mudou(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    exportacoes = pasta / "exportacoes"

    def exportar(hora: int) -> exportacao.Resultado:
        agora = datetime(2026, 12, 25, hora, 0, tzinfo=UTC)
        return exportacao.exportar_canonico(conexao, pasta, agora, se_mudou=True)

    def ultima() -> dict[str, str]:
        dados: dict[str, str] = json.loads((exportacoes / "ULTIMA.json").read_text("utf-8"))
        return dados

    _registrar(conexao, pasta, "TJSP:IRDR:1", "Tese.")
    primeira = exportar(1)
    assert primeira.mudou
    antes = ultima()
    assert set(antes) == {
        "arquivo",
        "sha256_arquivo",
        "contrato_versao",
        "gerado_em",
        "verificado_em",
    }
    assert antes["arquivo"] == primeira.caminho.name
    corpo = primeira.caminho.read_bytes()
    assert antes["sha256_arquivo"] == "sha256:" + hashlib.sha256(corpo).hexdigest()

    # nova coleta sem novidade: só conferido_em muda, e nenhum arquivo nasce
    conferido = _linhas(conexao, pasta)["TJSP:IRDR:1"]["origem"]["conferido_em"]
    time.sleep(0.01)
    _registrar(conexao, pasta, "TJSP:IRDR:1", "Tese.")
    assert _linhas(conexao, pasta)["TJSP:IRDR:1"]["origem"]["conferido_em"] > conferido
    segunda = exportar(2)
    assert not segunda.mudou and segunda.caminho == primeira.caminho
    assert ultima()["verificado_em"] > antes["verificado_em"]
    assert {**ultima(), "verificado_em": ""} == {**antes, "verificado_em": ""}
    assert conexao.execute("SELECT COUNT(*) FROM entrega").fetchone()[0] == 1

    # texto novo: arquivo novo, e o antigo fica
    _registrar(conexao, pasta, "TJSP:IRDR:1", "Tese revista.")
    terceira = exportar(3)
    assert terceira.mudou
    assert ultima()["arquivo"] == terceira.caminho.name
    assert sorted(a.name for a in exportacoes.iterdir()) == [
        "ULTIMA.json",
        primeira.caminho.name,
        terceira.caminho.name,
    ]

    # se alguém apagou o arquivo da última entrega, ele é gerado de novo
    terceira.caminho.unlink()
    assert exportar(4).mudou


def _cabecalho(arquivo: Path) -> dict[str, Any]:
    linhas = arquivo.read_text(encoding="utf-8").split("---\n")[1].splitlines()
    return {k: json.loads(v) for k, v in (linha.split(": ", 1) for linha in linhas)}


def test_pandora_so_leva_tese_de_verdade(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    negada = "Sem repercussão geral (lista de teses)"
    com = "Com repercussão geral (lista de teses)"
    _registrar(conexao, pasta, "STF:TEMA_RG:7", "Texto da negativa.", situacao=negada)
    _registrar(conexao, pasta, "STF:TEMA_RG:8", "Não foi fixada tese.", situacao=com)
    _registrar(conexao, pasta, "STF:TEMA_RG:9", "Tese antiga.", situacao=com)
    time.sleep(0.01)
    _registrar(conexao, pasta, "STF:TEMA_RG:9", "Tese nova.", situacao=com)
    resultado = exportacao.exportar_pandora(conexao, pasta, AGORA)
    por_nome = {
        a.name.rsplit("_v", 1)[0]: _cabecalho(a)
        for a in sorted((resultado.caminho / "raw" / "legal_case").glob("STF_TEMA_RG_[78]*"))
    }
    sete, oito = por_nome["STF_TEMA_RG_7"], por_nome["STF_TEMA_RG_8"]
    for chave in ("binding_thesis_text", "precedent_hierarchy", "precedent_status"):
        assert chave not in sete
    assert "precedent_hierarchy" in {p["campo"] for p in sete["source_metadata"]["perdas"]}
    assert sete["source_metadata"]["rotulo"] == "Repercussão geral negada"
    assert "binding_thesis_text" not in oito and "precedent_hierarchy" in oito
    assert oito["source_metadata"]["conta_como_vinculante"] is False

    antiga, nova = [
        _cabecalho(a)
        for a in sorted((resultado.caminho / "raw" / "legal_case").glob("STF_TEMA_RG_9_*"))
    ]
    assert nova["binding_thesis_text"] == "Tese nova."
    assert nova["source_metadata"]["conta_como_vinculante"] is True
    for chave in ("fonte_nome", "sitio", "url_pagina", "capturado_em_brasilia", "conferido_em"):
        assert nova["source_metadata"][chave]
    assert antiga["source_metadata"]["versao_vigente"] is False
    assert antiga["source_metadata"]["conta_como_vinculante"] is False
    assert antiga["source_metadata"]["conferido_em"] is None
    assert antiga["source_metadata"]["capturado_em"] < nova["source_metadata"]["capturado_em"]


@pytest.mark.parametrize("tipo", ["TESE", "QUESTAO"])
def test_superado_no_texto_so_enquanto_o_texto_for_o_mesmo(
    banco: tuple[sqlite3.Connection, Path], monkeypatch: pytest.MonkeyPatch, tipo: str
) -> None:
    conexao, pasta = banco
    ext = "TJSP:IRDR:1"
    _registrar(conexao, pasta, ext, "Tese. (Tese superada.)", tipo, "Situação inventada")
    antes = _linhas(conexao, pasta)[ext]
    tabela = {**leitura._tabela_sem_tese(), "superados": {(ext, antes["sha256_texto"]): "x"}}
    monkeypatch.setattr(leitura, "_tabela_sem_tese", lambda: tabela)
    linha = _linhas(conexao, pasta)[ext]
    assert linha["situacao"] == {
        **antes["situacao"],
        "convertida": "superado",
        "rotulo": "Superado",
    }
    assert linha["conta_como_vinculante"] is False and linha["motivo_sem_tese"] is None
    _registrar(conexao, pasta, ext, "Tese nova.", situacao="Situação inventada")
    assert _linhas(conexao, pasta)[ext]["situacao"]["rotulo"] == antes["situacao"]["rotulo"]


def test_relevancia_negada_que_transita_em_julgado(
    banco: tuple[sqlite3.Connection, Path],
) -> None:
    conexao, pasta = banco
    negada = "Não cabimento do recurso especial, com fixação de tese negativa"
    for ext, situacoes in (
        ("STJ:RESP_RELEVANCIA:8", (negada, "Trânsito em Julgado")),
        ("STJ:RESP_RELEVANCIA:9", ("Trânsito em Julgado",)),
    ):
        for situacao in situacoes:
            _registrar(conexao, pasta, ext, "Tese inventada.", situacao=situacao)
            time.sleep(0.01)
    linhas = _linhas(conexao, pasta)
    oito, nove = linhas["STJ:RESP_RELEVANCIA:8"], linhas["STJ:RESP_RELEVANCIA:9"]
    assert oito["situacao"]["literal"] == nove["situacao"]["literal"] == "Trânsito em Julgado"
    assert (oito["efeito"], oito["conta_como_vinculante"]) == (None, False)
    assert oito["situacao"]["rotulo"] == "Relevância negada"
    assert nove["conta_como_vinculante"] is True


def test_respostas_da_ia_nao_saem_na_entrega(banco: tuple[sqlite3.Connection, Path]) -> None:
    conexao, pasta = banco
    exec_id = _registrar(conexao, pasta, "TJSC:SUMULA:1", "Texto inventado.")
    ontem = datetime(2026, 1, 1, tzinfo=UTC)
    antes = exportacao.exportar_canonico(conexao, pasta, ontem)
    for tipo in ("CLASSIFICACAO", "REVISAO_HUMANA"):
        dados = {"legal_category_2": ["trabalho"], "nota": "inventada"}
        registro.gravar_evento(conexao, tipo, dados, exec_id, external_id="TJSC:SUMULA:1")
        conexao.commit()
        depois = exportacao.exportar_canonico(conexao, pasta, se_mudou=True)
        # a classificação não muda a entrega; os outros eventos continuam nela
        assert depois.mudou is (tipo == "REVISAO_HUMANA")
        assert (depois.caminho == antes.caminho) is (tipo == "CLASSIFICACAO")
    linhas = map(json.loads, depois.caminho.read_text(encoding="utf-8").splitlines())
    (linha,) = [x for x in linhas if x["external_id"] == "TJSC:SUMULA:1"]
    tipos = [e["tipo"] for e in linha["eventos"]]
    assert "CLASSIFICACAO" not in tipos and "REVISAO_HUMANA" in tipos and "COLETA" in tipos


def test_puil_vai_para_o_pandora_como_tese_sem_nivel(
    banco: tuple[sqlite3.Connection, Path],
) -> None:
    conexao, pasta = banco
    _registrar(conexao, pasta, "STJ:PUIL:9", "Tese inventada de PUIL.")
    linha = _linhas(conexao, pasta)["STJ:PUIL:9"]
    assert linha["pandora"]["legal_case_type"] == "tese"
    assert linha["pandora"]["precedent_hierarchy"] is None
    assert linha["conta_como_vinculante"] is False
    resultado = exportacao.exportar_pandora(conexao, pasta, AGORA)
    (arquivo,) = (resultado.caminho / "raw" / "legal_case").glob("STJ_PUIL_9_*.txt")
    texto = arquivo.read_text(encoding="utf-8")
    assert 'legal_case_type: "tese"' in texto and "\nprecedent_hierarchy:" not in texto
