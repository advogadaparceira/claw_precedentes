import json
import os
import signal
import sqlite3
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import ClassVar

import httpx
import pytest

from claw_precedentes import classificacao, cli, execucao, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.comum.llm.falso import ProvedorFalso
from claw_precedentes.config import Config
from claw_precedentes.ia import ollama, porteiro_cliente
from claw_precedentes.ia.porteiro_cliente import SemVez
from claw_precedentes.vocabulario import ValorForaDoVocabulario, ler_json, publico_ou_privado

TEXTO = "É devido o adicional noturno ao servidor público. Texto inventado."


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[tuple[sqlite3.Connection, Path, str]]:
    caminho = tmp_path / cli.NOME_BANCO
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    exec_id = execucao.iniciar(conexao, "coleta", "fonte-teste")
    pedido = httpx.Request("GET", "https://exemplo.invalid/p")
    resposta = httpx.Response(200, content=b"x", request=pedido)
    captura = guardar(conexao, tmp_path, "fonte-teste", str(pedido.url), resposta, exec_id)
    enunciado = registro.Enunciado("TJSC:SUMULA:1", "TJSC", "SUMULA", None, "1", "fonte-teste")
    registro.registrar_versao(
        conexao, tmp_path, enunciado, TEXTO, "ENUNCIADO", {}, captura.id, exec_id
    )
    conexao.commit()
    yield conexao, tmp_path, exec_id
    conexao.close()


def _resposta(**campos: object) -> str:
    base: dict[str, object] = {
        "legal_category_2": ["administrativo"],
        "trecho": "É devido o adicional noturno ao servidor público.",
        "confianca": 0.9,
    }
    base.update(campos)
    return json.dumps(base, ensure_ascii=False)


def test_classificacao_valida_grava(banco: tuple[sqlite3.Connection, Path, str]) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    provedor = ProvedorFalso([_resposta()], identificador="ollama:falso")
    resultado = classificacao.classificar(conexao, provedor, alvo, exec_id)
    assert resultado is not None and resultado.categorias_2 == ["administrativo"]
    linha = conexao.execute(
        "SELECT modelo, prompt_versao, confianca, campos_json FROM classificacao"
    ).fetchone()
    assert tuple(linha)[:3] == ("ollama:falso", "cls_v2", 0.9)
    esperado = {
        "legal_category_1": "publico",
        "legal_category_1_origem": "tabela",
        "legal_category_2": ["administrativo"],
    }
    assert json.loads(linha[3]) == esperado
    evento = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'CLASSIFICACAO'"
        ).fetchone()[0]
    )
    assert evento["aceita"] is True
    assert {k: evento[k] for k in esperado} == esperado
    assert "legal_category_1" not in provedor.chamadas[0]
    assert "legal_category_1" not in json.dumps(classificacao.SCHEMA)
    assert "Enunciado:\n" + TEXTO in provedor.chamadas[0]


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        ({"legal_category_2": ["inventado"]}, "legal_category_2 fora"),
        ({"legal_category_2": ["saude", "administrativo"]}, "legal_category_2 fora"),
        ({"legal_category_2": []}, "legal_category_2 inválida"),
        ({"trecho": "frase que não está no texto"}, "trecho não está"),
        ({"confianca": 1.5}, "confianca fora"),
    ],
)
def test_resposta_invalida_e_rejeitada(
    banco: tuple[sqlite3.Connection, Path, str], campos: dict[str, object], motivo: str
) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    provedor = ProvedorFalso([_resposta(**campos)])
    assert classificacao.classificar(conexao, provedor, alvo, exec_id) is None
    assert conexao.execute("SELECT COUNT(*) FROM classificacao").fetchone()[0] == 0
    evento = json.loads(
        conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'CLASSIFICACAO'"
        ).fetchone()[0]
    )
    assert evento["aceita"] is False and motivo in evento["motivo"]


