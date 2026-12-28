"""Leitor do Boletim de Precedentes do TRT3: temas do STF, do STJ, do TST e do próprio TRT3.

Cada tema tem um título (``Tema 316 IRR/TST: …``) e, na linha de baixo, o bloco com o processo e
os campos (``Tema 316 (RR - …)``, ``Andamento:``, ``Tese firmada:``). O arranjo muda de um mês para
outro: o tema sem processo ou sem andamento reconhecido fica de fora, e não com campo adivinhado.
As ações de controle concentrado e as notícias do boletim também ficam de fora.
"""

from __future__ import annotations

import io
import re

import pypdf

from claw_precedentes.verificacao.paginas import NoBoletim, espacos

_SECAO = re.compile(
    r"(?m)^[ \t]*(?:(?P<stf>Repercuss.o Geral(?:\s*[-–|/]\s*STF)?)"
    r"|(?P<stj>Recursos? Repetitivos?\s*[-–|/]\s*STJ|STJ\s*[-–|/]\s*Casos Repetitivos)"
    r"|(?P<irr>IRR\s*[-–|/]\s*TST)|(?P<iac_tst>IAC\s*[-–|/]\s*TST)"
    r"|(?P<iac_stj>IAC\s*[-–|/]\s*STJ)|(?P<irdr_tst>IRDR\s*[-–|/]\s*TST)"
    r"|(?P<irdr>IRDR\s*[-–|/]?\s*TRT\s*-?\s*(?:3|MG))|(?P<iac>IAC\s*[-–|/]?\s*TRT\s*-?\s*(?:3|MG))"
    r"|(?P<fora>ADI, ADC[^\n]*|Arg[Ii]nc[^\n]*|Incidentes? de Argui[^\n]*|IAC\s*[-–|/]\s*STF"
    r"|Not.cias\s*[-–|/][^\n]*))"
    r"[ \t]*\*?[ \t]*$"
)
_DONOS = {
    "stf": ("STF", "tema"),
    "stj": ("STJ", "tema"),
    "iac_stj": ("STJ", "iac"),
    "irr": ("TST", "tema"),
    "iac_tst": ("TST", "iac"),
    "irdr_tst": ("TST", "irdr"),
    "irdr": ("TRT03", "irdr"),
    "iac": ("TRT03", "iac"),
}
_TEMA = re.compile(
    r"(?m)^[ \t]*(?:Tema|TEMA) (?:de Relev.ncia )?(?:n\. ?)?(\d[\d.]*)(?=[\s:(|]).*$"
)
_CNJ = r"\d{3,7}-\d\d\.\d{4}\.\d\.\d\d\.\d{4}"
_PROCESSO = {
    "STF": re.compile(r"\b(A?RE)\)?\s*(?:n\.\s*)?(\d[\d.]{4,})"),
    "STJ": re.compile(r"\b((?:E?A?REsp|RMS|CC|HC|PUIL|Pet))s?\s+(\d[\d.]*(?:/[A-Z]{2})?)"),
    "TST": re.compile(rf"\b([A-Za-z][A-Za-z-]*)\s*[-–]?\s*({_CNJ})"),
    "TRT03": re.compile(rf"\b(IRDR|IAC)\s*[-–]?\s*({_CNJ})"),
}
_ROTULO = (
    r"Andamentos?|Suspens\S+|Quest\S+|Relatora?|Processos? de origem|Decis\S+|T.tulo|Temas?|Obs\S*"
    r"|Of\S*cio|Modula\S+|Vide|Leia|ADI|ADC|ADPF|CANCELADO"
)
_TESE = re.compile(
    r"(?s)[Tt]eses?\s+(?:jur.dicas?(?:\s+(?:[Ff]irmada|[Ff]ixada)s?)?|(?:[Ff]irmada|[Ff]ixada)s?)"
    r"(?:\s*\([^)]{1,80}\))?[^:\n(]{0,40}:\s*(.+?)"
    rf"(?=\n[ \t]*(?:{_ROTULO})\b|\Z)"
)
_ANDAMENTO = re.compile(
    rf"(?s)\n[ \t]*Andamentos?:\s*(.+?)(?=\n[ \t]*(?:{_ROTULO}|Relembre|Teses?)\b|\Z)"
)
_PASSO = re.compile(r"((?:[^.;]|\.(?=\S)){0,300}?)\s*(?<!\d)(\d{1,2})º?/(\d{1,2})/(\d{4})(?!\d)")
_SESSAO = re.compile(r"\(?Sess.o Virtual de [\d./]+ a ([\d./]+)\)?")
"""Julgamento em sessão virtual: vale o último dia."""
_ESTAGIOS = (
    (4, re.compile(r"(?i)tr.nsito em julgado|transitado em julgado")),
    (3, re.compile(r"(?i)ac.rd.o(?: de m.rito)?(?: \(?EDs?\S*| de EDs?)? publicado")),
    (2, re.compile(r"(?i)m.rito julgado|^julgado|julgamento do m.rito|procedente")),
    (
        1,
        re.compile(
            r"(?i)^afeta|^admiti|repercuss.o geral reconhecida|ac.rd.o de repercuss.o geral"
        ),
    ),
)
_MANDA_O_TITULO = re.compile(r"(?i)afeta..o|admissib|extint|cancel")
"""O campo diz só ``Acórdão publicado``; é o título que diz de que acórdão se trata."""
ASPAS = ('"', "“", "”")
_EMBARGOS = re.compile(r"\bEDs?\b|(?i:embargos)")


