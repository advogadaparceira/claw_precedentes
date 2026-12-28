"""Relatório de qualidade do banco (brief 041): o que falta e o que merece atenção.

Só lê o banco e o relatório anterior; não usa IA e não altera nada. Grava
``dados/relatorios/qualidade_<data>.json``, completo, e ``.md``, que cabe em uma tela.

A primeira linha é ``TUDO CERTO`` ou ``ATENÇÃO: N pontos``. Textos recusados duas vezes e casos
suspeitos ficam sempre no relatório, mas só viram ponto quando há algum novo desde o anterior:
são permanentes, e contá-los toda semana esconderia o que mudou.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from claw_precedentes import classificacao, verificacao
from claw_precedentes.coleta.captura import falha_guardada
from claw_precedentes.efeito import VINCULANTE
from claw_precedentes.exportacao import ORIGEM_OBRIGATORIA, em_brasilia, linhas_canonicas
from claw_precedentes.fontes import pangea_bnp, pangea_bnp_tribunais, stf_planilha_rg
from claw_precedentes.fontes.stf_paginas_sumulas import FONTES_EM_RODIZIO
from claw_precedentes.leitura import TESE_NAO_COLETADA, contrariado_com_texto_novo
from claw_precedentes.verificacao.rodada import situacao_das_conferencias

DIAS_SEM_COLETA = 14
DIAS_SEM_RELEITURA = 180
RESERVA_DO_STF = pangea_bnp.FONTE_ID
MINIMO_DO_TRIBUNAL = 200
AREA_RARA = 0.01
MAX_SUSPEITOS = 20
NA_TELA = 10
LISTAS_DA_PLANILHA = {
    "publicacao_a_conferir": stf_planilha_rg.PUBLICACAO_A_CONFERIR,
    "fontes_divergentes": stf_planilha_rg.FONTES_DIVERGENTES,
    "teses_diferentes": "tese diferente da planilha",
    "situacoes_desconhecidas": "situação fora da tabela",
}
SEM_FIM = "sem registro de fim: interrompida ou ainda em andamento"


def _dias(desde: str, agora: datetime) -> int:
    return (agora - datetime.fromisoformat(desde.replace("Z", "+00:00"))).days


def _execucoes(conexao: sqlite3.Connection, modulo: str) -> dict[str, list[dict[str, Any]]]:
    """Execuções de um módulo por ``fonte_id``, da mais antiga à mais nova, com o fim de cada."""
    por_id: dict[str, dict[str, Any]] = {}
    for linha in conexao.execute(
        "SELECT execucao_id, fonte_id, fase, criado_em, erro, contagens_json FROM execucao_evento"
        " WHERE modulo = ? AND fonte_id IS NOT NULL ORDER BY id",
        (modulo,),
    ):
        execucao = por_id.setdefault(
            linha["execucao_id"],
            {
                "execucao_id": linha["execucao_id"],
                "fonte_id": linha["fonte_id"],
                "inicio": linha["criado_em"],
                "fase": None,
                "fim": None,
                "erro": SEM_FIM,
                "contagens": {},
            },
        )
        if linha["fase"] in ("CONCLUIDA", "ERRO"):
            execucao["fase"], execucao["fim"] = linha["fase"], linha["criado_em"]
            execucao["erro"] = linha["erro"]
            if modulo != "coleta":
                execucao["contagens"] = json.loads(linha["contagens_json"])
    saida: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for execucao in por_id.values():
        saida[execucao["fonte_id"]].append(execucao)
    return saida


def _fontes(
    conexao: sqlite3.Connection, pasta_dados: Path, fontes: Sequence[str], agora: datetime
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fontes cuja última coleta não terminou bem, e fontes sem coleta há mais de 14 dias."""
    execucoes = _execucoes(conexao, "coleta")
    com_falha, paradas = [], []
    for fonte_id in fontes:
        da_fonte = execucoes.get(fonte_id, [])
        boas = [e["fim"] for e in da_fonte if e["fase"] == "CONCLUIDA"]
        dias = _dias(boas[-1], agora) if boas else None
        ficha = {
            "fonte_id": fonte_id,
            "ultima_concluida": boas[-1] if boas else None,
            "dias": dias,
            "semanas": None if dias is None else dias // 7,
        }
        if da_fonte and da_fonte[-1]["fase"] != "CONCLUIDA":
            pagina = falha_guardada(pasta_dados, fonte_id, da_fonte[-1]["inicio"])
            falha = {**ficha, "motivo": da_fonte[-1]["erro"], "pagina_guardada": pagina}
            falha["acompanhada_desde"] = _acompanhada(execucoes, fonte_id, agora)
            com_falha.append(falha)
        if fonte_id == stf_planilha_rg.FONTE_ID:
            continue  # chega pela mão do dono, sem prazo: a data dela tem linha própria
        if dias is None or dias > DIAS_SEM_COLETA:
            paradas.append(ficha)
    return com_falha, paradas


