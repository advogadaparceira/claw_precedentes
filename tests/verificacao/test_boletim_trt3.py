"""Leitor do boletim do TRT3, com um boletim inventado."""

from claw_precedentes.verificacao import boletim_trt3, paginas
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf


def _ler(*linhas: str) -> dict[tuple[str, str, str], paginas.NoBoletim]:
    temas = boletim_trt3.ler(gerar_pdf([["Boletim inventado"], list(linhas)]))
    return {(t.tribunal, t.tipo, t.numero): t for t in temas}


def test_le_cada_secao_com_o_seu_tribunal() -> None:
    temas = _ler(
        "Repercussão Geral - STF",
        "Tema 9001: Barco de papel",
        "Tema 9001 (RE 9900001)",
        "Andamento: Mérito julgado em 14/10/2026. Acórdão de mérito publicado em 20/10/2026.",
        'Tese firmada: "É devida a taxa sobre barco."',
        "Suspensão: não houve.",
        "IRR - TST",
        "Tema 9003: Remo",
        "Tema 9003 (RR - 0009999-11.2023.5.03.0001)",
        "Andamento: Afetado em 1º/10/2026.",
    )
    do_stf = temas[("STF", "tema", "9001")]
    assert (do_stf.situacao, do_stf.data) == ("Acórdão de mérito publicado", "20/10/2026")
    assert do_stf.processo == "RE 9900001"
    assert do_stf.tese == "É devida a taxa sobre barco."
    do_tst = temas[("TST", "tema", "9003")]
    assert (do_tst.situacao, do_tst.data, do_tst.tese) == ("Afetado", "01/10/2026", "")


def test_tema_sem_andamento_ou_de_adi_fica_de_fora() -> None:
    temas = _ler(
        "Repercussão Geral - STF",
        "Tema 9001 (RE 9900001)",
        "Relator: Fulano.",
        "ADI, ADC e ADPF",
        "Tema 9004 (RE 9900004)",
        "Andamento: Mérito julgado em 14/10/2026.",
    )
    assert temas == {}


def test_tese_sem_fim_ou_que_so_aponta_outro_tema_fica_vazia() -> None:
    comum = ("Repercussão Geral - STF", "Tema 9001 (RE 9900001)")
    andamento = "Andamento: Mérito julgado em 14/10/2026."
    for tese in ('"É devida a taxa', "acesse o Tema 9002."):
        temas = _ler(*comum, andamento, f"Tese firmada: {tese}")
        assert temas[("STF", "tema", "9001")].tese == ""


def test_a_fonte_escolhe_o_leitor() -> None:
    fontes = paginas.fontes()
    assert paginas.leitor_de(fontes["verificacao-trt3"]) is boletim_trt3.ler
    assert paginas.leitor_de(fontes["verificacao-tjba"]) is paginas.ler_boletim
