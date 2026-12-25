import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path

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
    """No lugar do ``ProvedorOllama`` no comando: digest certo ou errado."""

    digest_errado = False

    def __init__(self, *_: object) -> None:
        super().__init__([_resposta()] * 3, identificador="ollama:comando")

    def conferir_modelo(self) -> None:
        if self.digest_errado:
            raise ollama.ModeloDiferente("digest esperado x, achado y")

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