def _rodizio(
    conexao: sqlite3.Connection, fontes: Sequence[str], agora: datetime
) -> list[dict[str, Any]]:
    """Data da leitura mais antiga das fontes que leem as páginas em rodízio (brief 043).

    Coleta sem essa data é anterior ao rodízio e leu tudo: vale o começo dela.
    """
    casos = []
    for fonte_id in FONTES_EM_RODIZIO:
        linha = conexao.execute(
            "SELECT json_extract(f.contagens_json, '$.leitura_mais_antiga'), i.criado_em"
            " FROM execucao_evento f JOIN execucao_evento i ON i.execucao_id = f.execucao_id"
            " AND i.fase = 'INICIADA' WHERE f.fonte_id = ? AND f.modulo = 'coleta'"
            " AND f.fase = 'CONCLUIDA' ORDER BY f.id DESC LIMIT 1",
            (fonte_id,),
        ).fetchone()
        if fonte_id in fontes and linha is not None:
            data = str(linha[0] or linha[1])
            casos.append({"fonte_id": fonte_id, "desde": data, "dias": _dias(data, agora)})
    return casos


def _acompanhada(
    execucoes: dict[str, list[dict[str, Any]]], fonte_id: str, agora: datetime
) -> str | None:
    """Data em que o site do STF parou de responder, se o Pangea/BNP a cobre desde então."""
    if fonte_id not in pangea_bnp.FONTES_OFICIAIS:
        return None
    reserva = [e for e in execucoes.get(RESERVA_DO_STF, []) if e["fase"] == "CONCLUIDA"]
    desde: str | None = None
    for execucao in execucoes[fonte_id]:
        if execucao["fase"] == "CONCLUIDA":
            desde = None
        elif desde is None:
            desde = execucao["inicio"]
    if not reserva or desde is None or reserva[-1]["fim"] < desde:
        return None
    return desde if _dias(reserva[-1]["fim"], agora) <= DIAS_SEM_COLETA else None


def _reserva(conexao: sqlite3.Connection) -> dict[str, Any] | None:
    """Última leitura completa do Pangea/BNP: data e temas a conferir com o site do STF."""
    linha = conexao.execute(
        "SELECT COALESCE(json_extract(contagens_json, '$.lido_em'), criado_em) AS lido_em,"
        " json_extract(contagens_json, '$.a_conferir') AS a_conferir,"
        " json_extract(contagens_json, '$.atualizacao_mais_nova') AS mais_nova"
        " FROM execucao_evento WHERE fonte_id = ? AND fase = 'CONCLUIDA'"
        " AND json_extract(contagens_json, '$.leitura') IN ('completa', 'guardadas')"
        " ORDER BY id DESC LIMIT 1",
        (RESERVA_DO_STF,),
    ).fetchone()
    if linha is None:
        return None
    return {
        "lido_em": linha["lido_em"],
        "atualizacao_mais_nova": linha["mais_nova"],
        "a_conferir": json.loads(linha["a_conferir"]),
    }


def _planilha_do_stf(conexao: sqlite3.Connection) -> dict[str, Any] | None:
    """Última planilha lida: datas e os temas em que ela não bate com o banco."""
    linha = conexao.execute(
        "SELECT criado_em, contagens_json FROM execucao_evento WHERE fonte_id = ?"
        " AND modulo = 'coleta' AND fase = 'CONCLUIDA' ORDER BY id DESC LIMIT 1",
        (stf_planilha_rg.FONTE_ID,),
    ).fetchone()
    if linha is None:
        return None
    dados = json.loads(linha["contagens_json"])
    return {"lida_em": linha["criado_em"], "exportada_em": dados["exportada_em"], **dados["listas"]}


