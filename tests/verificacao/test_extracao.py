"""O código só aceita da IA o que está na página."""

from dataclasses import replace

import pytest

from claw_precedentes.verificacao import extracao
from claw_precedentes.verificacao.extracao import Lido, RespostaInvalida
from claw_precedentes.verificacao.paginas import Pagina
from tests.verificacao.apoio import TESE, URL, pagina, resposta_da_ia


def test_tese_entre_aspas() -> None:
    (lido,) = extracao.validar(resposta_da_ia(), pagina("noticia_com_tese.html"))
    assert lido == Lido("STF", "tema", "9001", "RE 9.900.001", "14/10/2026", True, TESE)
    assert extracao.julgado_em(lido) == "2026-10-14"


def test_resumo_do_jornalista_nao_e_tese() -> None:
    resumo = "ninguém paga taxa por barco de papel, nem mesmo o feito em casa"
    resposta = resposta_da_ia(tese=resumo)
    (lido,) = extracao.validar(resposta, pagina("noticia_com_resumo.html"))
    assert lido.tese == "" and lido.numero == "9001"


def test_resposta_fora_da_pagina_fica_vazia() -> None:
    resposta = resposta_da_ia(
        tribunal="STJ",
        numero="9001",
        processo="REsp 1.234.567",
        data_julgamento="15/10/2026",
        tese="É constitucional a cobrança de taxa sobre barco de papel.",
    )
    (lido,) = extracao.validar(resposta, pagina("noticia_com_tese.html"))
    assert lido == Lido("", "tema", "9001", julgado=True)
    outro = resposta_da_ia(numero="123", processo="REsp 1.234.567", tese="")
    assert extracao.validar(outro, pagina("noticia_com_tese.html")) == []


def test_numero_do_processo_nao_vira_numero_do_tema() -> None:
    resposta = resposta_da_ia(numero="9900")
    (lido,) = extracao.validar(resposta, pagina("noticia_com_tese.html"))
    assert lido.numero == ""


def test_pagina_sem_precedente_e_resposta_invalida() -> None:
    lida = pagina("noticia_sem_tese.html")
    assert extracao.validar('{"precedentes": []}', lida) == []
    with pytest.raises(RespostaInvalida):
        extracao.validar('{"outra": 1}', lida)


def test_o_prompt_leva_a_pagina_inteira() -> None:
    lida = pagina("noticia_com_tese.html")
    assert lida.texto in extracao.montar_prompt(lida)


def test_processos() -> None:
    texto = "RE 592.616, IRR-243000-58.2013.5.13.0023, tema 1.382 e 1000059- 12.2020.5.02.0382"
    assert extracao.processos(texto) == {
        "592616",
        "2430005820135130023",
        "10000591220205020382",
    }


def _pagina(texto: str) -> Pagina:
    return Pagina("verificacao-conjur", "Conjur", URL, "STF julga o Tema 9.001", None, texto)


@pytest.mark.parametrize(
    ("antes", "aceita"),
    [
        ("Tese fixada\n", True),
        ("Ao final, foram fixadas as seguintes teses para o Tema 9.001:\n— ", True),
        ("O relator propôs a seguinte tese: “", False),
        ("Segundo o advogado, ", False),
    ],
)
def test_tese_fixada_e_tese_proposta(antes: str, aceita: bool) -> None:
    (lido,) = extracao.validar(resposta_da_ia(), _pagina(f"O STF julgou.\n{antes}{TESE}"))
    assert lido.tese == (TESE if aceita else "")


@pytest.mark.parametrize(
    ("data", "texto", "esperada"),
    [
        ("14/10", "julgou nesta quarta-feira (14/10)", "14/10"),
        ("14", "julgou na quarta-feira, 14", ""),
        ("14 de outubro de 2026", "14 de outubro de 2026, 18h51\nO STF julgou.", ""),
        ("14/10/2026", "Imprimir\n14/10/2026 - O STF julgou.", ""),
    ],
)
def test_data_do_julgamento(data: str, texto: str, esperada: str) -> None:
    (lido,) = extracao.validar(resposta_da_ia(data_julgamento=data), _pagina(texto))
    assert lido.data_julgamento == esperada
    (pendente,) = extracao.validar(
        resposta_da_ia(data_julgamento=data, julgado=False), _pagina(texto)
    )
    assert pendente.data_julgamento == ""


def test_maioria_formada_ainda_nao_e_julgamento() -> None:
    lida = replace(_pagina(f"Tese fixada:\n{TESE}"), titulo="STF forma maioria no Tema 9.001")
    (lido,) = extracao.validar(resposta_da_ia(), lida)
    assert (lido.julgado, lido.tese, lido.data_julgamento) == (False, "", "")


def test_tipo_que_a_pagina_nao_cita_vira_tema() -> None:
    (lido,) = extracao.validar(resposta_da_ia(tipo="iac"), _pagina("Julgou o RE 9.900.001."))
    assert lido.tipo == "tema"


def test_precedente_sem_nada_que_o_identifique_e_descartado() -> None:
    resposta = resposta_da_ia(numero="", processo="ADI 5", tese="")
    assert extracao.validar(resposta, _pagina("O STF julgou a ADI.")) == []


def test_numero_de_acao_perto_da_palavra_tema_nao_e_tema() -> None:
    lida = _pagina("Ver a ADI 9.002 e o Tema 9.001. O que a ADI 9.002 e o Tema 9.001 decidiram.")
    assert (
        extracao.validar(resposta_da_ia(numero="9002", processo="ADI 9.002", tese=""), lida) == []
    )


def test_tema_que_a_frase_atribui_a_outro_tribunal_fica_sem_tribunal() -> None:
    lida = _pagina("O STJ julgou o caso.\nA defesa citou o que o STF decidiu no Tema 9.001.")
    (lido,) = extracao.validar(resposta_da_ia(tribunal="STJ", processo="", tese=""), lida)
    assert lido.tribunal == ""
    (certo,) = extracao.validar(resposta_da_ia(processo="", tese=""), lida)
    assert certo.tribunal == "STF"


def test_decisao_comum_nao_vira_tema() -> None:
    lida = _pagina("No AgRg no AREsp 1.234.567, o STJ julgou o caso.")
    resposta = resposta_da_ia(tribunal="STJ", numero="", processo="AgRg no AREsp 1.234.567")
    assert extracao.validar(resposta, lida) == []


def test_pagina_que_so_cita_o_tema_nao_diz_que_esta_pendente() -> None:
    resposta = resposta_da_ia(julgado=False, processo="", tese="")
    lida = replace(_pagina("A cobrança segue a tese do Tema 9.001."), titulo="Barcos de papel")
    (lido,) = extracao.validar(resposta, lida)
    assert lido.julgado is None
    lida = replace(lida, texto="O julgamento do Tema 9.001 foi suspenso por pedido de vista.")
    (lido,) = extracao.validar(resposta, lida)
    assert lido.julgado is False


def test_pedaco_de_frase_e_data_do_diario_nao_servem() -> None:
    texto = (
        "O voto quis “facilitar a dobra do barco”, no Tema 9.001 (RE 9.900.001, DJe 20/10/2026)."
    )
    lida = replace(_pagina(texto), citacoes=("facilitar a dobra do barco",))
    resposta = resposta_da_ia(tese="facilitar a dobra do barco", data_julgamento="20/10/2026")
    (lido,) = extracao.validar(resposta, lida)
    assert (lido.tese, lido.data_julgamento) == ("", "")
