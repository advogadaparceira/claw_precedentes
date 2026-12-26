"""Repercussão geral pela consulta pública do Pangea/BNP (brief 044), com dados inventados."""

import json
import sqlite3
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from claw_precedentes import cli, execucao, exportacao, qualidade, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import guardar
from claw_precedentes.coleta.http import TETO_POR_RODADA, ClienteHttp, FalhaDeAcesso
from claw_precedentes.config import Config
from claw_precedentes.fontes import pangea_bnp as fonte
from claw_precedentes.vocabulario import converter_situacao

EXEMPLOS: list[dict[str, Any]] = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "pangea_bnp" / "temas.json").read_text("utf-8")
)
COM = "Com repercussão geral (lista de teses)"
SEM = "Sem repercussão geral (lista de teses)"


class Servico:
    """Consulta pública inventada, com paginação, ordem e total."""

    def __init__(self) -> None:
        self.itens = {int(i["nr"]): dict(i) for i in EXEMPLOS}
        self.status = 200
        self.total_a_mais = 0
        self.pedidos: list[httpx.Request] = []

    def buscas(self) -> list[dict[str, Any]]:
        return [json.loads(p.content)["filtro"] for p in self.pedidos if p.method == "POST"]

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        if pedido.url.path == "/robots.txt":  # o site devolve a própria página
            return httpx.Response(200, text="<!DOCTYPE html><html>página</html>")
        assert str(pedido.url) == fonte.URL_PESQUISA
        assert "authorization" not in pedido.headers and "cookie" not in pedido.headers
        if self.status != 200:
            return httpx.Response(self.status)
        busca = json.loads(pedido.content)["filtro"]
        itens = [self.itens[n] for n in sorted(self.itens)]
        if busca["ordenacao"] == "Crono-Desc":
            itens.sort(key=lambda i: "".join(reversed(i["ultimaAtualizacao"].split("/"))))
            itens.reverse()
        inicio = (busca["pagina"] - 1) * busca["tamanhoPagina"]
        pagina = itens[inicio : inicio + busca["tamanhoPagina"]]
        return httpx.Response(
            200, json={"resultados": pagina, "total": len(itens) + self.total_a_mais}
        )


Ambiente = tuple[sqlite3.Connection, Path, Servico, ClienteHttp]


@pytest.fixture
def ambiente(tmp_path: Path) -> Iterator[Ambiente]:
    caminho = tmp_path / cli.NOME_BANCO
    migracao = abrir_para_migracao(caminho)
    aplicar(migracao)
    migracao.close()
    conexao = abrir(caminho)
    servico = Servico()
    cliente = ClienteHttp(
        Config(tmp_path, "robo@exemplo.invalid", 0.0, 0.0, 1, "INFO"),
        transporte=httpx.MockTransport(servico.responder),
        dormir=lambda _: None,
    )
    yield conexao, tmp_path, servico, cliente
    cliente.fechar()
    conexao.close()


def _oficial(
    ambiente: Ambiente,
    numero: int,
    texto: str,
    situacao: str,
    titulo: str | None = None,
    fonte_id: str = "stf-repercussao-geral",
) -> None:
    """Um tema como o site do STF o entrega: tese ou, com ``titulo``, a descrição da questão."""
    conexao, pasta, _, _ = ambiente
    exec_id = execucao.iniciar(conexao, "coleta", fonte_id)
    pedido = httpx.Request("GET", "https://exemplo.invalid/stf")
    resposta = httpx.Response(200, content=b"x", request=pedido)
    captura = guardar(conexao, pasta, fonte_id, str(pedido.url), resposta, exec_id)
    enunciado = registro.Enunciado(
        f"STF:TEMA_RG:{numero}", "STF", "TEMA_RG", None, str(numero), fonte_id
    )
    registro.registrar_versao(
        conexao,
        pasta,
        enunciado,
        texto,
        "TESE" if titulo is None else "QUESTAO",
        {} if titulo is None else {"titulo": titulo},
        captura.id,
        exec_id,
        situacao=situacao,
    )
    execucao.concluir(conexao, exec_id, "coleta", fonte_id, {})