def _reserva_dos_tribunais(conexao: sqlite3.Connection) -> dict[str, str]:
    """Enunciados a conferir na última leitura de cada tribunal pelo Pangea/BNP."""
    a_conferir: dict[str, str] = {}
    for fonte_id in pangea_bnp_tribunais.FONTES:
        linha = conexao.execute(
            "SELECT json_extract(contagens_json, '$.a_conferir') FROM execucao_evento"
            " WHERE fonte_id = ? AND modulo = 'coleta' AND fase = 'CONCLUIDA'"
            " ORDER BY id DESC LIMIT 1",
            (fonte_id,),
        ).fetchone()
        a_conferir |= json.loads(linha[0] or "{}") if linha else {}
    return a_conferir


def _verificacao(conexao: sqlite3.Connection) -> dict[str, Any]:
    """Conferência por boletins e notícias: totais, links e a última execução."""
    execucoes = _execucoes(conexao, verificacao.MODULO).get("acervo", [])
    ultima = execucoes[-1] if execucoes else None
    return {
        **situacao_das_conferencias(conexao),
        "ligada": verificacao.BOLETINS_LIGADOS or verificacao.NOTICIAS_LIGADAS,
        "ultima_execucao": ultima
        and {c: ultima[c] for c in ("inicio", "fase", "erro", "contagens") if c in ultima},
    }


def _sem_fim(conexao: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        {
            "execucao_id": e["execucao_id"],
            "modulo": modulo,
            "fonte_id": fonte,
            "inicio": e["inicio"],
        }
        for modulo in ("coleta", "classificacao", verificacao.MODULO)
        for fonte, lista in _execucoes(conexao, modulo).items()
        for e in lista
        if e["fase"] is None
    ]


def _respostas(conexao: sqlite3.Connection, modelo: str, prompt: str) -> dict[int, dict[str, Any]]:
    """Resposta da IA por ``versao_id``, para um modelo e um prompt."""
    return {
        int(dados["versao_id"]): dados
        for (texto,) in conexao.execute(
            "SELECT dados_json FROM evento WHERE tipo_evento = 'CLASSIFICACAO'"
            " AND json_extract(dados_json, '$.modelo') = ?"
            " AND json_extract(dados_json, '$.prompt_versao') = ? ORDER BY id",
            (modelo, prompt),
        )
        if (dados := json.loads(texto))
    }


def _suspeitos(classificados: Iterable[tuple[str, str, str]]) -> list[dict[str, Any]]:
    """Até 20 casos em que a área é rara no tribunal, da mais rara para a menos rara."""
    por_tribunal: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for external_id, tribunal, area in classificados:
        por_tribunal[tribunal].append((external_id, area))
    casos = []
    for tribunal, itens in por_tribunal.items():
        if len(itens) < MINIMO_DO_TRIBUNAL:
            continue
        areas = Counter(area for _, area in itens)
        for external_id, area in itens:
            parte = areas[area] / len(itens)
            if parte < AREA_RARA:
                caso = {"external_id": external_id, "tribunal": tribunal, "area": area}
                casos.append({**caso, "parte": round(parte, 5)})
    casos.sort(key=lambda c: (c["parte"], c["external_id"]))
    return casos[:MAX_SUSPEITOS]