def test_area_secundaria_fora_da_lista_e_descartada(
    banco: tuple[sqlite3.Connection, Path, str],
) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    provedor = ProvedorFalso([_resposta(legal_category_2=["administrativo", "rural", "trabalho"])])
    resultado = classificacao.classificar(conexao, provedor, alvo, exec_id)
    assert resultado is not None
    assert resultado.categorias_2 == ["administrativo", "trabalho"]
    (campos,) = conexao.execute("SELECT campos_json FROM classificacao").fetchone()
    assert json.loads(campos)["areas_descartadas"] == ["rural"]


def _recusada(
    conexao: sqlite3.Connection, versao_id: int, prompt: str, areas: list[str], **campos: object
) -> None:
    registro.gravar_evento(
        conexao,
        "CLASSIFICACAO",
        {
            "versao_id": versao_id,
            "modelo": "ollama:falso",
            "prompt_versao": prompt,
            "aceita": False,
            "motivo": campos.pop("motivo", f"legal_category_2 fora do vocabulário: {areas}"),
            "resposta": _resposta(legal_category_2=areas, **campos),
        },
        None,
    )


def test_revalidar_prefere_a_segunda_e_nao_repete(
    banco: tuple[sqlite3.Connection, Path, str],
) -> None:
    conexao, pasta, exec_id = banco
    _mais_textos(conexao, pasta, exec_id, 6)
    v = {a.external_id[-1]: a.versao_id for a in classificacao.alvos(conexao, pasta)}
    um, dois = classificacao.PROMPT_VERSAO, classificacao.PROMPT_SEGUNDA
    # 1: as duas servem, vale a segunda
    _recusada(conexao, v["1"], um, ["trabalho", "rural"])
    _recusada(conexao, v["1"], dois, ["administrativo", "saude"])
    # 2: a segunda ainda não serve, vale a primeira
    _recusada(conexao, v["2"], um, ["trabalho", "rural"])
    _recusada(conexao, v["2"], dois, ["saude"])
    # 3: a área passaria, o trecho não
    _recusada(conexao, v["3"], um, ["rural"])
    _recusada(conexao, v["3"], dois, ["trabalho", "rural"], trecho="não está no texto")
    # 4: recusada por outro motivo; 5: ainda sem a segunda tentativa
    _recusada(conexao, v["4"], um, ["trabalho"], motivo="trecho ausente")
    _recusada(conexao, v["4"], dois, ["trabalho"], motivo="trecho ausente")
    _recusada(conexao, v["5"], um, ["trabalho", "rural"])
    conexao.commit()
    antigos = conexao.execute("SELECT * FROM evento ORDER BY id").fetchall()

    def revalidar() -> dict[str, int]:
        todos = classificacao.alvos(conexao, pasta)
        return classificacao.revalidar(conexao, "ollama:falso", todos, exec_id)

    assert revalidar() == {"recusados_duas_vezes": 4, "revalidadas": 2, "continuam_recusados": 2}
    linhas = conexao.execute(
        "SELECT versao_id, prompt_versao, campos_json FROM classificacao ORDER BY versao_id"
    ).fetchall()
    assert [(n, p) for n, p, _ in linhas] == [(v["1"], dois), (v["2"], um)]
    campos = json.loads(linhas[0][2])
    assert campos["legal_category_2"] == ["administrativo"]
    assert campos["areas_descartadas"] == ["saude"]
    assert campos["revalidada"] is True and campos["evento_de_origem"]
    novos = conexao.execute("SELECT * FROM evento ORDER BY id").fetchall()
    assert [tuple(e) for e in novos[: len(antigos)]] == [tuple(e) for e in antigos]
    assert revalidar()["revalidadas"] == 0


def test_publico_privado_vem_da_primeira_area_e_nao_da_ia() -> None:
    resposta = _resposta(legal_category_1="público", legal_category_2=["trabalho", "tributario"])
    assert classificacao.validar(resposta, TEXTO).categoria_1 == "privado"


def test_toda_area_esta_na_tabela_uma_vez() -> None:
    tabela = ler_json("area_publico_privado")["areas"]
    codigos = [linha["codigo"] for linha in tabela]
    assert sorted(codigos) == sorted(v["codigo"] for v in ler_json("legal_category_2")["valores"])
    assert len(codigos) == len(set(codigos)) == 46
    assert {linha["legal_category_1"] for linha in tabela} == {"publico", "privado"}
    assert sum(linha["legal_category_1"] == "publico" for linha in tabela) == 16
    assert publico_ou_privado("trabalho") == "privado"
    with pytest.raises(ValorForaDoVocabulario):
        publico_ou_privado("inventada")