def _falha_no_stf(conexao: sqlite3.Connection) -> None:
    for fonte_id in fonte.FONTES_OFICIAIS:
        exec_id = execucao.iniciar(conexao, "coleta", fonte_id)
        execucao.falhar(conexao, exec_id, "coleta", fonte_id, {}, "HTTP 403")


def _tipos(conexao: sqlite3.Connection) -> Counter[str]:
    return Counter(t for (t,) in conexao.execute("SELECT tipo_evento FROM evento"))


def _divergencias(conexao: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    return {
        ext: json.loads(dados)
        for ext, dados in conexao.execute(
            "SELECT external_id, dados_json FROM evento WHERE tipo_evento = 'DIVERGENCIA'"
        )
    }


def test_temas_que_o_banco_nao_tem(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert resultado["leitura"] == "completa"
    assert resultado["atualizacao_mais_nova"] == "2026-12-17"
    assert resultado["contagens"]["enunciados_novos"] == len(EXEMPLOS)
    assert servico.buscas()[0] == fonte.filtro(1)["filtro"]
    assert servico.buscas()[0]["cancelados"] is True
    linhas = {d["external_id"]: d for d in exportacao.linhas_canonicas(conexao, pasta)}

    um = linhas["STF:TEMA_RG:1"]
    assert um["texto"] == "Tese inventada um."
    assert um["conta_como_vinculante"] is True
    assert um["origem"]["fonte_id"] == "pangea-bnp-stf-rg"
    assert um["origem"]["fonte_nome"].startswith("Pangea/BNP, do CNJ")
    assert um["origem"]["sitio"] == "pangeabnp.pdpj.jus.br"
    assert um["origem"]["url_pagina"] == "https://pangeabnp.pdpj.jus.br/"
    assert um["questao"] == "Questão inventada um."

    negado = linhas["STF:TEMA_RG:2"]
    assert negado["situacao"]["rotulo"] == "Repercussão geral negada"
    assert negado["efeito"] is None and negado["conta_como_vinculante"] is False

    pendente = linhas["STF:TEMA_RG:3"]
    assert (pendente["texto_tipo"], pendente["situacao"]["convertida"]) == ("QUESTAO", "afetado")
    assert linhas["STF:TEMA_RG:4"]["situacao"]["rotulo"] == "Cancelado"
    assert not any(linhas[f"STF:TEMA_RG:{n}"]["conta_como_vinculante"] for n in (3, 4, 5, 6))


def test_situacao_desconhecida_nao_e_convertida(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    servico.itens[1]["situacao"] = "Situação inventada que ninguém viu"
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["situacoes_desconhecidas"] == 1
    um = next(iter(exportacao.linhas_canonicas(conexao, pasta)))
    assert um["external_id"] == "STF:TEMA_RG:1"
    assert um["situacao"]["convertida"] is None
    assert um["conta_como_vinculante"] is False


def test_tese_cortada_pelo_servico_nunca_e_gravada(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    inteira = "Palavra " * 900
    servico.itens[1]["tese"] = servico.itens[2]["tese"] = inteira[:4000]
    _oficial(ambiente, 2, inteira, SEM)
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["teses_cortadas"] == 2
    # a do banco começa igual: não diverge; a nova fica só com a questão, e vai para conferência
    assert resultado["a_conferir"] == {
        "STF:TEMA_RG:1": "tese cortada pelo Pangea/BNP; gravada só a questão"
    }
    (tipo,) = conexao.execute(
        "SELECT texto_tipo FROM versao_enunciado WHERE external_id = 'STF:TEMA_RG:1'"
    ).fetchone()
    assert tipo == "QUESTAO"


def test_oficial_nunca_e_trocado(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    _oficial(ambiente, 1, "Tese  inventada\num.", COM)  # só espaços
    _oficial(ambiente, 2, "Outra tese, oficial.", COM)  # texto e situação
    longa = "Discussão longa da questão três."
    _oficial(ambiente, 3, longa, "Mérito julgado", "Questão inventada três.", "stf-temas-sem-tese")
    _oficial(ambiente, 6, "Descrição seis.", "Mérito julgado", "Título diferente.")
    _falha_no_stf(conexao)
    antes = [tuple(r) for r in conexao.execute("SELECT * FROM versao_enunciado ORDER BY id")]
    mudancas = _tipos(conexao)["MUDANCA_SITUACAO"]
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert resultado["a_conferir"] == {
        "STF:TEMA_RG:2": "tese diferente da oficial; situação diferente da oficial",
        "STF:TEMA_RG:6": "questão diferente da oficial",
    }
    assert resultado["contagens"]["conferidos_iguais"] == 2
    depois = [tuple(r) for r in conexao.execute("SELECT * FROM versao_enunciado ORDER BY id")]
    assert depois[: len(antes)] == antes
    assert len(depois) == len(antes) + 2  # os temas 4 e 5, que o banco não tinha
    assert _tipos(conexao)["MUDANCA_SITUACAO"] == mudancas
    dois = _divergencias(conexao)["STF:TEMA_RG:2"]
    assert dois["tese_pangea_bnp"] == "Tese inventada dois."
    assert dois["situacao_oficial"] == COM


def test_tema_so_com_a_questao_ganha_a_tese(ambiente: Ambiente) -> None:
    """O banco tem a questão do STF; a tese daqui entra depois dela, que continua guardada."""
    conexao, pasta, servico, cliente = ambiente
    _oficial(ambiente, 1, "Descrição longa um.", "Trânsito em Julgado", "Questão inventada um.")
    _oficial(ambiente, 2, "Descrição longa dois.", "Trânsito em Julgado", "Q.")
    _oficial(ambiente, 4, "Descrição longa quatro.", "Cancelado", "Questão inventada quatro.")
    _oficial(ambiente, 5, "Descrição longa cinco.", "Trânsito em Julgado", "Q.")
    servico.itens[5]["tese"] = "x" * 4000  # cortada: não entra
    _falha_no_stf(conexao)
    resultado = fonte.coletar(conexao, pasta, cliente)
    linhas = {d["external_id"]: d for d in exportacao.linhas_canonicas(conexao, pasta)}
    um = linhas["STF:TEMA_RG:1"]
    assert (um["texto"], um["texto_tipo"]) == ("Tese inventada um.", "TESE")
    assert um["origem"]["fonte_id"] == fonte.FONTE_ID and um["conta_como_vinculante"] is True
    assert [v["texto_tipo"] for v in um["versoes"]] == ["QUESTAO", "TESE"]
    dois = linhas["STF:TEMA_RG:2"]  # repercussão geral negada
    assert dois["texto_tipo"] == "TESE" and dois["conta_como_vinculante"] is False
    assert linhas["STF:TEMA_RG:4"]["texto_tipo"] == "QUESTAO"  # cancelado nos dois lados
    assert linhas["STF:TEMA_RG:5"]["texto_tipo"] == "QUESTAO"
    assert set(resultado["a_conferir"]) == {"STF:TEMA_RG:5"}
    antes = _tipos(conexao)
    fonte.coletar(conexao, pasta, cliente)
    assert _tipos(conexao) == antes
    servico.itens[1]["tese"] = "Tese inventada um, revista."  # segue o Pangea/BNP até o STF voltar
    assert fonte.coletar(conexao, pasta, cliente)["contagens"]["versoes_novas"] == 1


def test_reler_as_respostas_guardadas_nao_acessa_o_site(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    with pytest.raises(fonte.FonteInvalida, match="não há leitura completa"):
        fonte.reler_guardadas(conexao, pasta)
    fonte.coletar(conexao, pasta, cliente)
    lido_em = qualidade._reserva(conexao)
    _oficial(ambiente, 1, "Descrição longa um.", "Trânsito em Julgado", "Questão inventada um.")
    servico.pedidos.clear()
    resultado = fonte.reler_guardadas(conexao, pasta)
    assert servico.pedidos == []
    assert resultado["leitura"] == "guardadas" and resultado["contagens"]["versoes_novas"] == 1
    depois = qualidade._reserva(conexao)
    assert lido_em is not None and depois is not None and depois["lido_em"] == lido_em["lido_em"]
    # não vale como presença: a próxima coleta compara com a última leitura do site
    del servico.itens[6]
    fonte.coletar(conexao, pasta, cliente)
    assert _tipos(conexao)["DESAPARECIMENTO"] == 1


def test_segunda_leitura_nao_grava_nada(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    _oficial(ambiente, 2, "Outra tese, oficial.", COM)
    _falha_no_stf(conexao)
    fonte.coletar(conexao, pasta, cliente)
    antes = _tipos(conexao)
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert _tipos(conexao) == antes
    for chave in ("enunciados_novos", "versoes_novas", "divergencias_novas"):
        assert resultado["contagens"][chave] == 0


def test_mudanca_em_tema_que_so_o_pangea_bnp_tem(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    fonte.coletar(conexao, pasta, cliente)
    servico.itens[3] |= {
        "tese": "Tese nova do três.",
        "situacao": "Há repercussão geral. Leading case: acórdão publicado",
    }
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["versoes_novas"] == 1
    assert resultado["contagens"]["mudancas_situacao"] == 1
    linhas = {d["external_id"]: d for d in exportacao.linhas_canonicas(conexao, pasta)}
    assert linhas["STF:TEMA_RG:3"]["conta_como_vinculante"] is True


def test_quando_o_stf_volta_vale_o_oficial_e_so_as_datas_sao_lidas(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    fonte.coletar(conexao, pasta, cliente)
    antes = _tipos(conexao)
    _oficial(ambiente, 1, "Tese oficial do um.", COM)
    _oficial(ambiente, 3, "Descrição.", "Mérito julgado", "T.", "stf-temas-sem-tese")
    esperado = _tipos(conexao)
    servico.pedidos.clear()
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert resultado["leitura"] == "datas"
    assert resultado["atualizacao_mais_nova"] == "2026-12-17"
    assert [b["ordenacao"] for b in servico.buscas()] == ["Crono-Desc"]
    assert _tipos(conexao) == esperado
    assert antes["DESAPARECIMENTO"] == esperado["DESAPARECIMENTO"] == 0
    um = next(iter(exportacao.linhas_canonicas(conexao, pasta)))
    assert um["texto"] == "Tese oficial do um."
    assert um["origem"]["fonte_id"] == "stf-repercussao-geral"


def test_coleta_oficial_velha_nao_conta_como_resposta(ambiente: Ambiente) -> None:
    conexao = ambiente[0]
    agora = datetime.now(UTC)
    assert not fonte.oficiais_responderam(conexao, agora)
    for fonte_id in fonte.FONTES_OFICIAIS:
        execucao.concluir(
            conexao, execucao.iniciar(conexao, "coleta", fonte_id), "coleta", fonte_id, {}
        )
    assert fonte.oficiais_responderam(conexao, agora)
    assert not fonte.oficiais_responderam(conexao, agora + timedelta(hours=25))
    _falha_no_stf(conexao)
    assert not fonte.oficiais_responderam(conexao, agora)


def test_tema_que_some_do_pangea_bnp(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    fonte.coletar(conexao, pasta, cliente)
    del servico.itens[6]
    fonte.coletar(conexao, pasta, cliente)
    assert _tipos(conexao)["DESAPARECIMENTO"] == 1


def test_paginas_de_cem_e_total_conferido(ambiente: Ambiente) -> None:
    conexao, pasta, servico, cliente = ambiente
    modelo = servico.itens[1]
    servico.itens = {n: {**modelo, "nr": n} for n in range(1, 251)}
    resultado = fonte.coletar(conexao, pasta, cliente)
    assert resultado["contagens"]["temas_lidos"] == 250
    assert [(b["pagina"], b["tamanhoPagina"]) for b in servico.buscas()] == [
        (1, 100),
        (2, 100),
        (3, 100),
    ]
    servico.total_a_mais = 1
    with pytest.raises(fonte.FonteInvalida, match="total declarado 251 ≠ 250"):
        fonte.coletar(conexao, pasta, cliente)


@pytest.mark.parametrize("status", [401, 403, 429])
def test_bloqueio_encerra_sem_nova_tentativa(ambiente: Ambiente, status: int) -> None:
    conexao, pasta, servico, cliente = ambiente
    servico.status = status
    with pytest.raises(FalhaDeAcesso, match=str(status)):
        fonte.coletar(conexao, pasta, cliente)
    assert len(servico.buscas()) == 1


@pytest.mark.parametrize(
    "conteudo",
    ["<html>", "[]", '{"resultados": []}', '{"total": 1, "resultados": [{"orgao": "STJ"}]}'],
)
def test_estrutura_desconhecida(conteudo: str) -> None:
    with pytest.raises(fonte.FonteInvalida):
        fonte.ler_pagina(conteudo)


def test_situacoes_da_fonte() -> None:
    ha, reafirma = "Há repercussão geral", " com reafirmação de Jurisprudência"
    for comeco in (ha, ha + reafirma):
        assert converter_situacao("STF", f"{comeco}. Leading case: acórdão publicado") == "vigente"
        assert converter_situacao("STF", f"{comeco}. Leading case: mérito julgado") is None
    nao = "Não há repercussão geral (questão infraconstitucional)"
    assert converter_situacao("STF", f"{nao}. Leading case: transitado em julgado") is None


def test_ordem_na_rodada_intervalo_e_teto(tmp_path: Path) -> None:
    ordem = cli.ORDEM_TODAS
    assert ordem[: ordem.index("pangea-bnp-stf-rg")] == cli.SITE_DO_STF
    dominio = "pangeabnp.pdpj.jus.br"
    config = Config(tmp_path, "robo@exemplo.invalid", 2.0, 5.0, 3, "INFO")
    assert config.intervalo_de(dominio) == (10.0, 15.0)
    assert TETO_POR_RODADA[dominio] == 120


def test_relatorio_de_qualidade(ambiente: Ambiente) -> None:
    conexao, pasta, _, cliente = ambiente
    _oficial(ambiente, 2, "Outra tese, oficial.", COM)
    _falha_no_stf(conexao)
    fontes = (*fonte.FONTES_OFICIAIS, "stf-sumulas", fonte.FONTE_ID)

    def medir() -> dict[str, Any]:
        return qualidade.medir(conexao, pasta, "falso", fontes, datetime.now(UTC))

    assert "acompanhado pelo" not in qualidade.texto(medir())
    fonte.coletar(conexao, pasta, cliente)
    dados = medir()
    texto = qualidade.texto(dados)
    assert "stf-repercussao-geral: STF: site oficial sem acesso desde " in texto
    assert texto.count("acompanhado pelo Pangea/BNP") == 2
    assert "2 fontes falharam ou foram puladas" in dados["pontos"]
    assert "1 tema novo do STF a conferir com o Pangea/BNP" in dados["pontos"]
    assert "**Repercussão geral a conferir**" in texto
    qualidade.gravar(dados, pasta)
    assert not any("a conferir" in p for p in medir()["pontos"])
