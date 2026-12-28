"""Exportação canônica (contrato 1.2) e exportação no formato do ``pandora_96`` (029 a 048).

A exportação só lê o banco; a única escrita é a linha de ``entrega`` que registra o que foi
entregue. Versões marcadas com ``REVISAO_HUMANA`` "erro de extração corrigido" ficam fora do
texto vigente e do histórico.

Contrato canônico: ``docs/contrato_exportacao_v1_2.md``. Formato do ``pandora_96``: plano,
anexo A (um TXT por versão de enunciado, com cabeçalho YAML, na pasta ``raw/legal_case``).
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from claw_precedentes.banco.conexao import agora_utc
from claw_precedentes.efeito import (
    alcance_de,
    conta_como_vinculante,
    efeito_de,
    falta_o_transito,
    motivo_nao_vinculante,
    rotulo_da_situacao,
    rotulo_sem_a_tese,
)
from claw_precedentes.leitura import (
    TESE_NAO_COLETADA,
    itens_cancelados,
    marca_de_superado,
    motivo_sem_tese,
    prevalece_sobre,
    repercussao_geral_negada,
    rotulo_sem_tese,
    tese_nao_coletada,
)
from claw_precedentes.ligacoes import relacionados_nos_dois_sentidos
from claw_precedentes.vocabulario import (
    ValorForaDoVocabulario,
    converter_especie,
    familia_do_tribunal,
    ler_json,
)

CONTRATO_VERSAO = "1.2"
RECEITA_SHA256_TEXTO = "padronizar_v1"
BRASILIA = ZoneInfo("America/Sao_Paulo")
FORA_DA_COMPARACAO = ("conferido_em", "conferido_em_brasilia")
ORIGEM_OBRIGATORIA = ("fonte_id", "fonte_nome", "sitio", "url", "capturado_em")
ORIGEM_NO_PANDORA = (
    "fonte_nome",
    "sitio",
    "url_pagina",
    "capturado_em",
    "capturado_em_brasilia",
    "conferido_em",
)
NOME_ULTIMA = "ULTIMA.json"
EXTERNAL_SOURCE = "claw_precedentes"
FERRAMENTA = "claw_precedentes.exportacao"
MOTIVO_ERRO = "erro de extração corrigido"

TITULOS: dict[str, str] = {
    "SUMULA": "Súmula {n} do {t}",
    "SUMULA_VINCULANTE": "Súmula Vinculante {n} do {t}",
    "TEMA_RG": "Tema {n} de repercussão geral do {t}",
    "TEMA_REPETITIVO": "Tema repetitivo {n} do {t}",
    "IRDR": "IRDR {n} do {t}",
    "IAC": "IAC {n} do {t}",
    "SIRDR": "SIRDR {n} do {t}",
    "PUIL": "PUIL {n} do {t}",
    "CONTROVERSIA": "Controvérsia {n} do {t}",
    "OJ": "OJ {n} da {o} do {t}",
    "PRECEDENTE_NORMATIVO": "Precedente Normativo {n} do {t}",
    "TESE": "Tese {n} do {t}",
    "ENUNCIADO": "Enunciado {n} ({o}) do {t}",
}


class ExportacaoRecusada(RuntimeError):
    """A exportação não pode ser gerada (destino já existe ou registro sem origem completa)."""


@dataclass(frozen=True)
class Resultado:
    """Caminho gerado e contagens."""

    caminho: Path
    contagens: dict[str, Any]
    mudou: bool = True


def _titulo(especie: str, numero: str | None, tribunal: str, orgao: str | None) -> str:
    modelo = TITULOS.get(especie, especie.replace("_", " ").title() + " {n} do {t}")
    return modelo.format(n=numero or "sem número", t=tribunal, o=orgao or "")


def _versoes_erradas(conexao: sqlite3.Connection) -> set[int]:
    erradas: set[int] = set()
    for (dados,) in conexao.execute(
        "SELECT dados_json FROM evento WHERE tipo_evento = 'REVISAO_HUMANA'"
    ):
        conteudo = json.loads(dados)
        if conteudo.get("motivo") == MOTIVO_ERRO and conteudo.get("versao_id_errada"):
            erradas.add(int(conteudo["versao_id_errada"]))
    return erradas


def _nivel_padrao() -> str:
    return str(ler_json("certificacao")["padrao_coletado"])


def em_brasilia(momento_utc: str | None) -> str | None:
    """Momento ISO 8601 em UTC → ``DD/MM/AAAA HH:MM:SS`` no fuso ``America/Sao_Paulo``."""
    if momento_utc is None:
        return None
    momento = datetime.fromisoformat(momento_utc.replace("Z", "+00:00"))
    return momento.astimezone(BRASILIA).strftime("%d/%m/%Y %H:%M:%S")


class _Origens:
    """Capturas, fichas das fontes e última conferência de cada enunciado, lidas uma vez."""

    def __init__(self, conexao: sqlite3.Connection) -> None:
        self.capturas: dict[int, dict[str, Any]] = {
            int(r["id"]): {
                "fonte_id": r["fonte_id"],
                "url": r["url"],
                "capturado_em": r["criado_em"],
                "sha256_bytes": r["sha256_bytes"],
            }
            for r in conexao.execute(
                "SELECT id, fonte_id, url, criado_em, sha256_bytes FROM captura"
            )
        }
        self.fontes: dict[str, tuple[str, dict[str, Any]]] = {
            r["fonte_id"]: (r["descricao"], json.loads(r["enderecos_json"]))
            for r in conexao.execute(
                "SELECT fonte_id, descricao, enderecos_json FROM fonte ORDER BY criado_em, id"
            )
        }
        self.conferidos: dict[str, str] = {}
        for r in conexao.execute(
            "SELECT criado_em, json_extract(contagens_json, '$.memoria.presentes') AS presentes,"
            " json_extract(contagens_json, '$.memoria.nao_vistos') AS nao_vistos"
            " FROM execucao_evento WHERE fase = 'CONCLUIDA' AND modulo = 'coleta'"
            " AND presentes IS NOT NULL ORDER BY criado_em, id"
        ):
            nao_vistos = set(json.loads(r["nao_vistos"] or "[]"))
            for external_id in json.loads(r["presentes"]):
                if external_id not in nao_vistos:
                    self.conferidos[external_id] = r["criado_em"]

    def _pagina(self, fonte_id: str, campos_fonte: dict[str, Any] | None) -> str | None:
        campos = campos_fonte or {}
        ficha = self.fontes.get(fonte_id, ("", {}))[1]
        for endereco in (campos.get("url_pagina"), campos.get("url_lista"), ficha.get("pagina")):
            # endereço com marcador ("?nsul=<n>") é modelo, não página que se abra
            if isinstance(endereco, str) and endereco and not set("<{") & set(endereco):
                return endereco
        return None

    def montar(
        self, external_id: str, captura_id: int | None, campos_fonte: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        """Bloco ``origem`` do contrato para uma captura; ``None`` se ela não existe."""
        captura = self.capturas.get(captura_id) if captura_id is not None else None
        if captura is None:
            return None
        conferido = self.conferidos.get(external_id)
        return {
            **captura,
            "fonte_nome": self.fontes.get(captura["fonte_id"], (None, {}))[0],
            "sitio": urlsplit(captura["url"]).hostname,
            "url_pagina": self._pagina(captura["fonte_id"], campos_fonte),
            "capturado_em_brasilia": em_brasilia(captura["capturado_em"]),
            "conferido_em": conferido,
            "conferido_em_brasilia": em_brasilia(conferido),
        }


def _preenchido(valor: Any) -> str | None:
    return valor if isinstance(valor, str) and valor.strip() else None


def questao_de(
    court_name: str,
    fonte_id: str | None,
    texto: str | None,
    texto_tipo: str | None,
    campos_fonte: dict[str, Any] | None,
) -> str | None:
    """Questão do tema, só quando a fonte a traz separada; nunca extraída do texto."""
    if texto_tipo == "QUESTAO":
        return texto
    campos = campos_fonte or {}
    pangea = campos.get("documento_pangea")
    if (fonte_id or "").startswith("pangea-") and isinstance(pangea, dict):
        return _preenchido(pangea.get("questao"))
    if court_name == "STJ":
        return _preenchido(campos.get("questaoSubmetidaAJulgamento"))
    if court_name == "TRF4" and isinstance(campos.get("campos"), list):
        for campo in campos["campos"]:
            if campo.get("rotulo") == "Controvérsia:":
                return _preenchido(campo.get("valor"))
    if court_name in ("TRF5", "TJDFT"):
        return _preenchido(campos.get("questao"))
    return None


def _uso(
    enunciado: sqlite3.Row,
    situacao: dict[str, Any],
    texto: str | None,
    texto_tipo: str | None,
    sha256_texto: str | None,
    campos_fonte: dict[str, Any] | None,
    literais: list[str | None],
    fonte_id: str | None = None,
) -> dict[str, Any]:
    """Efeito, alcance e o que se pode afirmar do texto; ``rotulo`` vai para ``situacao``."""
    ext, especie = enunciado["external_id"], enunciado["especie"]
    court_name = enunciado["court_name"]
    literal, convertida = situacao["literal"], situacao["convertida"]
    efeito = efeito_de(especie, court_name, literal, campos_fonte, literais)
    sem_tese = motivo_sem_tese(ext, texto_tipo, sha256_texto, texto)
    nao_coletada = tese_nao_coletada(especie, fonte_id, texto_tipo)
    itens = itens_cancelados(campos_fonte, literal, texto)
    sem_transito = falta_o_transito(ext, especie, court_name, literal, convertida, campos_fonte)
    prevalece = prevalece_sobre(ext, sha256_texto)
    rotulo = rotulo_da_situacao(
        especie,
        literal,
        convertida,
        campos_fonte,
        sem_tese,
        itens,
        literais,
        rotulo_sem_tese(ext, sha256_texto),
        sem_transito,
        prevalece,
    )
    if nao_coletada:
        sem_tese, rotulo = TESE_NAO_COLETADA, rotulo_sem_a_tese(literal, convertida, rotulo)
    return {
        "efeito": efeito.valor,
        "motivo_efeito": efeito.motivo,
        "alcance": alcance_de(court_name),
        "conta_como_vinculante": conta_como_vinculante(
            efeito.valor, texto_tipo, sem_tese, convertida, sem_transito or prevalece is not None
        ),
        "motivo_nao_vinculante": motivo_nao_vinculante(
            efeito, texto_tipo, sem_tese, convertida, rotulo, sem_transito, prevalece
        ),
        "prevalece": prevalece,
        "motivo_sem_tese": sem_tese,
        "itens_cancelados": [asdict(i) for i in itens],
        "rotulo": rotulo,
    }


def _suspensao_nacional(eventos: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Última suspensão nacional informada pela fonte; ``None`` se ela nunca informou."""
    achados = [e["dados"] for e in eventos if e["tipo"] == "SUSPENSAO"]
    return {k: achados[-1].get(k) for k in ("situacao", "data", "fim")} if achados else None


