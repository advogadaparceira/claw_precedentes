"""A página certa é achada pelo número, pelo processo ou pelo assunto, nessa ordem."""

from claw_precedentes.verificacao import busca
from claw_precedentes.verificacao.comparacao import NoBanco
from claw_precedentes.verificacao.paginas import Item
from claw_precedentes.verificacao.suspeitas import SEM_TESE, Suspeita
from tests.verificacao.apoio import QUESTAO, item

RUIDO = [item(f"https://conjur.com.br/2026-out-01/assunto-qualquer-{i}/") for i in range(200)]
SUSPEITA = Suspeita(
    "STF:TEMA_RG:9001",
    (SEM_TESE,),
    True,
    NoBanco("STF:TEMA_RG:9001", "TEMA_RG", QUESTAO, "QUESTAO", None, frozenset({"9900001"}), {}),
)


def _achadas(*itens: Item) -> list[str]:
    lista = [*itens, *RUIDO]
    return [i.url for i in busca.candidatas(SUSPEITA, lista, busca.pesos(lista))]


def test_numero_do_tema_com_e_sem_separador() -> None:
    for fim in ("tema-9-001-e-os-barcos", "tema-9001-e-os-barcos"):
        url = f"https://conjur.com.br/2026-out-14/{fim}/"
        assert _achadas(item(url)) == [url]


def test_numero_maior_ou_de_outra_coisa_nao_serve() -> None:
    assert _achadas(item("https://conjur.com.br/2026-out-14/tema-90011-e-outros/")) == []
    assert _achadas(item("https://conjur.com.br/2026-out-14/lei-9-001-e-outros/")) == []


def test_pelo_processo_e_pelo_assunto() -> None:
    processo = "https://conjur.com.br/2026-out-14/julgado-o-re-9-900-001/"
    assunto = "https://conjur.com.br/2026-out-14/stf-veta-taxa-municipal-de-barcos-dobrados/"
    assert _achadas(item(assunto), item(processo)) == [processo, assunto]


def test_limite_por_suspeita() -> None:
    iguais = [item(f"https://conjur.com.br/2026-out-14/tema-9001-parte-{i}/") for i in range(9)]
    assert len(_achadas(*iguais)) == busca.POR_SUSPEITA
