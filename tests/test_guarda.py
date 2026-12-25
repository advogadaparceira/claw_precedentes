"""Garante que dado real, caminho de máquina ou segredo não entram no repositório.

Única exceção ao caminho de máquina: a cópia exata do cliente do porteiro, conferida pelo sha256
registrado em ``VERSOES_COPIADAS.toml`` (brief 039).
"""

import hashlib
import re
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
IGNORADAS = {"dados", ".git", ".venv", ".mypy_cache", ".pytest_cache", ".ruff_cache", "__pycache__"}
EXTENSOES_DADO = {".db", ".sqlite", ".xlsx", ".csv"}
CAMINHO_MAQUINA = re.compile(r"/Users/|/home/")
SEGREDO = re.compile(r"client_secret|token\s*=|password", re.IGNORECASE)
ESTE_ARQUIVO = Path(__file__).resolve()
CLIENTE_DO_PORTEIRO = Path("src/claw_precedentes/ia/porteiro_cliente.py")
VERSOES = Path("src/claw_precedentes/comum/VERSOES_COPIADAS.toml")


def _arquivos(raiz: Path) -> list[Path]:
    saida = []
    for caminho in raiz.rglob("*"):
        partes = set(caminho.relative_to(raiz).parts)
        if caminho.is_file() and not partes & IGNORADAS:
            saida.append(caminho)
    return saida


def _copia_exata(raiz: Path, caminho: Path) -> bool:
    """O arquivo é o cliente do porteiro, no lugar certo e com o sha256 registrado."""
    if caminho.relative_to(raiz) != CLIENTE_DO_PORTEIRO or not (raiz / VERSOES).is_file():
        return False
    versoes = tomllib.loads((raiz / VERSOES).read_text(encoding="utf-8"))
    registrado = versoes.get("porteiro_cliente", {}).get("sha256")
    return bool(registrado == hashlib.sha256(caminho.read_bytes()).hexdigest())


def _achados(raiz: Path) -> list[str]:
    """Arquivos com caminho de máquina (fora da exceção) ou com segredo."""
    achados = []
    for caminho in _arquivos(raiz):
        if caminho.suffix == ".md" or caminho.resolve() == ESTE_ARQUIVO:
            continue
        try:
            texto = caminho.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        com_caminho = CAMINHO_MAQUINA.search(texto) and not _copia_exata(raiz, caminho)
        if com_caminho or SEGREDO.search(texto):
            achados.append(caminho.relative_to(raiz).as_posix())
    return achados


def test_sem_arquivo_de_dado_fora_das_fixtures() -> None:
    fixtures = RAIZ / "tests" / "fixtures"
    proibidos = [
        str(c.relative_to(RAIZ))
        for c in _arquivos(RAIZ)
        if c.suffix.lower() in EXTENSOES_DADO and fixtures not in c.parents
    ]
    assert proibidos == []


def test_sem_caminho_de_maquina_nem_segredo() -> None:
    assert _achados(RAIZ) == []


def _montar(raiz: Path, conteudo: str, registrado: str | None, onde: Path) -> None:
    for relativo in (onde, VERSOES):
        (raiz / relativo).parent.mkdir(parents=True, exist_ok=True)
    (raiz / onde).write_text(conteudo, encoding="utf-8")
    linhas = "" if registrado is None else f'[porteiro_cliente]\nsha256 = "{registrado}"\n'
    (raiz / VERSOES).write_text(linhas, encoding="utf-8")


def test_excecao_so_para_a_copia_exata_do_cliente_do_porteiro(tmp_path: Path) -> None:
    original = 'PORTEIRO = "/Users/inventado/porteiro"\n'
    sha = hashlib.sha256(original.encode()).hexdigest()
    com_segredo = original + 'password = "inventada"\n'
    outra_pasta = CLIENTE_DO_PORTEIRO.with_name("outro.py")
    casos = [
        ("exata", original, sha, CLIENTE_DO_PORTEIRO, False),
        ("um caractere a mais", original + " ", sha, CLIENTE_DO_PORTEIRO, True),
        ("sem registro", original, None, CLIENTE_DO_PORTEIRO, True),
        ("em outro lugar", original, sha, outra_pasta, True),
        (
            "com segredo",
            com_segredo,
            hashlib.sha256(com_segredo.encode()).hexdigest(),
            CLIENTE_DO_PORTEIRO,
            True,
        ),
    ]
    for nome, conteudo, registrado, onde, reprovado in casos:
        raiz = tmp_path / nome
        _montar(raiz, conteudo, registrado, onde)
        assert _achados(raiz) == ([onde.as_posix()] if reprovado else []), nome
    vazia = tmp_path / "sem arquivo de versões"
    _montar(vazia, original, sha, CLIENTE_DO_PORTEIRO)
    (vazia / VERSOES).unlink()
    assert _achados(vazia) == [CLIENTE_DO_PORTEIRO.as_posix()]
