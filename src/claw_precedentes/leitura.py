"""Conclusões calculadas na leitura do acervo, sem alterar o banco (035, 037, 039 e 048).

O banco guarda o que a fonte publicou. Aqui se responde, por tabela fixa e sem IA, se a
repercussão geral foi negada, se um texto gravado como tese não é tese, se a própria fonte o
declara superado, quais itens foram cancelados, se a fonte informa o trânsito em julgado do próprio
incidente e se o STF contrariou a tese.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from typing import Any

from claw_precedentes.vocabulario import converter_situacao, ler_json

SITUACAO_RG_NEGADA = "Sem repercussão geral (lista de teses)"
CAMPO_RG = "Repercussão geral:"
PREFIXO_RG_NEGADA = "Não há repercussão geral"
PREFIXO_RG_NEGADA_NA_PLANILHA = "RG negada"
TST_VINCULANTE_SEM_ACORDAO = (
    "Precedente vinculante (lista oficial do TST), aguardando a publicação do acórdão"
)
TST_JULGADO_SEM_ACORDAO = (
    "Tema julgado (tabela completa do TST), aguardando a publicação do acórdão"
)
SITUACOES_SEM_ACORDAO = frozenset({TST_VINCULANTE_SEM_ACORDAO, TST_JULGADO_SEM_ACORDAO})
"""Tese julgada cujo acórdão ainda não foi publicado: não conta como vinculante."""

_ROMANO = r"[IVXLC]+(?!\w)"
_NUMERO = r"\d{1,2}(?:\.\d{1,2})*"
# "2" e "3.1" são itens; "5/3/2024", "5.3.2024", "13.467" e "5 de março" não são
_ARABICO = (
    rf"{_NUMERO}(?!\w|[./-]\d|\s+de\s+(?i:janeiro|fevereiro|março|abril|maio|junho|julho|agosto"
    r"|setembro|outubro|novembro|dezembro)\b)"
)
_ALINEA = r"(?:\s*,?\s*(?i:alínea)\s*[“\"'‘]?[a-z](?!\w)[”\"'’]?)?"
_ELEMENTO = rf"(?:{_ROMANO}|{_ARABICO}){_ALINEA}"
_LISTA = rf"{_ELEMENTO}(?:(?:\s*,\s*(?:e\s+)?|\s+e\s+)(?:(?i:ite(?:m|ns))\s+)?{_ELEMENTO})*"
_CANCELADOS = re.compile(
    rf"(?i:\bcancelados?\s+(?:os?\s+)?ite(?:m|ns))\s+(?P<depois>{_LISTA})"
    rf"|(?i:\bite(?:m|ns))\s+(?P<antes>{_LISTA})"
    r"(?i:\s+da\s+súmula\s+n[.ºo°]*\s*\d+)?\s+(?i:cancelados?\b)"
    rf"|(?i:\bexcluir\s+do\s+acórdão\s+a\s+tese\s+jurídica\s+n[.ºo°]*)\s*(?P<tese>{_ARABICO})"
    r"(?i:,\s+em\s+razão\s+d[^;\n]+)?"
)
_PARTES = re.compile(
    rf"(?P<item>[IVXLC]+|{_NUMERO})(?!\w)(?:\s*,?\s*(?i:alínea)\s*[“\"'‘]?(?P<alinea>[a-z])(?!\w))?"
)
_COMECO_DE_ITEM = r"(?:^|[\n.;:!?”\"»)]\s*)"
_TRACO = r"\s*\*?\s*[-–—]"
_MARCA_DE_ITEM = re.compile(rf"{_COMECO_DE_ITEM}(?P<item>[IVXLC]+){_TRACO}")
_MARCA_ARABICA = re.compile(
    rf"^[^\S\n]*(?P<item>{_NUMERO})(?:[.)]|[^\S\n]*[-–—])(?!\d)", re.MULTILINE
)


@dataclass(frozen=True)
class ItemCancelado:
    """Item (e alínea) cancelado, se o texto guardado ainda o traz e o trecho que justifica."""

    item: str
    alinea: str | None
    no_texto_vigente: bool
    marca: str


def repercussao_geral_negada(
    especie: str, situacao_literal: str | None, campos_fonte: dict[str, Any] | None
) -> bool:
    """O STF negou a repercussão geral: pela lista de teses, pela planilha ou pela página do tema.

    Tema cancelado não é tema negado, mesmo que a página ainda mostre a negativa.
    """
    literal = situacao_literal or ""
    if especie != "TEMA_RG" or literal.casefold().startswith("cancelad"):
        return False
    if literal == SITUACAO_RG_NEGADA or literal.startswith(PREFIXO_RG_NEGADA_NA_PLANILHA):
        return True
    campos = (campos_fonte or {}).get("campos")
    valor = campos.get(CAMPO_RG) if isinstance(campos, dict) else None
    return str(valor or "").strip().startswith(PREFIXO_RG_NEGADA)


def estado_da_rg(situacao_literal: str | None, campos_fonte: dict[str, Any] | None) -> str | None:
    """``negada`` ou a situação convertida do tema; ``None`` quando não dá para comparar."""
    convertida = None if situacao_literal is None else converter_situacao("STF", situacao_literal)
    if convertida != "cancelado" and repercussao_geral_negada(
        "TEMA_RG", situacao_literal, campos_fonte
    ):
        return "negada"
    return convertida


def _juntar(texto: str) -> str:
    return " ".join(texto.split()).casefold()


@cache
def _tabela_sem_tese() -> dict[str, Any]:
    dados = ler_json("textos_sem_tese")
    return {
        "prefixos": tuple((_juntar(p["prefixo"]), str(p["motivo"])) for p in dados["prefixos"]),
        "sufixos": tuple(
            (_juntar(s["sufixo"]).removesuffix("."), str(s["motivo"])) for s in dados["sufixos"]
        ),
        "sem_conteudo": str(dados["sem_conteudo"]["motivo"]),
        "registros": {
            (r["external_id"], r["sha256_texto"]): str(r["motivo"]) for r in dados["registros"]
        },
        "rotulos": {
            (r["external_id"], r["sha256_texto"]): str(r["rotulo"])
            for r in dados["registros"]
            if "rotulo" in r
        },
        "superados": {
            (r["external_id"], r["sha256_texto"]): str(r["marca"]) for r in dados["superados"]
        },
    }


def motivo_sem_tese(
    external_id: str, texto_tipo: str | None, sha256_texto: str | None, texto: str | None
) -> str | None:
    """Por que um texto não é tese (ou enunciado) em vigor; ``None`` quando é, ou não se aplica.

    Os casos conferidos um a um valem para ``TESE`` e ``ENUNCIADO``; as regras, só para ``TESE``.
    """
    if texto_tipo not in ("TESE", "ENUNCIADO") or texto is None:
        return None
    tabela = _tabela_sem_tese()
    registro: str | None = tabela["registros"].get((external_id, sha256_texto))
    if registro is not None:
        return registro
    if texto_tipo != "TESE":
        return None
    if not any(c.isalpha() for c in texto):
        return str(tabela["sem_conteudo"])
    normal = _juntar(texto)
    for prefixo, motivo in tabela["prefixos"]:
        if normal.startswith(prefixo):
            return str(motivo)
    for sufixo, motivo in tabela["sufixos"]:
        if normal.removesuffix(".").endswith(sufixo):
            return str(motivo)
    return None


def rotulo_sem_tese(external_id: str, sha256_texto: str | None) -> str | None:
    """Rótulo próprio de um caso conferido, no lugar de "Sem tese firmada"."""
    rotulo: str | None = _tabela_sem_tese()["rotulos"].get((external_id, sha256_texto))
    return rotulo


def marca_de_superado(external_id: str, sha256_texto: str | None) -> str | None:
    """Trecho em que a fonte declara superada a tese deste texto (``TESE`` ou ``QUESTAO``)."""
    marca: str | None = _tabela_sem_tese()["superados"].get((external_id, sha256_texto))
    return marca


def _no_texto(texto: str | None, item: str, alinea: str | None) -> bool:
    """O texto ainda traz o item (``II - …`` ou ``2. …``) e, se houver, a alínea dentro dele."""
    padrao = _MARCA_ARABICA if item[0].isdigit() else _MARCA_DE_ITEM
    marcas = list(padrao.finditer(texto or ""))
    for i, marca in enumerate(marcas):
        if marca.group("item") != item:
            continue
        if alinea is None:
            return True
        fim = marcas[i + 1].start() if i + 1 < len(marcas) else None
        corpo = (texto or "")[marca.end() : fim]
        if re.search(rf"(?<!\w){alinea}\)", corpo):
            return True
    return False


def itens_cancelados(
    campos_fonte: dict[str, Any] | None, situacao_literal: str | None, texto: str | None
) -> list[ItemCancelado]:
    """Itens que a fonte declara cancelados, sem repetir, na ordem em que aparecem.

    Fontes, nesta ordem: ``cabecalho``, situação literal e ``documento_pangea.observacao``.
    O mesmo item em duas fontes fica com a marca da primeira.
    """
    campos = campos_fonte or {}
    pangea = campos.get("documento_pangea")
    fontes = (
        campos.get("cabecalho"),
        situacao_literal,
        pangea.get("observacao") if isinstance(pangea, dict) else None,
    )
    achados: dict[tuple[str, str | None], ItemCancelado] = {}
    for fonte in fontes:
        if not isinstance(fonte, str):
            continue
        for trecho in _CANCELADOS.finditer(fonte):
            lista = trecho.group("depois") or trecho.group("antes") or trecho.group("tese")
            for parte in _PARTES.finditer(lista):
                chave = (parte.group("item"), parte.group("alinea"))
                if chave not in achados:
                    achados[chave] = ItemCancelado(
                        *chave, no_texto_vigente=_no_texto(texto, *chave), marca=trecho.group(0)
                    )
    return list(achados.values())


# --- IRDR sem tese do Pangea/BNP (brief 047) ---------------------------------------------

TESE_NAO_COLETADA = (
    "Tese não coletada: o texto do Pangea/BNP não é confiável para IRDR. Consultar o tribunal."
)


def tese_nao_coletada(especie: str, fonte_id: str | None, texto_tipo: str | None) -> bool:
    """IRDR que o banco só conhece pelo Pangea/BNP, sem a tese."""
    do_bnp = (fonte_id or "").startswith("pangea-bnp-")
    return especie == "IRDR" and do_bnp and texto_tipo in (None, "QUESTAO")


# --- Trânsito em julgado e tese contrariada (brief 048) ----------------------------------

_TRANSITO = re.compile(r"\b(?:transito|transitad[oa]|transitou)\s+(?:em\s+)?julgado\b")
_ANTES_NEGA = re.compile(
    r"\b(?:sem|nao|ate o|aguarda\w*(?: o)?|pendentes? de|pendencia de)\s*$"
    # processo citado: "REsp 123/UF", "Processo Paradigma nº 123", "Tema 7"
    r"|\b(?:a?resp|e?aresp|re|are|rr|airr|rms|ai|tema|processo(?: paradigma)?|recurso \w+)\s*"
    r"(?:n[o.\s]{0,3})?\d[^;]*$"
)
_DEPOIS_NEGA = re.compile(r"^\s*[:-]?\s*(?:pendente|nao\b)")
_FIM_DE_FRASE = re.compile(r"[.;]\s|\s/\s|\n|\.(?=[a-z])")
_DATA = r"\d{1,2}/\d{1,2}/\d{4}"
_TRANSITO_NA_OBSERVACAO = re.compile(rf"data do transito em julgado:\s*{_DATA}")


def _simples(texto: str) -> str:
    """Minúsculas, sem acento e com um espaço só; quebras de linha ficam."""
    sem = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"[^\S\n]+", " ", sem.replace("\r", "\n")).casefold()


def _campos_de_transito(campos_fonte: dict[str, Any] | None) -> Iterator[bool]:
    """O que os campos próprios de data dizem do trânsito do incidente."""
    campos = campos_fonte or {}
    pangea = campos.get("documento_pangea")
    if isinstance(pangea, dict):
        observacao = _simples(str(pangea.get("observacao") or ""))
        yield _TRANSITO_NA_OBSERVACAO.search(observacao) is not None
    api = campos.get("item_api")
    if isinstance(api, dict):
        yield bool(api.get("DtTransitoJulg"))
    rotulados = campos.get("campos")
    if isinstance(rotulados, dict):
        pares = list(rotulados.items())
    elif isinstance(rotulados, list):
        pares = [(c.get("rotulo"), c.get("valor")) for c in rotulados if isinstance(c, dict)]
    else:
        pares = []
    for rotulo, valor in pares:
        yield (
            re.fullmatch(r"(?:datas?:? )?transito (?:em )?julgado:?", _simples(str(rotulo or "")))
            is not None
            and re.match(rf"\s*{_DATA}", str(valor or "")) is not None
        )


def transito_informado(
    situacao_literal: str | None, campos_fonte: dict[str, Any] | None = None
) -> bool:
    """A fonte informa o trânsito em julgado do próprio incidente, na situação ou em campo próprio.

    Não vale o trânsito de outro processo citado, o negado ("sem trânsito") nem o pendente.
    """
    texto, inicio = _simples(situacao_literal or ""), 0
    for fim in [*(m.end() for m in _FIM_DE_FRASE.finditer(texto)), len(texto)]:
        frase, inicio = texto[inicio:fim], fim
        for marca in _TRANSITO.finditer(frase):
            antes, depois = frase[: marca.start()], frase[marca.end() :]
            if not _ANTES_NEGA.search(antes) and not _DEPOIS_NEGA.match(depois):
                return True
    return any(_campos_de_transito(campos_fonte))


@cache
def _superados_pelo_stf() -> dict[str, dict[str, str]]:
    return {str(e["external_id"]): e for e in ler_json("superados_pelo_stf")["entradas"]}


def prevalece_sobre(external_id: str, sha256_texto: str | None) -> str | None:
    """Tema do STF que contraria este texto, pela lista conferida; ``None`` se não há."""
    entrada = _superados_pelo_stf().get(external_id)
    if entrada is None or entrada["sha256_texto"] != sha256_texto:
        return None
    return entrada["prevalece"]


def contrariado_com_texto_novo(external_id: str, sha256_texto: str | None) -> bool:
    """O tribunal trocou o texto depois da conferência: a contradição precisa ser relida."""
    entrada = _superados_pelo_stf().get(external_id)
    return entrada is not None and entrada["sha256_texto"] != sha256_texto