def _classificacao(conexao: sqlite3.Connection, pasta_dados: Path, modelo: str) -> dict[str, Any]:
    primeira = _respostas(conexao, modelo, classificacao.PROMPT_VERSAO)
    segunda = _respostas(conexao, modelo, classificacao.PROMPT_SEGUNDA)
    na_fila = segunda_pendente = 0
    recusados: list[str] = []
    classificados: list[tuple[str, str, str]] = []
    alvos = classificacao.alvos(conexao, pasta_dados)
    for alvo in alvos:
        resposta = primeira.get(alvo.versao_id)
        if resposta is None:
            na_fila += 1
            continue
        if not resposta["aceita"]:
            resposta = segunda.get(alvo.versao_id)
            if resposta is None:
                segunda_pendente += 1
                continue
            if not resposta["aceita"]:
                recusados.append(alvo.external_id)
                continue
        area = resposta["legal_category_2"][0]
        classificados.append((alvo.external_id, alvo.court_name, area))
    tribunais: dict[str, Counter[str]] = defaultdict(Counter)
    for _, tribunal, area in classificados:
        tribunais[tribunal][area] += 1
    motivos = Counter(str(r["motivo"]).split(":")[0] for r in primeira.values() if not r["aceita"])
    execucoes = _execucoes(conexao, "classificacao").get("acervo", [])
    return {
        "modelo": modelo,
        "textos": len(alvos),
        "classificados": len(classificados),
        "na_fila": na_fila,
        "na_fila_da_segunda_tentativa": segunda_pendente,
        "recusados_duas_vezes": recusados,
        "respostas": len(primeira),
        "rejeitadas": sum(motivos.values()),
        "rejeitadas_por_motivo": dict(motivos.most_common()),
        "por_area": dict(Counter(area for _, _, area in classificados).most_common()),
        "por_tribunal": {t: dict(c.most_common()) for t, c in sorted(tribunais.items())},
        "suspeitos": _suspeitos(classificados),
        "ultima_execucao": execucoes[-1] if execucoes else None,
    }


def _anterior(pasta: Path) -> dict[str, Any] | None:
    arquivos = sorted(pasta.glob("qualidade_*.json"))
    if not arquivos:
        return None
    dados: dict[str, Any] = json.loads(arquivos[-1].read_text(encoding="utf-8"))
    return dados


def _plural(n: int, um: str, varios: str) -> str:
    return f"{_milhar(n)} {um if n == 1 else varios}"