def linhas_canonicas(conexao: sqlite3.Connection, pasta_dados: Path) -> Iterator[dict[str, Any]]:
    """Um dicionário por enunciado, no contrato canônico 1.2, em ordem de ``external_id``."""
    origens = _Origens(conexao)
    erradas = _versoes_erradas(conexao)
    nivel = _nivel_padrao()
    versoes: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for linha in conexao.execute(
        "SELECT v.id, v.criado_em, v.external_id, v.captura_id, v.sha256_texto, v.texto_tipo,"
        " v.caminho_txt, v.campos_fonte_json FROM versao_enunciado v ORDER BY v.id"
    ):
        versoes[linha["external_id"]].append(linha)
    eventos: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for linha in conexao.execute(
        "SELECT id, criado_em, external_id, fonte_id, tipo_evento, dados_json, captura_id"
        " FROM evento WHERE external_id IS NOT NULL AND tipo_evento <> 'CLASSIFICACAO'"
        " ORDER BY criado_em, id"
    ):
        eventos[linha["external_id"]].append(
            {
                "id": linha["id"],
                "criado_em": linha["criado_em"],
                "tipo": linha["tipo_evento"],
                "fonte_id": linha["fonte_id"],
                "captura_id": linha["captura_id"],
                "dados": json.loads(linha["dados_json"]),
            }
        )
    ligados = relacionados_nos_dois_sentidos(
        (ext, [d["relacionados"] for e in lista if "relacionados" in (d := e["dados"])][-1])
        for ext, lista in eventos.items()
        if any("relacionados" in e["dados"] for e in lista if e["tipo"] == "LIGACAO")
    )
    for enunciado in conexao.execute(
        "SELECT external_id, court_name, especie, orgao, numero FROM enunciado ORDER BY external_id"
    ):
        ext = enunciado["external_id"]
        validas = [v for v in versoes.get(ext, []) if v["id"] not in erradas]
        situacao: dict[str, Any] = {"literal": None, "convertida": None, "data": None}
        literais: list[str | None] = []
        captura_da_coleta: int | None = None
        for evento in eventos.get(ext, []):
            if evento["tipo"] in ("COLETA", "MUDANCA_SITUACAO"):
                dados = evento["dados"]
                if evento["tipo"] == "COLETA":
                    captura_da_coleta = evento["captura_id"]
                situacao = {
                    "literal": dados.get("situacao", dados.get("situacao_nova")),
                    "convertida": dados.get("situacao_convertida"),
                    "data": evento["criado_em"],
                }
                literais.append(situacao["literal"])
        vigente = validas[-1] if validas else None
        texto = None
        if vigente is not None:
            texto = (pasta_dados / vigente["caminho_txt"]).read_bytes().decode("utf-8")
        texto_tipo = vigente["texto_tipo"] if vigente else None
        sha256_texto = vigente["sha256_texto"] if vigente else None
        campos_fonte = json.loads(vigente["campos_fonte_json"]) if vigente else None
        origem = origens.montar(
            ext, vigente["captura_id"] if vigente else captura_da_coleta, campos_fonte
        )
        if marca_de_superado(ext, sha256_texto) is not None:
            situacao["convertida"] = "superado"
        uso = _uso(
            enunciado,
            situacao,
            texto,
            texto_tipo,
            sha256_texto,
            campos_fonte,
            literais,
            origem["fonte_id"] if origem else None,
        )
        situacao["rotulo"] = uso.pop("rotulo")
        familia = familia_do_tribunal(enunciado["court_name"])
        try:
            conversao = converter_especie(enunciado["especie"], familia)
            pandora: dict[str, Any] = {
                "legal_case_type": conversao.legal_case_type,
                "precedent_hierarchy": conversao.precedent_hierarchy,
                "motivo": conversao.motivo,
            }
        except ValorForaDoVocabulario as erro:
            pandora = {"legal_case_type": None, "precedent_hierarchy": None, "motivo": str(erro)}
        perdas = [
            {"campo": campo, "motivo": pandora["motivo"]}
            for campo in ("legal_case_type", "precedent_hierarchy")
            if pandora[campo] is None
        ]
        if situacao["literal"] is not None and situacao["convertida"] is None:
            perdas.append(
                {"campo": "precedent_status", "motivo": "situação sem conversão na tabela fixa"}
            )
        if texto is None:
            perdas.append({"campo": "main_text", "motivo": "a fonte mostra o enunciado sem texto"})
        yield {
            "contrato_versao": CONTRATO_VERSAO,
            "external_id": ext,
            "court_name": enunciado["court_name"],
            "especie": enunciado["especie"],
            "orgao": enunciado["orgao"],
            "numero": enunciado["numero"],
            "document_title": _titulo(
                enunciado["especie"],
                enunciado["numero"],
                enunciado["court_name"],
                enunciado["orgao"],
            ),
            "texto": texto,
            "texto_tipo": texto_tipo,
            "sha256_texto": sha256_texto,
            "receita_sha256_texto": RECEITA_SHA256_TEXTO,
            "questao": questao_de(
                enunciado["court_name"],
                origem["fonte_id"] if origem else None,
                texto,
                texto_tipo,
                campos_fonte,
            ),
            **uso,
            "suspensao_nacional": _suspensao_nacional(eventos.get(ext, [])),
            "temas_relacionados": ligados.get(ext, []),
            "versoes": [
                {
                    "versao_id": v["id"],
                    "criado_em": v["criado_em"],
                    "texto_tipo": v["texto_tipo"],
                    "sha256_texto": v["sha256_texto"],
                    "caminho_txt": v["caminho_txt"],
                    "captura_id": v["captura_id"],
                }
                for v in validas
            ],
            "situacao": situacao,
            "campos_fonte": campos_fonte,
            "origem": origem,
            "nivel_certificacao": nivel,
            "pandora": pandora,
            "perdas": perdas,
            "eventos": eventos.get(ext, []),
        }


