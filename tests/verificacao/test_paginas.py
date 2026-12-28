"""Listas, notícias e boletins, com exemplos inventados."""

import httpx
import pytest

from claw_precedentes.coleta.http import ClienteHttp, FalhaDeAcesso
from claw_precedentes.config import Config
from claw_precedentes.verificacao import paginas
from tests.fixtures.stj_sumulas_pdf.gerador import gerar_pdf
from tests.verificacao.apoio import EXEMPLOS, boletim_pdf, item


def test_noticia_so_com_a_materia() -> None:
    pagina = paginas.ler_noticia(
        (EXEMPLOS / "noticia_com_tese.html").read_text(), item(), "https://conjur.com.br/2026/n/"
    )
    assert pagina.titulo == "STF define regra sobre barcos de papel"
    assert "Tema 777" not in pagina.texto and "Tema 888" not in pagina.texto
    assert "var tese" not in pagina.texto
    assert pagina.texto.endswith("RE 9.900.001\nTema 9.001")
    assert pagina.citacoes[0].startswith("1. É inconstitucional")
    assert ("https://conjur.com.br/arquivos/acordao.pdf", "aqui") in pagina.links


@pytest.mark.parametrize(
    ("titulo", "url", "esperado"),
    [
        ("STF fixa tese sobre barcos", "https://x.invalid/a", True),
        ("Barcos", "https://x.invalid/tema-9-001-do-stf/", True),
        ("Repercussão geral em pauta", "https://x.invalid/a", True),
        ("Sistema novo no fórum", "https://x.invalid/sistema-novo/", False),
        ("Ministro toma posse", "https://x.invalid/posse/", False),
    ],
)
def test_escolha_pelo_titulo_e_endereco(titulo: str, url: str, esperado: bool) -> None:
    assert paginas.fala_de_precedente(paginas.Item("f", url, titulo)) is esperado


def _cliente(tmp_path: object, rotas: dict[str, str]) -> ClienteHttp:
    def responder(pedido: httpx.Request) -> httpx.Response:
        texto = rotas.get(str(pedido.url))
        return httpx.Response(404) if texto is None else httpx.Response(200, text=texto)

    return ClienteHttp(
        Config(tmp_path, "robo@exemplo.invalid", 0, 0, 1, "INFO"),  # type: ignore[arg-type]
        transporte=httpx.MockTransport(responder),
        dormir=lambda _: None,
    )


def test_conjur_le_os_arquivos_mais_novos(tmp_path: object) -> None:
    raiz = "https://conjur.com.br/"
    indice = "".join(f"<loc>{raiz}post-sitemap{n}.xml</loc>" for n in ("", 1, 9, 10))
    url = "<url><loc>{}</loc><lastmod>{}</lastmod></url>"
    cliente = _cliente(
        tmp_path,
        {
            f"{raiz}sitemap_index.xml": indice,
            f"{raiz}post-sitemap10.xml": url.format(raiz + "novo/", "2026-12-02T01:00:00+00:00"),
            f"{raiz}post-sitemap9.xml": url.format(raiz + "velho/", "2026-11-02T01:00:00+00:00"),
        },
    )
    itens = paginas.ler_lista(cliente, "verificacao-conjur", listas=2)
    assert [(i.url, i.data) for i in itens] == [
        (raiz + "novo/", "2026-12-02"),
        (raiz + "velho/", "2026-11-02"),
    ]


def test_lista_em_formato_desconhecido_e_falha(tmp_path: object) -> None:
    cliente = _cliente(tmp_path, {"https://www.migalhas.com.br/news-sitemap.xml": "<html/>"})
    with pytest.raises(FalhaDeAcesso, match="formato desconhecido"):
        paginas.ler_lista(cliente, "verificacao-migalhas")


def test_boletim_separa_stf_e_stj_pelo_sumario() -> None:
    temas = {(t.tribunal, t.numero): t for t in paginas.ler_boletim(boletim_pdf())}
    assert set(temas) == {("STF", "9001"), ("STJ", "9002")}
    do_stf = temas[("STF", "9001")]
    assert do_stf.processo == "RE 9900001"
    assert (do_stf.situacao, do_stf.data) == ("Merito julgado", "14/10/2026")
    assert do_stf.tese == "E inconstitucional a cobranca de taxa sobre barco de papel."
    assert temas[("STJ", "9002")].tese == ""


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("nesta quarta (14/10/2026)", "2026-10-14"),
        ("em 1º de março de 2026", "2026-03-01"),
        ("18.08.2026", "2026-08-18"),
        ("nesta quarta (14/10)", None),
    ],
)
def test_datas(texto: str, esperado: str | None) -> None:
    assert paginas.data_iso(texto) == esperado