def _milhar(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _pontos(dados: dict[str, Any], anterior: dict[str, Any] | None) -> list[str]:
    """O que merece atenção, uma frase por assunto."""
    pontos = [f"o passo “{passo}” da rodada falhou" for passo in dados["passos_com_falha"]]
    if n := len(dados["fontes_com_falha"]):
        pontos.append(_plural(n, "fonte falhou ou foi pulada", "fontes falharam ou foram puladas"))
    if n := len(dados["fontes_paradas"]):
        fontes = _plural(n, "fonte", "fontes")
        pontos.append(f"{fontes} sem coleta há mais de {DIAS_SEM_COLETA} dias")
    if n := sum(f["dias"] > DIAS_SEM_RELEITURA for f in dados["rodizio"]):
        fontes = _plural(n, "fonte", "fontes")
        pontos.append(f"{fontes} com página sem releitura há mais de {DIAS_SEM_RELEITURA} dias")
    antes_bnp = ((anterior or {}).get("pangea_bnp") or {}).get("a_conferir", {})
    if n := len(set((dados["pangea_bnp"] or {}).get("a_conferir", {})) - set(antes_bnp)):
        temas = _plural(n, "tema novo", "temas novos")
        pontos.append(f"{temas} do STF a conferir com o Pangea/BNP")
    antes_tribunais = (anterior or {}).get("pangea_bnp_tribunais", {})
    if n := len(set(dados["pangea_bnp_tribunais"]) - set(antes_tribunais)):
        textos = _plural(n, "texto novo", "textos novos")
        pontos.append(f"{textos} com problema no Pangea/BNP, fora do STF")
    if n := len(dados["contrariados_com_texto_novo"]):
        textos = _plural(
            n, "tese contrariada pelo STF mudou", "teses contrariadas pelo STF mudaram"
        )
        pontos.append(f"{textos} de texto: conferir se a contradição continua")
    if n := len(dados["sem_origem"]):
        pontos.append(_plural(n, "registro sem origem completa", "registros sem origem completa"))
    conferidos, antes = dados["verificacao"], (anterior or {}).get("verificacao", {})
    if n := len(set(conferidos["divergencias"]) - set(antes.get("divergencias", {}))):
        novas = _plural(n, "divergência nova apontada", "divergências novas apontadas")
        pontos.append(f"{novas} pelos boletins")
    if (ultima := conferidos["ultima_execucao"]) and ultima["fase"] != "CONCLUIDA":
        pontos.append(f"a última verificação não terminou: {ultima['erro']}")
    ia = dados["classificacao"]
    if n := ia["na_fila"] + ia["na_fila_da_segunda_tentativa"]:
        pontos.append(_plural(n, "texto ainda sem classificação", "textos ainda sem classificação"))
    if ultima := ia["ultima_execucao"]:
        if ultima["fase"] != "CONCLUIDA":
            pontos.append(f"a última classificação não terminou: {ultima['erro']}")
        elif "freada" in ultima["contagens"]:
            pontos.append("a classificação parou sozinha: rejeitadas demais")
        elif "sem_a_vez" in ultima["contagens"]:
            pontos.append("a classificação desistiu de esperar a memória do computador")
    antes = (anterior or {}).get("classificacao", {})
    novos = set(ia["recusados_duas_vezes"]) - set(antes.get("recusados_duas_vezes", []))
    if novos:
        pontos.append(_plural(len(novos), "texto novo recusado", "textos novos recusados") + " 2x")
    conhecidos = {c["external_id"] for c in antes.get("suspeitos", [])}
    if n := sum(c["external_id"] not in conhecidos for c in ia["suspeitos"]):
        pontos.append(_plural(n, "caso suspeito novo", "casos suspeitos novos") + " de área")
    return pontos


def medir(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    modelo: str,
    fontes: Sequence[str],
    agora: datetime,
    passos_com_falha: Sequence[str] = (),
) -> dict[str, Any]:
    """Todas as medidas do relatório; ``fontes`` são as da rodada semanal."""
    anterior = _anterior(pasta_dados / "relatorios")
    com_falha, paradas = _fontes(conexao, pasta_dados, fontes, agora)
    enunciados = {
        f"{tribunal} {especie}": int(n)
        for tribunal, especie, n in conexao.execute(
            "SELECT court_name, especie, COUNT(*) FROM enunciado GROUP BY 1, 2 ORDER BY 1, 2"
        )
    }
    antes = anterior["enunciados"] if anterior else {}
    diferencas = {
        grupo: enunciados.get(grupo, 0) - antes.get(grupo, 0)
        for grupo in sorted({*enunciados, *antes})
        if enunciados.get(grupo, 0) != antes.get(grupo, 0)
    }
    linhas = list(linhas_canonicas(conexao, pasta_dados))
    dados: dict[str, Any] = {
        "gerado_em": agora.isoformat(timespec="seconds"),
        "relatorio_anterior": anterior["gerado_em"] if anterior else None,
        "passos_com_falha": list(passos_com_falha),
        "enunciados": enunciados,
        "diferencas": diferencas if anterior else {},
        "fontes_com_falha": com_falha,
        "fontes_paradas": paradas,
        "rodizio": _rodizio(conexao, fontes, agora),
        "pangea_bnp": _reserva(conexao),
        "pangea_bnp_tribunais": _reserva_dos_tribunais(conexao),
        "sem_origem": [
            linha["external_id"]
            for linha in linhas
            if not all((linha["origem"] or {}).get(campo) for campo in ORIGEM_OBRIGATORIA)
        ],
        "contrariados_com_texto_novo": [
            linha["external_id"]
            for linha in linhas
            if contrariado_com_texto_novo(linha["external_id"], linha["sha256_texto"])
        ],
        "teses_nao_vinculantes": dict(
            Counter(
                linha["situacao"]["rotulo"].split(", Tema")[0]
                for linha in linhas
                if linha["motivo_nao_vinculante"] and linha["efeito"] == VINCULANTE
            ).most_common()
        ),
        "irdr_sem_tese": dict(
            Counter(
                linha["court_name"]
                for linha in linhas
                if linha["motivo_sem_tese"] == TESE_NAO_COLETADA
            ).most_common()
        ),
        "planilha_do_stf": _planilha_do_stf(conexao),
        "execucoes_sem_fim": _sem_fim(conexao),
        "verificacao": _verificacao(conexao),
        "classificacao": _classificacao(conexao, pasta_dados, modelo),
    }
    dados["pontos"] = _pontos(dados, anterior)
    return dados


def primeira_linha(dados: dict[str, Any]) -> str:
    """``TUDO CERTO`` ou ``ATENÇÃO: N pontos``."""
    pontos = dados["pontos"]
    return "ATENÇÃO: " + _plural(len(pontos), "ponto", "pontos") if pontos else "TUDO CERTO"


def _alguns(itens: Sequence[str]) -> str:
    resto = len(itens) - NA_TELA
    return ", ".join(itens[:NA_TELA]) + (f" e mais {_milhar(resto)}" if resto > 0 else "")


def _por_cento(parte: int, todo: int) -> str:
    return f"{100 * parte / todo:.1f}%".replace(".", ",") if todo else "0%"


def _data(momento: str | None) -> str:
    return (em_brasilia(momento) or "nunca")[:16]


def _linhas_da_verificacao(conferidos: dict[str, Any], irdr: dict[str, int]) -> list[str]:
    """Até cinco linhas; com o passo desligado, avisa, para o zero não parecer acervo conferido."""

    def com_link(campo: str) -> str:
        links = [f"[{ext}]({url})" for ext, url in conferidos[campo].items()]
        return _milhar(len(links)) + (f": {_alguns(links)}" if links else "")

    linhas = []
    if not conferidos["ligada"]:
        linhas.append("- **Passo desligado na rodada.**")
    if conferidos["ligada"] or conferidos["confirmados"]:
        por_duas = conferidos["teses_por_duas_fontes"]
        linhas += [
            f"- **Enunciados confirmados:** {_milhar(conferidos['confirmados'])}",
            f"- **Teses gravadas por duas fontes:** {_alguns(por_duas) or 'nenhuma'}",
            f"- **Teses em uma só fonte, à espera de outra** (não é tarefa do dono):"
            f" {com_link('teses_localizadas')}",
            f"- **Divergências:** {com_link('divergencias')}",
        ]
    if irdr:
        por_tribunal = ", ".join(f"{tribunal} {n}" for tribunal, n in irdr.items())
        total = _milhar(sum(irdr.values()))
        linhas.append(f"- **IRDR sem a tese, a consultar no tribunal:** {total} ({por_tribunal})")
    return linhas


def texto(dados: dict[str, Any]) -> str:
    """O relatório em Markdown, em uma tela; as listas inteiras ficam no JSON."""
    ia = dados["classificacao"]
    linhas = [primeira_linha(dados), ""]
    linhas += [f"- {ponto}" for ponto in dados["pontos"]]
    linhas += ["", f"Relatório de {_data(dados['gerado_em'])}. Listas inteiras no arquivo `.json`."]

    linhas += ["", "## Completude", ""]
    total = _milhar(sum(dados["enunciados"].values()))
    if dados["relatorio_anterior"] is None:
        mudanca = "primeiro relatório, sem comparação"
    elif dados["diferencas"]:
        mudanca = "desde o anterior: " + _alguns(
            [f"{grupo} {n:+d}" for grupo, n in dados["diferencas"].items()]
        )
    else:
        mudanca = "sem mudança desde o anterior"
    linhas.append(f"- **Enunciados:** {total} ({mudanca})")
    falhas = [
        f"{f['fonte_id']} (última boa: {_data(f['ultima_concluida'])};"
        f" {_plural(f['semanas'] or 0, 'semana', 'semanas')})"
        for f in dados["fontes_com_falha"]
    ]
    linhas.append(f"- **Fontes que falharam ou foram puladas:** {_alguns(falhas) or 'nenhuma'}")
    linhas += [
        f"  - página que o programa não reconheceu, de {f['fonte_id']}: `{f['pagina_guardada']}`"
        for f in dados["fontes_com_falha"]
        if f["pagina_guardada"]
    ]
    linhas += [
        f"  - {f['fonte_id']}: STF: site oficial sem acesso desde {_data(f['acompanhada_desde'])};"
        " acompanhado pelo Pangea/BNP"
        for f in dados["fontes_com_falha"]
        if f["acompanhada_desde"]
    ]
    if reserva := dados["pangea_bnp"]:
        temas = [ext.rsplit(":", 1)[1] for ext in reserva["a_conferir"]]
        linhas.append(
            f"- **Repercussão geral a conferir** (Pangea/BNP lido em {_data(reserva['lido_em'])}):"
            f" {_alguns(temas) or 'nenhum tema'}"
        )
    if planilha := dados["planilha_do_stf"]:
        linhas.append(
            f"- **Planilha do STF:** exportada em {_data(planilha['exportada_em'])},"
            f" lida em {_data(planilha['lida_em'])}"
        )
        for lista, nome in LISTAS_DA_PLANILHA.items():
            if temas := [str(n) for n in planilha.get(lista, [])]:
                linhas.append(f"  - {nome}: {_alguns(temas)}")
    if dados["teses_nao_vinculantes"]:
        rotulos = [f"{rotulo} {_milhar(n)}" for rotulo, n in dados["teses_nao_vinculantes"].items()]
        linhas.append(f"- **Teses guardadas que não contam como vinculantes:** {_alguns(rotulos)}")
    if com_problema := list(dados["pangea_bnp_tribunais"]):
        linhas.append(
            "- **Textos com problema no Pangea/BNP** (fora do STF, não usados):"
            f" {_alguns(com_problema)}"
        )
    paradas = [f["fonte_id"] for f in dados["fontes_paradas"]]
    linhas.append(
        f"- **Sem coleta há mais de {DIAS_SEM_COLETA} dias:** {_alguns(paradas) or 'nenhuma'}"
    )
    if dados["rodizio"]:
        leituras = [f"{f['fonte_id']} em {_data(f['desde'])}" for f in dados["rodizio"]]
        linhas.append(f"- **Leitura mais antiga das fontes em rodízio:** {_alguns(leituras)}")
    linhas.append(f"- **Sem origem completa:** {_alguns(dados['sem_origem']) or 'nenhum'}")
    sem_fim = [f"{e['fonte_id']} em {_data(e['inicio'])}" for e in dados["execucoes_sem_fim"]]
    linhas.append(f"- **Execuções interrompidas, sem registro de fim:** {_alguns(sem_fim) or '0'}")

    linhas += ["", "## Conferência por boletins e notícias", ""]
    linhas += _linhas_da_verificacao(dados["verificacao"], dados["irdr_sem_tese"])

    linhas += ["", "## Classificação por área", ""]
    linhas.append(f"- **Classificados:** {_milhar(ia['classificados'])} de {_milhar(ia['textos'])}")
    linhas.append(
        f"- **Sem classificação:** {_milhar(ia['na_fila'])} na fila,"
        f" {_milhar(ia['na_fila_da_segunda_tentativa'])} à espera da segunda tentativa e"
        f" {_milhar(len(ia['recusados_duas_vezes']))} recusados duas vezes"
    )
    motivos = [
        f"{motivo} ({_por_cento(n, ia['respostas'])})"
        for motivo, n in ia["rejeitadas_por_motivo"].items()
    ]
    linhas.append(
        f"- **Rejeitadas na primeira tentativa:** {_por_cento(ia['rejeitadas'], ia['respostas'])}"
        + (f": {_alguns(motivos)}" if motivos else "")
    )
    areas = [f"{area} {_milhar(n)}" for area, n in ia["por_area"].items()]
    linhas.append(f"- **Por área:** {_alguns(areas) or 'nenhuma'}")
    somas = Counter({t: sum(c.values()) for t, c in ia["por_tribunal"].items()})
    tribunais = [f"{tribunal} {_milhar(n)}" for tribunal, n in somas.most_common()]
    linhas.append(f"- **Por tribunal:** {_alguns(tribunais) or 'nenhum'}")
    linhas += ["", "**Casos suspeitos** (área rara no tribunal; só aviso, nada foi alterado):", ""]
    linhas += [
        f"- `{c['external_id']}`: {c['area']} ({_por_cento(round(c['parte'] * 10**5), 10**5)})"
        for c in ia["suspeitos"]
    ] or ["- nenhum"]
    return "\n".join(linhas) + "\n"


def gravar(dados: dict[str, Any], pasta_dados: Path) -> Path:
    """Grava o ``.json`` e o ``.md``; devolve o caminho do ``.md``."""
    pasta = pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.fromisoformat(dados["gerado_em"]).strftime("%Y%m%d-%H%M%S")
    completo = json.dumps(dados, ensure_ascii=False, indent=1) + "\n"
    (pasta / f"qualidade_{carimbo}.json").write_text(completo, encoding="utf-8")
    destino = pasta / f"qualidade_{carimbo}.md"
    destino.write_text(texto(dados), encoding="utf-8")
    return destino