def _pagina_sem_numero(texto: str) -> str:
    texto = re.sub(r"(?m)^[ \t]*Retornar ao sum.rio[ \t]*$\n?", "", texto)
    return re.sub(r"\A\s*\d{1,3}[ \t]*\n(?:[ \t]*\n)*", "", texto).rstrip()


def _passos(andamento: str) -> list[tuple[int, str, str]]:
    """(estágio, texto, data) de cada andamento datado."""
    passos = []
    for m in _PASSO.finditer(_SESSAO.sub(r"\1", espacos(andamento))):
        texto = m[1].strip(" .;")
        ponto = next((n for n, padrao in _ESTAGIOS if padrao.search(texto)), 0)
        data = "" if _EMBARGOS.search(texto) else f"{int(m[2]):02d}/{int(m[3]):02d}/{m[4]}"
        passos.append((ponto, texto.removesuffix(" em"), data))
    return passos


def _situacao(titulo: str, bloco: str) -> tuple[str, str] | None:
    """Andamento mais adiantado e a data dele; ``None`` se nenhum é reconhecido."""
    andamento = _ANDAMENTO.search(bloco)
    passos = _passos(andamento[1]) if andamento else []
    do_titulo = espacos(titulo.split(":", 1)[1]).strip(" .") if ":" in titulo else ""
    if _MANDA_O_TITULO.search(do_titulo):
        return do_titulo, passos[-1][2] if passos else ""
    if any(p[0] for p in passos):
        _, texto, data = max(passos, key=lambda p: p[0])
        return texto, data
    return None


def _so_a_tese(trecho: str) -> str:
    """A tese, sem as aspas do boletim; vazia quando não dá para saber onde ela acaba.

    Entre aspas, vai até a que fecha no fim de uma linha: o que vem depois já é o título seguinte.
    """
    trecho = trecho.strip()
    if trecho[:1] in ASPAS:
        for fim in re.finditer(r"[\"”“][ \t]*[.;]?[ \t]*(?=\n|\Z)", trecho[1:]):
            dentro = trecho[1 : fim.start() + 1]
            if dentro.count("“") <= dentro.count("”") and dentro.count('"') % 2 == 0:
                return espacos(dentro)
        return ""
    texto = espacos(trecho)
    return texto if texto.endswith(".") and not texto.startswith("acesse ") else ""


def ler(conteudo: bytes) -> list[NoBoletim]:
    """Temas do boletim; o que não tem processo reconhecido fica de fora."""
    paginas = [p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(conteudo)).pages]
    inteiro = "\n".join(_pagina_sem_numero(p) for p in paginas)
    secoes = list(_SECAO.finditer(inteiro))
    temas = []
    for i, secao in enumerate(secoes):
        dono = _DONOS.get(secao.lastgroup or "")
        if dono is None:
            continue
        fim = secoes[i + 1].start() if i + 1 < len(secoes) else len(inteiro)
        corpo = inteiro[secao.end() : fim]
        blocos: list[tuple[str, int, int]] = []
        for marca in _TEMA.finditer(corpo):
            numero = marca[1].replace(".", "")
            if not blocos or blocos[-1][0] != numero:
                blocos.append((numero, marca.start(), marca.end()))
        for j, (numero, inicio, fim_do_titulo) in enumerate(blocos):
            bloco = corpo[inicio : blocos[j + 1][1] if j + 1 < len(blocos) else len(corpo)]
            processos = [f"{m[1]} {m[2]}" for m in _PROCESSO[dono[0]].finditer(bloco)]
            andamento = _situacao(corpo[inicio:fim_do_titulo], bloco)
            if not processos or andamento is None:
                continue
            tese = _TESE.search(bloco)
            todos = processos if dono[0] == "STJ" else processos[:1]
            temas.append(
                NoBoletim(
                    *dono,
                    numero,
                    *andamento,
                    ", ".join(dict.fromkeys(todos)),
                    _so_a_tese(tese[1]) if tese else "",
                    bloco,
                )
            )
    return temas
