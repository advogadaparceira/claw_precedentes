"""O que a IA lê numa página, e a conferência literal que o código faz de cada campo.

A IA só copia. Campo que não está na página fica vazio, e a tese guardada é o pedaço da própria
página, nunca o que o modelo escreveu.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from typing import Any

from claw_precedentes.comum.llm import json_reparo
from claw_precedentes.comum.llm.provedor import ProvedorLLM
from claw_precedentes.verificacao.paginas import Pagina, data_iso, sem_acento

PROMPT_VERSAO = "ver_v1"
MAX_PRECEDENTES = 4
TIPOS = ("tema", "sumula", "sumula_vinculante", "irdr", "iac")
_CAMPOS = ("tribunal", "tipo", "numero", "processo", "data_julgamento", "julgado", "tese")
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "precedentes": {
            "type": "array",
            "maxItems": MAX_PRECEDENTES,
            "items": {
                "type": "object",
                "properties": {
                    **{c: {"type": "string"} for c in _CAMPOS},
                    "tipo": {"type": "string", "enum": list(TIPOS)},
                    "julgado": {"type": "boolean"},
                },
                "required": list(_CAMPOS),
            },
        }
    },
    "required": ["precedentes"],
}
_NOMES = {
    "STF": r"\bstf\b|supremo",
    "STJ": r"\bstj\b|superior tribunal de justica",
    "TST": r"\btst\b|tribunal superior do trabalho",
    "TNU": r"\btnu\b|turma nacional de uniformizacao",
}
_ROTULOS = {
    "tema": r"\btemas?\b",
    "sumula": r"\bsumulas?\b",
    "sumula_vinculante": r"\bsumulas? vinculantes?\b",
    "irdr": r"\birdr\b|\btemas?\b|resolucao de demandas",
    "iac": r"\biac\b|\btemas?\b|assuncao de competencia",
}
_ANTES_DA_TESE = re.compile(
    r"(?i)([“\"‘']|(tese|enunciado|s[uú]mula|reda[çc][ãa]o)(?:[^.\n]|\.(?=\d)){0,120}:"
    r"|(?:^|\n)\s*teses?\s(fixad|firmad|aprovad|atualizad)as?\s*\n)[\s\d.)\-–—•]*$"
)
_PROPOSTA = re.compile(r"(?i)\b(prop[ôo]s|prop[õu]\w+|propost\w+|suger\w+)\b[^.\n]*$")
"""Na mesma frase, antes da citação: é a tese de um ministro, talvez vencida."""
_PUBLICADA_EM = re.compile(
    r"\d{1,2}[ºo]? de \w+ de \d{4}(?=, \d{1,2}h\d\d|\s+Atualizado)"
    r"|\b(?:DJ\w{0,3}|DEJT|[Pp]ublicad[oa] em)[^\d\n]{0,12}\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
    r"|Publicado \d{1,2}/\d{1,2}/\d{2,4}|(?m:^)\d{1,2}/\d{1,2}/\d{2,4}(?= [-–] )"
)
_SO_MAIORIA = re.compile(r"(?i)\b(forma|formou|tem|atinge) maioria\b")
_PENDENTE = re.compile(
    r"\b(inici(a|ou|ado)|comec(a|ou)|retom\w+|suspens[oa]|interromp\w+|vista|pendentes?|adia\w+"
    r"|pauta|afet\w+|ainda nao|(vai|ira|deve|pode) (julgar|decidir|definir)|ate o julgamento"
    r"|volta a|em julgamento|em discussao|votos?|suspensao dos processos|relevancia da questao)\b"
)
"""Sinal, perto do número, de que o julgamento não acabou."""
_DECISAO_COMUM = re.compile(
    r"\b(agrg|agint|aresp|hc|rhc|ms|rms|adis?|adins?|adc|adpf|rcl|aco|ar)\b|habeas|apelacao|reclamacao"
    r"|agravo (interno|regimental|em recurso especial)|acao direta|mandado de seguranca"
)
_ACAO_OU_LEI = (
    r"\b(?:adis?|adins?|adc|adpf|are|re|resps?|aresp|rcl|hc|rhc|ms|lei|art|arts|decreto|processo)\b"
)
_TIPO_NA_PAGINA = {
    "iac": r"\biac\b|assuncao de competencia",
    "irdr": r"\birdr\b|demandas? repetitiva",
}
_MARCADOR = re.compile(
    r"(?:^|(?<=[\s“\"(:;]))\(?(?:\d{1,2}|[ivxIVX]{1,4}|[a-h])\s?(?:[).]|[ºo°]?\s?[-–—])(?=\s|[A-ZÀ-Ü“\"])"
)
SINAL = "ƿ"
_SINAIS = str.maketrans(dict.fromkeys("ƟơƞƩƫİĨ", SINAL))
"""Sinais que alguns PDFs põem no lugar de duas ou três letras (``submeƟda``) → um só."""


class RespostaInvalida(ValueError):
    """A resposta do modelo não tem o formato pedido."""


@dataclass(frozen=True)
class Lido:
    """Um precedente lido numa página, só com o que está nela."""

    tribunal: str
    tipo: str
    numero: str
    processo: str = ""
    data_julgamento: str = ""
    julgado: bool | None = None
    tese: str = ""
    situacao: str = ""
    data_situacao: str = ""

    def campos(self) -> dict[str, Any]:
        """Campos para guardar no evento."""
        return asdict(self)


def palavras(texto: str) -> list[tuple[str, int, int]]:
    """Palavras e números com a posição no texto, sem a numeração dos itens."""
    sem_itens = _MARCADOR.sub(lambda m: " " * len(m[0]), texto).translate(_SINAIS)
    return [
        (unicodedata.normalize("NFKC", m[0]).casefold(), m.start(), m.end())
        for m in re.finditer(r"[^\W_]+", sem_itens)
    ]


def achar(trecho: str, texto: str) -> tuple[int, int] | None:
    """Onde o trecho está no texto, palavra por palavra; ``None`` se não está."""
    procurado = [p for p, _, _ in palavras(trecho)]
    todas = palavras(texto)
    lista = [p for p, _, _ in todas]
    if not procurado:
        return None
    for i in range(len(lista) - len(procurado) + 1):
        if lista[i] == procurado[0] and lista[i : i + len(procurado)] == procurado:
            return todas[i][1], todas[i + len(procurado) - 1][2]
    return None


def copiar(trecho: str, texto: str) -> tuple[str, int] | None:
    """O trecho como está no texto, com o número do primeiro item e o ponto final, e o começo."""
    onde = achar(trecho, texto)
    if onde is None:
        return None
    item = re.search(r"(?:^|(?<=[\s“\"(]))(?:\d{1,2}|[IVX]{1,4})\s?[.)–-]\s*$", texto[: onde[0]])
    inicio = item.start() if item else onde[0]
    fim = re.match(r"[)\]%.]*", texto[onde[1] :])
    return texto[inicio : onde[1] + (fim.end() if fim else 0)], inicio


def processos(texto: str) -> set[str]:
    """Números de processo do texto, só com os algarismos e sem zeros à esquerda."""
    achados = re.findall(r"\d[\d.]*(?:-\s?\d{2}[\d.]*)?\d", texto)
    numeros = {re.sub(r"\D", "", a).lstrip("0") for a in achados}
    return {n for n in numeros if len(n) >= 5}


def montar_prompt(pagina: Pagina) -> str:
    """Prompt ``ver_v1``: campos fechados e o texto inteiro da página."""
    return (
        "Você lê uma página sobre precedentes da Justiça brasileira e copia dados dela.\n"
        "Responda só com JSON. Em precedentes, liste os temas, súmulas ou incidentes que são o"
        f" assunto principal da página, no máximo {MAX_PRECEDENTES}. Não liste os que ela só cita"
        " de passagem. Se não houver nenhum, devolva a lista vazia.\n"
        "Copie da página, sem deduzir. O que ela não diz fica com texto vazio.\n"
        "- tribunal: sigla do tribunal que julga o precedente (STF, STJ, TST, TNU, TJSP...).\n"
        f"- tipo: {', '.join(TIPOS)}. Tema de repercussão geral e tema repetitivo são tema.\n"
        "- numero: número do tema, da súmula ou do incidente. Não é o número do processo.\n"
        "- processo: classe e número do processo do precedente, como na página.\n"
        "- data_julgamento: dia em que o tribunal terminou o julgamento, como na página.\n"
        "- julgado: true só se a página diz que o tribunal terminou o julgamento desse"
        " precedente; false se ele está pendente, suspenso ou só com votos de ministros.\n"
        "- tese: a tese ou o enunciado aprovado, inteiro, letra por letra, só quando a página o"
        " transcreve entre aspas ou depois de expressão como 'tese fixada' ou 'seguinte tese'."
        " Tese proposta, trecho de voto e resumo do jornalista não são tese: deixe vazio.\n"
        f"Título: {pagina.titulo}\n"
        f"Página:\n{pagina.texto}\n"
    )


def _tribunal(valor: str, texto: str) -> str:
    sigla = re.sub(r"[^A-Z0-9]", "", valor.upper())
    if not sigla:
        return ""
    padrao = _NOMES.get(sigla)
    if padrao is None:
        partes = re.fullmatch(r"(TJDFT|TJM|TJ|TRF|TRT|TRE)([A-Z0-9]*)", sigla)
        if partes is None:
            return ""
        padrao = rf"\b{partes[1].lower()}[- ]?{partes[2].lower()}\b"
    return sigla if re.search(padrao, sem_acento(texto)) else ""


def _numero(valor: str, tipo: str, texto: str) -> str:
    """O número, se ele aparece perto da palavra tema, súmula, IRDR ou IAC."""
    digitos = re.sub(r"\D", "", valor).lstrip("0")
    if not 1 <= len(digitos) <= 5:
        return ""
    return digitos if _onde_esta(digitos, tipo, sem_acento(texto)) else ""


def _onde_esta(digitos: str, tipo: str, limpo: str) -> list[int]:
    """Onde o número aparece depois de tema, súmula, IRDR ou IAC, sem uma ação ou lei no meio."""
    com_ponto = f"{int(digitos):,}".replace(",", r"\.?")
    meio = rf"(?:(?!{_ACAO_OU_LEI})[^\n]){{0,60}}?"
    padrao = rf"(?:{_ROTULOS[tipo]}){meio}(?<![\d.])0*{com_ponto}(?![\d]|\.\d)"
    return [m.end() for m in re.finditer(padrao, limpo)]


def _de_outro_tribunal(tribunal: str, digitos: str, tipo: str, limpo: str) -> bool:
    """Se as frases que trazem o número só falam de outro tribunal superior."""
    frases = re.split(r"(?<=[^\W\d])[.;]\s|\n", limpo)
    perto = " ".join(frase for frase in frases if _onde_esta(digitos, tipo, frase))
    citados = {sigla for sigla, padrao in _NOMES.items() if re.search(padrao, perto)}
    return bool(citados) and tribunal in _NOMES and tribunal not in citados


def _citada(tese: str, pagina: Pagina) -> str:
    """A tese como está na página, se ela a transcreve; vazio para resumo do jornalista."""
    copia = copiar(tese, pagina.texto)
    if copia is None:
        return ""
    trecho, inicio = copia
    em_destaque = any(achar(trecho, c) is not None for c in pagina.citacoes)
    antes = pagina.texto[:inicio][-160:]
    if _PROPOSTA.search(antes) or (not em_destaque and not _ANTES_DA_TESE.search(antes)):
        return ""
    if trecho[0].islower() and not re.search(r"(?i)\b(tese|enunciado|s[uú]mula)\b[^.\n]*$", antes):
        return ""  # pedaço de frase citado no meio de outra, e não a tese
    return trecho


def _data(valor: str, texto: str) -> str:
    """A data, com dia e mês, se está na página e não é só a data da publicação."""
    com_mes = re.search(r"(?i)\d[ºo]?(/\d|\s+de\s+[a-zç]{3})", valor)
    return valor if com_mes and achar(valor, _PUBLICADA_EM.sub(" ", texto)) else ""


def _pendente(numero: str, processo: str, texto: str) -> bool:
    """Se a página diz, perto do número do tema ou do processo, que o julgamento não acabou."""
    limpo = sem_acento(texto)
    procurados = [f"{int(numero):,}".replace(",", r"\.?")] if numero else []
    procurados += [re.escape(p) for p in re.findall(r"\d[\d.]{4,}", processo)]
    return any(
        _PENDENTE.search(limpo[max(0, m.start() - 300) : m.end() + 300])
        for p in procurados
        for m in re.finditer(rf"(?<![\d.]){p}(?!\d|\.\d)", limpo)
    )


def validar(resposta: str, pagina: Pagina) -> list[Lido]:
    """Precedentes da resposta, cada campo só se estiver na página."""
    dados = json_reparo.carregar(resposta)
    lista = dados.get("precedentes") if isinstance(dados, dict) else None
    if not isinstance(lista, list):
        raise RespostaInvalida("resposta sem a lista de precedentes")
    texto = f"{pagina.titulo}\n{pagina.texto}"
    lidos: dict[tuple[str, str, str], Lido] = {}
    for item in lista[:MAX_PRECEDENTES]:
        if not isinstance(item, dict) or item.get("tipo") not in TIPOS:
            continue
        tipo = str(item["tipo"])
        if not re.search(_TIPO_NA_PAGINA.get(tipo, ""), sem_acento(texto)):
            tipo = "tema"  # incidente de recurso repetitivo, que a IA chama às vezes de IAC
        processo = str(item.get("processo") or "")
        julgado = item["julgado"] if isinstance(item.get("julgado"), bool) else None
        numero = _numero(str(item.get("numero") or ""), tipo, texto)
        if not numero and _DECISAO_COMUM.search(sem_acento(processo)):
            continue  # decisão de um caso, que a página não chama de tema
        no_titulo = _PENDENTE.search(sem_acento(pagina.titulo))
        if julgado is False and not no_titulo and not _pendente(numero, processo, texto):
            julgado = None  # a página cita o tema e não diz em que pé está
        if julgado and _SO_MAIORIA.search(pagina.titulo):
            julgado = False
        tribunal = _tribunal(str(item.get("tribunal") or ""), texto)
        if numero and _de_outro_tribunal(tribunal, numero, tipo, sem_acento(texto)):
            tribunal = ""
        lido = Lido(
            tribunal,
            tipo,
            numero,
            processo if processos(processo) and processos(processo) <= processos(texto) else "",
            _data(str(item.get("data_julgamento") or ""), texto) if julgado else "",
            julgado,
            _citada(str(item.get("tese") or ""), pagina) if julgado else "",
        )
        if not (lido.numero or lido.processo or lido.tese):
            continue
        lidos.setdefault((lido.tribunal, lido.tipo, lido.numero), lido)
    return list(lidos.values())


def extrair(provedor: ProvedorLLM, pagina: Pagina) -> list[Lido]:
    """Lê a página inteira com a IA e devolve só o que o código confirmou nela."""
    return validar(provedor.gerar(montar_prompt(pagina), SCHEMA), pagina)


def julgado_em(lido: Lido) -> str | None:
    """Data do julgamento em ISO, quando a página a traz completa."""
    return data_iso(lido.data_julgamento)