def _linhas_com_origem(conexao: sqlite3.Connection, pasta_dados: Path) -> list[dict[str, Any]]:
    """Todas as linhas; recusa a exportação se algum registro não disser de onde veio."""
    linhas = list(linhas_canonicas(conexao, pasta_dados))
    casos = []
    for linha in linhas:
        origem = linha["origem"] or {}
        faltam = [campo for campo in ORIGEM_OBRIGATORIA if not origem.get(campo)]
        if faltam:
            casos.append(f"{linha['external_id']} (falta {', '.join(faltam)})")
    if casos:
        raise ExportacaoRecusada(f"{len(casos)} registros sem origem completa: " + "; ".join(casos))
    return linhas


def _registrar_entrega(
    conexao: sqlite3.Connection,
    consumidor: str,
    conteudo: dict[str, Any],
    caminho: Path,
    pasta_dados: Path,
) -> None:
    conexao.execute(
        "INSERT INTO entrega (criado_em, ferramenta, consumidor, contrato_versao, conteudo_json,"
        " caminho_saida) VALUES (?, ?, ?, ?, ?, ?)",
        (
            agora_utc(),
            FERRAMENTA,
            consumidor,
            CONTRATO_VERSAO,
            json.dumps(conteudo, ensure_ascii=False, sort_keys=True),
            caminho.relative_to(pasta_dados).as_posix(),
        ),
    )
    conexao.commit()