@pytest.mark.parametrize(("ruins", "freada"), [(2, False), (3, True)])
def test_freio_do_acervo(
    banco: tuple[sqlite3.Connection, Path, str],
    monkeypatch: pytest.MonkeyPatch,
    ruins: int,
    freada: bool,
) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    for n in range(2, 14):
        enunciado = registro.Enunciado(f"TJSC:SUMULA:{n}", "TJSC", "SUMULA", None, str(n), "f")
        registro.registrar_versao(
            conexao, pasta, enunciado, TEXTO, "ENUNCIADO", {}, _captura(conexao), exec_id
        )
    fila = [a for a in classificacao.alvos(conexao, pasta) if a != alvo]
    monkeypatch.setattr(classificacao, "FREIO_ITENS", 10)
    monkeypatch.setattr(classificacao, "FREIO_REJEITADAS", 0.2)
    respostas = ["sem json"] * ruins + [_resposta()] * (12 - ruins)

    def rodar(com_freio: bool) -> classificacao.Rodada:
        provedor = ProvedorFalso(list(respostas), identificador="ollama:freio")
        return classificacao.classificar_fila(conexao, provedor, fila, exec_id, _Vez, com_freio)

    primeira = rodar(com_freio=True)
    assert primeira.freada is freada
    assert len(primeira.respostas) == (10 if freada else 12)
    if freada:
        # a próxima rodada também não anda; a amostra não usa o freio
        assert rodar(com_freio=True).respostas == []
        assert len(rodar(com_freio=False).respostas) == 12


def _captura(conexao: sqlite3.Connection) -> int:
    return int(conexao.execute("SELECT id FROM captura").fetchone()[0])


def test_amostra_reprodutivel(banco: tuple[sqlite3.Connection, Path, str]) -> None:
    conexao, pasta, _ = banco
    todos = classificacao.alvos(conexao, pasta)
    assert classificacao.amostra(todos, 50) == classificacao.amostra(list(reversed(todos)), 50)


class _Vez:
    """Vez de mentira: manda devolver depois de cada item."""

    def __enter__(self) -> "_Vez":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def deve_devolver(self) -> bool:
        return True


def test_sem_a_vez_no_meio_continua_do_proximo(
    banco: tuple[sqlite3.Connection, Path, str],
) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    pedidos: list[int] = []

    def pedir_vez() -> _Vez:
        pedidos.append(1)
        if len(pedidos) > 1:
            raise SemVez("vez_nao_veio", "modelo")
        return _Vez()

    provedor = ProvedorFalso([_resposta()], identificador="ollama:novo")
    rodada = classificacao.classificar_fila(conexao, provedor, [alvo, alvo], exec_id, pedir_vez)
    assert len(rodada.respostas) == 1 and rodada.sem_vez is not None
    versao = classificacao.PROMPT_VERSAO
    assert classificacao.feitos(conexao, "ollama:novo", versao) == {alvo.versao_id}
    # resposta de outro modelo com o mesmo prompt não conta como feita
    assert classificacao.feitos(conexao, "ollama:outro", versao) == set()


def test_rejeitada_conta_como_feita(banco: tuple[sqlite3.Connection, Path, str]) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    provedor = ProvedorFalso(["sem json"], identificador="ollama:novo")
    assert classificacao.classificar(conexao, provedor, alvo, exec_id) is None
    versao = classificacao.PROMPT_VERSAO
    assert classificacao.feitos(conexao, "ollama:novo", versao) == {alvo.versao_id}
    assert classificacao.feitos(conexao, "ollama:novo", "cls_outro") == set()


def test_alvos_dos_pares(banco: tuple[sqlite3.Connection, Path, str]) -> None:
    conexao, pasta, _ = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    pares = [(alvo.external_id, alvo.versao_id)]
    assert classificacao.alvos_dos_pares(conexao, pasta, pares) == [alvo]
    with pytest.raises(ValueError, match="não há a versão 999"):
        classificacao.alvos_dos_pares(conexao, pasta, [(alvo.external_id, 999)])