def test_tese_do_boletim_atravessa_a_pagina() -> None:
    pdf = gerar_pdf(
        [
            ["Supremo Tribunal Federal – RG", "Tema 9001 – Julgado (RE 9900001).......2"],
            [
                "2",
                "Tema: 9001",
                "Julgado | 14.10.2026",
                "Tese firmada: E inconstitucional a taxa prevista no art.",
                "SUPREMO TRIBUNAL FEDERAL – REPERCUSSÃO GERAL",
            ],
            ["3", "5º da lei do barco.", "Anotações: nenhuma."],
        ]
    )
    (tema,) = paginas.ler_boletim(pdf)
    assert tema.tese == "E inconstitucional a taxa prevista no art. 5º da lei do barco."


def test_tese_do_boletim_acaba_com_a_frase_da_pagina() -> None:
    pdf = gerar_pdf(
        [
            ["Supremo Tribunal Federal – RG", "Tema 9001 – Julgado (RE 9900001).......2"],
            ["2", "Tema: 9001", "Julgado | 14.10.2026", "Tese firmada: E devida a taxa."],
            ["3", "Outro assunto do boletim."],
        ]
    )
    (tema,) = paginas.ler_boletim(pdf)
    assert tema.tese == "E devida a taxa."


def test_andamento_no_lugar_da_tese_nao_e_tese() -> None:
    pdf = gerar_pdf(
        [
            ["Supremo Tribunal Federal – RG", "Tema 9001 – Julgado (RE 9900001).......2"],
            [
                "Tema: 9001",
                "Julgado | 14.10.2026",
                "Tese firmada: O Tribunal, por maioria, julgou.",
            ],
        ]
    )
    (tema,) = paginas.ler_boletim(pdf)
    assert tema.tese == ""


def test_formato_de_2025_separa_os_tribunais() -> None:
    pdf = gerar_pdf(
        [
            [
                "Repercussão Geral [Direito Naval]",
                "Trânsito em julgado",
                "Tema: 9001",
                "RE 9900001",
                "Data da publicação do acórdão: 14/10/2025",
                "Data do trânsito em julgado: 20/11/2025",
                "Tese firmada: É devida a taxa.",
                "Recursos Repetitivos",
                "Afetado",
                "Tema: 9002",
                "REsp 8800002/XX",
                "Data da afetação: 15/10/2025",
                "Tese firmada: Tema ainda não julgado.",
            ]
        ]
    )
    do_stf, do_stj = paginas.ler_boletim(pdf)
    assert (do_stf.tribunal, do_stf.numero, do_stf.processo) == ("STF", "9001", "RE 9900001")
    assert (do_stf.situacao, do_stf.data) == ("Trânsito em julgado", "20/11/2025")
    assert do_stf.tese.startswith("É devida a taxa.")
    assert (do_stj.tribunal, do_stj.tipo, do_stj.tese) == ("STJ", "tema", "")


def test_iac_do_stj_nao_vira_tema_repetitivo() -> None:
    pdf = gerar_pdf(
        [
            [
                "Superior Tribunal de Justiça – Incidente de Assunção de Competência",
                "Tema 20 – Julgado (REsp 8800020/XX).......2",
            ],
            ["Tema: 20", "Julgado | 14.10.2026", "Tese firmada: E devida a taxa."],
        ]
    )
    (tema,) = paginas.ler_boletim(pdf)
    assert (tema.tribunal, tema.tipo, tema.numero) == ("STJ", "iac", "20")


def test_boletim_numerado_pelo_rotulo_do_link(tmp_path: object) -> None:
    fonte = paginas.fontes()["verificacao-trt3"]
    links = "".join(
        f'<a href="https://{fonte["dominio"]}/{n}.pdf"><b>Boletim de Precedentes n. {n}</b> </a>'
        for n in (88, 90, 89)
    )
    cliente = _cliente(tmp_path, {fonte["endereco"]: links})
    assert [i.url[-6:-4] for i in paginas.ler_lista(cliente, "verificacao-trt3")] == [
        "90",
        "89",
        "88",
    ]