def _carimbo(agora: datetime | None) -> str:
    return (agora or datetime.now(UTC)).strftime("%Y%m%d-%H%M%S")


def _serializar(linha: dict[str, Any]) -> str:
    return json.dumps(linha, ensure_ascii=False, sort_keys=True)


def _sha256_conteudo(linhas: list[dict[str, Any]]) -> str:
    """Impressão das linhas sem a data da última conferência, que muda a cada coleta."""
    resumo = hashlib.sha256()
    for linha in linhas:
        origem = {k: v for k, v in linha["origem"].items() if k not in FORA_DA_COMPARACAO}
        resumo.update(_serializar({**linha, "origem": origem}).encode("utf-8") + b"\n")
    return "sha256:" + resumo.hexdigest()


def _ultima_entrega(conexao: sqlite3.Connection, consumidor: str) -> sqlite3.Row | None:
    linha: sqlite3.Row | None = conexao.execute(
        "SELECT criado_em, contrato_versao, conteudo_json, caminho_saida FROM entrega"
        " WHERE consumidor = ? ORDER BY criado_em DESC, id DESC LIMIT 1",
        (consumidor,),
    ).fetchone()
    return linha


def _gravar_inteiro(destino: Path, conteudo: bytes) -> None:
    """Grava ao lado e troca de nome: quem lê nunca vê o arquivo pela metade."""
    provisorio = destino.with_name(destino.name + ".parcial")
    provisorio.write_bytes(conteudo)
    os.replace(provisorio, destino)