class _ProvedorDoComando(ProvedorFalso):
    """No lugar do ``ProvedorOllama`` no comando: digest errado, Ollama fechado, interrupção."""

    digest_errado = False
    fechado = False
    respostas_do_comando: ClassVar[list[str]] = []
    sinal: int | None = None

    def __init__(self, *_: object) -> None:
        respostas = self.respostas_do_comando or [_resposta()] * 3
        super().__init__(list(respostas), identificador="ollama:comando")

    def conferir_modelo(self) -> None:
        if self.fechado:
            raise httpx.ConnectError("recusado")
        if self.digest_errado:
            raise ollama.ModeloDiferente("digest esperado x, achado y")

    def gerar(self, prompt: str, schema: Mapping[str, object] | None = None) -> str:
        if self.sinal is not None and self.chamadas:
            os.kill(os.getpid(), self.sinal)
        return super().gerar(prompt, schema)

    def fechar(self) -> None:
        return None


@pytest.fixture
def comando(
    banco: tuple[sqlite3.Connection, Path, str], monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, list[bool]]:
    """Linha de comando sobre o banco de teste; a lista diz se cada pedido de vez é aceito."""
    conexao, pasta, _ = banco
    conexao.commit()
    config = Config(pasta, "robo@exemplo.invalid", 0, 0, 1, "INFO")
    monkeypatch.setattr(cli, "carregar_config", lambda: config)
    monkeypatch.setattr(cli, "configurar_log", lambda config: None)
    monkeypatch.setattr(ollama, "ProvedorOllama", _ProvedorDoComando)
    vezes: list[bool] = []

    def vez_do_modelo(modelo: str, *, porta: int, projeto: str) -> _Vez:
        assert (modelo, porta, projeto) == ("gemma4:12b-mlx", 11434, "claw_precedentes")
        if not vezes.pop(0):
            raise SemVez("vez_nao_veio", modelo, {"projeto": "outro", "modelo": "m"})
        return _Vez()

    monkeypatch.setattr(porteiro_cliente, "vez_do_modelo", vez_do_modelo)
    return pasta, vezes


def test_comando_sem_a_vez_avisa_e_continua_depois(
    comando: tuple[Path, list[bool]], capsys: pytest.CaptureFixture[str]
) -> None:
    pasta, vezes = comando
    vezes.append(False)
    assert cli.main(["classificar", "amostra"]) == 3
    aviso = capsys.readouterr().err
    assert "SEM A VEZ:" in aviso and "com a vez: outro" in aviso
    assert "feitos: 0; faltam: 1; para continuar: uv run python -m" in aviso
    assert "classificar amostra --tamanho 50" in aviso
    vezes.append(True)
    assert cli.main(["classificar", "amostra"]) == 0
    # já feito: a fila está vazia e a vez nem é pedida
    relatorio = max((pasta / "relatorios").glob("classificacao_amostra_*.json"))
    capsys.readouterr()
    assert cli.main(["classificar", "amostra", "--do-relatorio", str(relatorio)]) == 0
    contagens = json.loads(capsys.readouterr().out.splitlines()[0])
    assert (contagens["alvos"], contagens["ja_feitos"], contagens["faltam"]) == (1, 1, 0)


