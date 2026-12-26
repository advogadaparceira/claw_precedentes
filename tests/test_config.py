from pathlib import Path

import pytest

from claw_precedentes.config import ConfigInvalida, carregar_config, validar


def test_exemplo_carrega() -> None:
    config = carregar_config()
    assert config.contato_robo
    assert config.intervalo_min_s <= config.intervalo_max_s
    assert config.pasta_dados.name == "dados"


def test_pasta_relativa_vira_absoluta(tmp_path: Path) -> None:
    config = validar({"contato_robo": "x@y.invalid"}, tmp_path)
    assert config.pasta_dados == tmp_path / "dados"
    assert config.tentativas == 3


@pytest.mark.parametrize(
    "dados",
    [
        {},
        {"contato_robo": "  "},
        {"contato_robo": "x", "intervalo_min_s": 6, "intervalo_max_s": 5},
        {"contato_robo": "x", "tentativas": 0},
        {"contato_robo": "x", "nivel_log": "VERBOSO"},
        {"contato_robo": "x", "intervalo_min_s": -1},
    ],
)
def test_valores_invalidos(dados: dict[str, object]) -> None:
    with pytest.raises(ConfigInvalida):
        validar(dados)


def test_intervalo_por_dominio_do_exemplo() -> None:
    import tomllib

    raiz = Path(__file__).parents[1]
    with (raiz / "config" / "config_exemplo.toml").open("rb") as f:
        config = validar(tomllib.load(f), raiz)
    assert config.intervalo_de("www.tst.jus.br") == (10.0, 15.0)
    assert config.intervalo_de("www.tjsp.jus.br") == (2.0, 5.0)


def test_intervalo_do_stf_so_aumenta() -> None:
    dominio = "portal.stf.jus.br"
    assert validar({"contato_robo": "x"}).intervalo_de(dominio) == (10.0, 15.0)
    for configurado, esperado in (((2, 5), (10.0, 15.0)), ((20, 30), (20.0, 30.0))):
        tabela = {dominio: {"intervalo_min_s": configurado[0], "intervalo_max_s": configurado[1]}}
        config = validar({"contato_robo": "x", "intervalo_por_dominio": tabela})
        assert config.intervalo_de(dominio) == esperado
    geral = {"contato_robo": "x", "intervalo_min_s": 12, "intervalo_max_s": 40}
    assert validar(geral).intervalo_de(dominio) == (12.0, 40.0)


@pytest.mark.parametrize(
    "tabela",
    [
        "não é tabela",
        {"x.invalid": {"intervalo_min_s": 5}},
        {"x.invalid": {"intervalo_min_s": 9, "intervalo_max_s": 5}},
        {"x.invalid": {"intervalo_min_s": -1, "intervalo_max_s": 5}},
    ],
)
def test_intervalo_por_dominio_invalido(tabela: object) -> None:
    with pytest.raises(ConfigInvalida):
        validar({"contato_robo": "x", "intervalo_por_dominio": tabela})


def test_espera_da_classificacao() -> None:
    padrao = validar({"contato_robo": "x"})
    assert (padrao.classificacao_espera_min, padrao.classificacao_limite_horas) == (10, 8)
    tabela = {"espera_min": 1.5, "limite_horas": 0}
    config = validar({"contato_robo": "x", "classificacao": tabela})
    assert (config.classificacao_espera_min, config.classificacao_limite_horas) == (1.5, 0)


@pytest.mark.parametrize("tabela", ["texto", {"espera_min": 0}, {"limite_horas": -1}])
def test_espera_da_classificacao_invalida(tabela: object) -> None:
    with pytest.raises(ConfigInvalida):
        validar({"contato_robo": "x", "classificacao": tabela})