def _apontar_ultima(conexao: sqlite3.Connection, pasta_dados: Path) -> None:
    """Reescreve ``ULTIMA.json`` com a última entrega canônica e a hora desta verificação."""
    entrega = _ultima_entrega(conexao, "canonico")
    if entrega is None:
        return
    caminho = pasta_dados / entrega["caminho_saida"]
    dados = {
        "arquivo": caminho.name,
        "sha256_arquivo": json.loads(entrega["conteudo_json"])["sha256_arquivo"],
        "contrato_versao": entrega["contrato_versao"],
        "gerado_em": entrega["criado_em"],
        "verificado_em": agora_utc(),
    }
    corpo = json.dumps(dados, ensure_ascii=False, indent=1) + "\n"
    _gravar_inteiro(caminho.with_name(NOME_ULTIMA), corpo.encode("utf-8"))


def exportar_canonico(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    agora: datetime | None = None,
    se_mudou: bool = False,
) -> Resultado:
    """Grava ``dados/exportacoes/canonico_<data>.jsonl``, a entrega e ``ULTIMA.json``.

    Com ``se_mudou``, só gera arquivo se o conteúdo for diferente do da última entrega; senão
    devolve o arquivo dela, com ``mudou`` falso.
    """
    linhas = _linhas_com_origem(conexao, pasta_dados)
    sha256_conteudo = _sha256_conteudo(linhas)
    if se_mudou:
        ultima = _ultima_entrega(conexao, "canonico")
        if ultima is not None:
            anterior = pasta_dados / ultima["caminho_saida"]
            dados = json.loads(ultima["conteudo_json"])
            if dados.get("sha256_conteudo") == sha256_conteudo and anterior.exists():
                _apontar_ultima(conexao, pasta_dados)
                return Resultado(anterior, dados, mudou=False)
    destino = pasta_dados / "exportacoes" / f"canonico_{_carimbo(agora)}.jsonl"
    if destino.exists():
        raise ExportacaoRecusada(f"exportação já existe: {destino}")
    destino.parent.mkdir(parents=True, exist_ok=True)
    contagens: Counter[str] = Counter()
    perdas: Counter[str] = Counter()
    efeitos: Counter[str] = Counter()
    for linha in linhas:
        contagens["enunciados"] += 1
        contagens["com_texto"] += int(linha["texto"] is not None)
        contagens["versoes"] += len(linha["versoes"])
        contagens["conta_como_vinculante"] += int(linha["conta_como_vinculante"])
        efeitos[linha["efeito"] or "sem efeito"] += 1
        for perda in linha["perdas"]:
            perdas[perda["campo"]] += 1
    corpo = "".join(_serializar(linha) + "\n" for linha in linhas).encode("utf-8")
    _gravar_inteiro(destino, corpo)
    conteudo = {
        "contagens": dict(contagens),
        "efeitos": dict(efeitos),
        "perdas_por_campo": dict(perdas),
        "sha256_arquivo": "sha256:" + hashlib.sha256(corpo).hexdigest(),
        "sha256_conteudo": sha256_conteudo,
    }
    _registrar_entrega(conexao, "canonico", conteudo, destino, pasta_dados)
    _apontar_ultima(conexao, pasta_dados)
    return Resultado(destino, conteudo)