def test_comando_com_outro_digest_nao_roda(
    comando: tuple[Path, list[bool]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(_ProvedorDoComando, "digest_errado", True)
    assert cli.main(["classificar", "amostra"]) == 2
    assert "achado y" in capsys.readouterr().err
    assert cli.main(["classificar", "acervo", "--do-relatorio", "x"]) == 2


def _mais_textos(conexao: sqlite3.Connection, pasta: Path, exec_id: str, ate: int) -> None:
    for n in range(2, ate + 1):
        enunciado = registro.Enunciado(f"TJSC:SUMULA:{n}", "TJSC", "SUMULA", None, str(n), "f")
        registro.registrar_versao(
            conexao, pasta, enunciado, TEXTO, "ENUNCIADO", {}, _captura(conexao), exec_id
        )
    conexao.commit()


def _ultimo_fim(pasta: Path) -> tuple[str, str | None, dict[str, object]]:
    conexao = abrir(pasta / cli.NOME_BANCO)
    try:
        fase, erro, contagens = conexao.execute(
            "SELECT fase, erro, contagens_json FROM execucao_evento"
            " WHERE modulo = 'classificacao' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    finally:
        conexao.close()
    return fase, erro, json.loads(contagens)


def test_comando_revalidar_nao_chama_a_ia(
    comando: tuple[Path, list[bool]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Ollama fechado e nenhuma vez combinada: qualquer uso dos dois falharia
    monkeypatch.setattr(_ProvedorDoComando, "fechado", True)
    assert cli.main(["classificar", "revalidar"]) == 0
    contagens = json.loads(capsys.readouterr().out)
    assert contagens == {"recusados_duas_vezes": 0, "revalidadas": 0, "continuam_recusados": 0}
    fase, erro, _ = _ultimo_fim(comando[0])
    assert (fase, erro) == ("CONCLUIDA", None)


@pytest.mark.parametrize(("limite_s", "feitas"), [(60, 2), (25, 1)])
def test_espera_a_vez_e_retoma_ate_o_limite(
    banco: tuple[sqlite3.Connection, Path, str], limite_s: float, feitas: int
) -> None:
    conexao, pasta, exec_id = banco
    _mais_textos(conexao, pasta, exec_id, 2)
    fila = classificacao.alvos(conexao, pasta)
    # a vez vem, é devolvida no meio, falta duas vezes e volta
    vezes = [True, False, False, True]
    dormidas: list[float] = []

    def pedir_vez() -> _Vez:
        if not vezes.pop(0):
            raise SemVez("vez_nao_veio", "modelo")
        return _Vez()

    espera = classificacao.Espera(10, limite_s, dormidas.append, iter(range(0, 1000, 3)).__next__)
    provedor = ProvedorFalso([_resposta()] * 2, identificador="ollama:espera")
    rodada = classificacao.classificar_fila(
        conexao, provedor, fila, exec_id, pedir_vez, espera=espera
    )
    assert len(rodada.respostas) == feitas
    assert (rodada.sem_vez is None) is (feitas == 2)
    # cada falta custa os 3 s do pedido e os 10 s da espera; com 25 s só cabe uma espera
    assert dormidas == ([10, 10] if feitas == 2 else [10])


@pytest.mark.parametrize(
    ("ruim", "regra"),
    [
        (_resposta(trecho="Trecho que não existe."), "letra por letra"),
        (_resposta(legal_category_2=["prescrição"]), "só as áreas da lista"),
        ("sem json", "só com o JSON pedido"),
    ],
)
def test_segunda_tentativa_diz_o_motivo_e_a_regra(
    banco: tuple[sqlite3.Connection, Path, str], ruim: str, regra: str
) -> None:
    conexao, pasta, exec_id = banco
    (alvo,) = classificacao.alvos(conexao, pasta)
    provedor = ProvedorFalso([ruim, _resposta()], identificador="ollama:novo")
    assert classificacao.classificar(conexao, provedor, alvo, exec_id) is None
    recusas = classificacao.recusadas(conexao, "ollama:novo")
    assert list(recusas) == [alvo.versao_id]
    motivo = recusas[alvo.versao_id]
    assert classificacao.classificar(conexao, provedor, alvo, exec_id, motivo) is not None
    primeiro, segundo = provedor.chamadas
    assert segundo.startswith(primeiro)
    frase = segundo.removeprefix(primeiro)
    assert motivo in frase and regra in frase and frase.count("\n") == 1
    linha = conexao.execute("SELECT prompt_versao FROM classificacao").fetchall()
    assert [v for (v,) in linha] == ["cls_v2_r2"]
    assert classificacao.recusadas(conexao, "ollama:novo") == {}


def test_comando_segunda_tentativa_uma_vez_so(
    comando: tuple[Path, list[bool]],
    banco: tuple[sqlite3.Connection, Path, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pasta, vezes = comando
    _mais_textos(banco[0], pasta, banco[2], 3)
    monkeypatch.setattr(
        _ProvedorDoComando,
        "respostas_do_comando",
        # três textos na fila principal, dois recusados; na segunda, um resolve e um não
        [_resposta(), "sem json", "sem json", _resposta(), "sem json"],
    )
    vezes += [True] * 9
    assert cli.main(["classificar", "acervo"]) == 0
    fase, _, contagens = _ultimo_fim(pasta)
    assert fase == "CONCLUIDA"
    assert (contagens["aceitas"], contagens["rejeitadas"], contagens["faltam"]) == (1, 2, 0)
    assert contagens["segunda_tentativa"] == {"aceitas": 1, "rejeitadas": 1}
    assert contagens["faltam_na_segunda"] == 0
    # não há terceira tentativa
    assert cli.main(["classificar", "acervo"]) == 0
    assert _ultimo_fim(pasta)[2]["segunda_tentativa"] == {"aceitas": 0, "rejeitadas": 0}


def test_comando_maximo_continua_de_onde_parou(
    comando: tuple[Path, list[bool]], banco: tuple[sqlite3.Connection, Path, str]
) -> None:
    pasta, vezes = comando
    _mais_textos(banco[0], pasta, banco[2], 5)
    vezes += [True] * 9
    assert cli.main(["classificar", "acervo", "--maximo", "2"]) == 0
    contagens = _ultimo_fim(pasta)[2]
    assert (contagens["ja_feitos"], contagens["aceitas"], contagens["faltam"]) == (0, 2, 3)
    assert cli.main(["classificar", "acervo", "--maximo", "1"]) == 0
    contagens = _ultimo_fim(pasta)[2]
    assert (contagens["ja_feitos"], contagens["aceitas"], contagens["faltam"]) == (2, 1, 2)
    assert cli.main(["classificar", "acervo", "--maximo", "0"]) == 2


def test_comando_acervo_desiste_no_limite(
    comando: tuple[Path, list[bool]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    pasta, vezes = comando
    config = Config(pasta, "x", 0, 0, 1, "INFO", classificacao_limite_horas=0)
    monkeypatch.setattr(cli, "carregar_config", lambda: config)
    vezes.append(False)
    assert cli.main(["classificar", "acervo"]) == 3
    assert "faltam: 1" in capsys.readouterr().err
    assert "sem_a_vez" in _ultimo_fim(pasta)[2]


@pytest.mark.parametrize("sinal", [signal.SIGINT, signal.SIGTERM])
def test_interrupcao_grava_o_fim_e_devolve_a_vez(
    comando: tuple[Path, list[bool]],
    banco: tuple[sqlite3.Connection, Path, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sinal: int,
) -> None:
    pasta, vezes = comando
    _mais_textos(banco[0], pasta, banco[2], 3)
    devolvidas: list[int] = []
    monkeypatch.setattr(_Vez, "__exit__", lambda *_: devolvidas.append(1))
    monkeypatch.setattr(_ProvedorDoComando, "sinal", sinal)
    vezes += [True] * 9
    antes = signal.getsignal(signal.SIGTERM)
    assert cli.main(["classificar", "acervo"]) == 130
    assert signal.getsignal(signal.SIGTERM) is antes
    fase, erro, contagens = _ultimo_fim(pasta)
    assert fase == "ERRO" and (erro or "").startswith("interrompida")
    assert (contagens["aceitas"], contagens["faltam"]) == (1, 2)
    assert len(devolvidas) == 2  # uma na devolução comum, outra na interrupção
    assert "INTERROMPIDA" in capsys.readouterr().err
    assert banco[0].execute("SELECT COUNT(*) FROM classificacao").fetchone()[0] == 1


def test_ollama_fechado_pula_e_deixa_registro(
    comando: tuple[Path, list[bool]], monkeypatch: pytest.MonkeyPatch
) -> None:
    pasta, _ = comando
    monkeypatch.setattr(_ProvedorDoComando, "fechado", True)
    assert cli.main(["classificar", "acervo"]) == cli.SAIDA_OLLAMA_FECHADO
    fase, erro, _ = _ultimo_fim(pasta)
    assert fase == "ERRO" and (erro or "").startswith("pulada: o Ollama está fechado")