def _yaml(valor: Any) -> str:
    """Valor como escalar YAML seguro (JSON é subconjunto do YAML 1.2)."""
    return json.dumps(valor, ensure_ascii=False)


def _versao_completa(
    conexao: sqlite3.Connection,
    pasta_dados: Path,
    origens: _Origens,
    linha: dict[str, Any],
    versao: dict[str, Any],
) -> dict[str, Any]:
    """Versão com texto, origem e conclusões próprias (a versão antiga tem a sua captura)."""
    texto = (pasta_dados / versao["caminho_txt"]).read_bytes().decode("utf-8")
    if versao["versao_id"] == linha["versoes"][-1]["versao_id"]:
        proprios = {k: linha[k] for k in ("origem", "motivo_sem_tese", "itens_cancelados")}
        return {**versao, "texto": texto, **proprios}
    campos = json.loads(
        conexao.execute(
            "SELECT campos_fonte_json FROM versao_enunciado WHERE id = ?", (versao["versao_id"],)
        ).fetchone()[0]
    )
    ext = linha["external_id"]
    origem = origens.montar(ext, versao["captura_id"], campos) or {}
    return {
        **versao,
        "texto": texto,
        # o texto antigo não é mais o que a fonte mostra: não tem data de conferência
        "origem": {**origem, "conferido_em": None, "conferido_em_brasilia": None},
        "motivo_sem_tese": motivo_sem_tese(
            ext, versao["texto_tipo"], versao["sha256_texto"], texto
        ),
        "itens_cancelados": [asdict(i) for i in itens_cancelados(campos, None, texto)],
    }


def _perdas_pandora(linha: dict[str, Any]) -> list[dict[str, Any]]:
    """Perdas da linha e, na repercussão geral negada, o nível que não se exporta."""
    perdas: list[dict[str, Any]] = list(linha["perdas"])
    if _rg_negada(linha):
        perdas.append(
            {"campo": "precedent_hierarchy", "motivo": "repercussão geral negada: sem nível"}
        )
    return perdas


def _rg_negada(linha: dict[str, Any]) -> bool:
    return repercussao_geral_negada(
        linha["especie"], linha["situacao"]["literal"], linha["campos_fonte"]
    )


def cabecalho_pandora(linha: dict[str, Any], versao: dict[str, Any]) -> dict[str, Any]:
    """Campos do cabeçalho do TXT do ``pandora_96`` (só os que têm valor).

    ``versao`` vem de ``_versao_completa``. Versão anterior nunca conta como vinculante.
    """
    vigente = versao["versao_id"] == linha["versoes"][-1]["versao_id"]
    situacao = linha["situacao"]
    origem = versao["origem"]
    campos: dict[str, Any] = {
        "court_name": linha["court_name"],
        "legal_case_type": linha["pandora"]["legal_case_type"],
        "document_title": linha["document_title"],
        "precedent_hierarchy": (
            None if _rg_negada(linha) else linha["pandora"]["precedent_hierarchy"]
        ),
        "external_id": linha["external_id"],
        "external_source": EXTERNAL_SOURCE,
        "source_url": origem.get("url"),
    }
    if vigente:
        campos["precedent_status"] = situacao["convertida"]
        campos["precedent_status_source"] = situacao["literal"]
        campos["precedent_status_date"] = situacao["data"]
    if versao["texto_tipo"] == "TESE":
        if versao["motivo_sem_tese"] is None and linha["efeito"] is not None:
            campos["binding_thesis_text"] = versao["texto"]
    elif versao["texto_tipo"] == "EMENTA":
        campos["case_summary"] = versao["texto"]
    campos["source_metadata"] = {
        "contrato_versao": CONTRATO_VERSAO,
        "nivel_certificacao": linha["nivel_certificacao"],
        "versao_id": versao["versao_id"],
        "versao_vigente": vigente,
        "texto_tipo": versao["texto_tipo"],
        "sha256_texto": versao["sha256_texto"],
        "captura_id": versao["captura_id"],
        "perdas": _perdas_pandora(linha),
        **{k: origem.get(k) for k in ORIGEM_NO_PANDORA},
        "efeito": linha["efeito"],
        "motivo_efeito": linha["motivo_efeito"],
        "alcance": linha["alcance"],
        "conta_como_vinculante": vigente and linha["conta_como_vinculante"],
        "motivo_nao_vinculante": linha["motivo_nao_vinculante"] if vigente else None,
        "prevalece": linha["prevalece"] if vigente else None,
        "motivo_sem_tese": versao["motivo_sem_tese"],
        "itens_cancelados": versao["itens_cancelados"],
        "rotulo": situacao["rotulo"] if vigente else None,
    }
    return {k: v for k, v in campos.items() if v is not None}


def exportar_pandora(
    conexao: sqlite3.Connection, pasta_dados: Path, agora: datetime | None = None
) -> Resultado:
    """Grava ``dados/exportacoes/pandora_96_<data>/raw/legal_case/*.txt`` (anexo A)."""
    raiz = pasta_dados / "exportacoes" / f"pandora_96_{_carimbo(agora)}"
    if raiz.exists():
        raise ExportacaoRecusada(f"exportação já existe: {raiz}")
    linhas = _linhas_com_origem(conexao, pasta_dados)
    origens = _Origens(conexao)
    pasta = raiz / "raw" / "legal_case"
    pasta.mkdir(parents=True)
    contagens: Counter[str] = Counter()
    nao_exportados: Counter[str] = Counter()
    perdas: Counter[str] = Counter()
    for linha in linhas:
        if linha["pandora"]["legal_case_type"] is None:
            tipo = f"{linha['court_name']}:{linha['especie']}"
            nao_exportados[f"{tipo}: {linha['pandora']['motivo']}"] += 1
            continue
        if not linha["versoes"]:
            nao_exportados["sem texto"] += 1
            continue
        for perda in _perdas_pandora(linha):
            perdas[perda["campo"]] += 1
        for versao in linha["versoes"]:
            dados = _versao_completa(conexao, pasta_dados, origens, linha, versao)
            cabecalho = cabecalho_pandora(linha, dados)
            nome = linha["external_id"].replace(":", "_") + f"_v{versao['versao_id']}.txt"
            corpo = "---\n" + "".join(f"{k}: {_yaml(v)}\n" for k, v in cabecalho.items())
            corpo += "---\n" + dados["texto"] + "\n"
            (pasta / nome).write_text(corpo, encoding="utf-8")
            contagens["arquivos"] += 1
        contagens["enunciados"] += 1
    conteudo = {
        "contagens": dict(contagens),
        "nao_exportados": dict(nao_exportados),
        "perdas_por_campo": dict(perdas),
    }
    (raiz / "manifesto.json").write_text(
        json.dumps(conteudo, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )
    _registrar_entrega(conexao, "pandora_96", conteudo, raiz, pasta_dados)
    return Resultado(raiz, conteudo)
