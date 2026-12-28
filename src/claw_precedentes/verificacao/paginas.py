"""Listas de notícias e texto das páginas, sem guardar a página."""

from __future__ import annotations

import hashlib
import html
import io
import logging
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from html.parser import HTMLParser
from typing import Any
from urllib.parse import unquote, urljoin

import pypdf

from claw_precedentes.coleta.http import ClienteHttp, FalhaDeAcesso
from claw_precedentes.vocabulario import ler_json

log = logging.getLogger(__name__)

_FORA = frozenset(
    {"script", "style", "nav", "header", "footer", "aside", "form", "button", "noscript", "svg"}
)
_BLOCOS = frozenset(
    {"p", "li", "h1", "h2", "h3", "h4", "h5", "blockquote", "div", "br", "td", "tr", "section"}
)
_MESES = {
    m: i + 1
    for i, m in enumerate(
        "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro"
        " dezembro".split()
    )
}


@dataclass(frozen=True)
class Item:
    """Linha de uma lista: o que se sabe da página sem abri-la."""

    fonte_id: str
    url: str
    titulo: str
    data: str | None = None

    @property
    def procura(self) -> str:
        """Título e endereço, sem acento, para o código escolher o que abrir."""
        return sem_acento(f"{self.titulo} {unquote(self.url)}")


@dataclass(frozen=True)
class Pagina:
    """Página lida: fica na memória só enquanto é conferida."""

    fonte_id: str
    veiculo: str
    url: str
    titulo: str
    data: str | None
    texto: str
    citacoes: tuple[str, ...] = ()
    links: tuple[tuple[str, str], ...] = field(default=(), repr=False)

    @property
    def sha256(self) -> str:
        """Impressão digital do texto lido."""
        return "sha256:" + hashlib.sha256(self.texto.encode("utf-8")).hexdigest()


@cache
def fontes() -> dict[str, dict[str, Any]]:
    """Fontes de verificação com acesso, por ``fonte_id``."""
    return {f["fonte_id"]: f for f in ler_json("fontes_de_verificacao")["fontes"]}


@cache
def _assunto() -> re.Pattern[str]:
    return re.compile(ler_json("fontes_de_verificacao")["assunto"], re.IGNORECASE)


def sem_acento(texto: str) -> str:
    """Minúsculas sem acento."""
    simples = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in simples if not unicodedata.combining(c)).casefold()


def fala_de_precedente(item: Item) -> bool:
    """O título ou o endereço traz tema, súmula, tese, repetitivo, IRDR ou IAC."""
    return _assunto().search(item.procura.replace("-", " ").replace("/", " ")) is not None


class _Leitor(HTMLParser):
    """Texto do ``<h1>`` em diante, com quebra entre blocos, citações e links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []
        self.citacoes: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.titulo = ""
        self._fora = 0
        self._citando: list[str] | None = None
        self._href: str | None = None
        self._ancora: list[str] = []
        self._no_h1 = self._comecou = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _FORA:
            self._fora += 1
        if tag == "h1" and not self._comecou:
            self._comecou = self._no_h1 = True
            self._fora = 0
        if tag in _BLOCOS:
            self.partes.append("\n")
        if tag == "blockquote":
            self._citando = []
        if tag == "a":
            self._href, self._ancora = dict(attrs).get("href"), []

    def handle_endtag(self, tag: str) -> None:
        if tag in _FORA and self._fora:
            self._fora -= 1
        if tag == "h1":
            self._no_h1 = False
        if tag in _BLOCOS:
            self.partes.append("\n")
        if tag == "blockquote" and self._citando is not None:
            self.citacoes.append(espacos("".join(self._citando)))
            self._citando = None
        if tag == "a" and self._href:
            if self._comecou:
                self.links.append((self._href, espacos("".join(self._ancora))))
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._no_h1:
            self.titulo += data
        if self._href:
            self._ancora.append(data)
        if self._fora or not self._comecou:
            return
        self.partes.append(data)
        if self._citando is not None:
            self._citando.append(data)


def espacos(texto: str) -> str:
    """Espaços e quebras seguidos viram um espaço."""
    return " ".join(texto.split())


def ler_noticia(conteudo: str, item: Item, url: str) -> Pagina:
    """Título, texto inteiro, citações e links de uma página de notícia."""
    fonte = fontes()[item.fonte_id]
    leitor = _Leitor()
    leitor.feed(conteudo)
    leitor.close()
    linhas = [espacos(linha) for linha in "".join(leitor.partes).split("\n")]
    texto = "\n".join(linha for linha in linhas if linha)
    if (inicio := fonte.get("inicio_do_texto")) and inicio in texto:
        texto = texto.split(inicio, 1)[1]
    for marca in fonte["fim_do_texto"]:
        texto = texto.split(marca, 1)[0]
    links = tuple((urljoin(url, destino), ancora) for destino, ancora in leitor.links)
    return Pagina(
        item.fonte_id,
        fonte["veiculo"],
        url,
        espacos(leitor.titulo) or item.titulo,
        item.data,
        texto.strip(),
        tuple(c for c in leitor.citacoes if c),
        links,
    )


def _do_sitemap(fonte_id: str, conteudo: str) -> list[Item]:
    itens = []
    for bloco in re.findall(r"(?s)<url>(.*?)</url>", conteudo):
        endereco = re.search(r"<loc>\s*([^<]+?)\s*</loc>", bloco)
        if endereco is None:
            continue
        titulo = re.search(r"(?s)<news:title>(.*?)</news:title>", bloco)
        palavras = re.search(r"(?s)<news:keywords>(.*?)</news:keywords>", bloco)
        data = re.search(r"<(?:news:publication_date|lastmod)>\s*(\d{4}-\d\d-\d\d)", bloco)
        rotulos = [html.unescape(a[1]) for a in (titulo, palavras) if a]
        itens.append(
            Item(fonte_id, html.unescape(endereco[1]), "; ".join(rotulos), data and data[1])
        )
    return itens


def _do_rss(fonte_id: str, conteudo: str) -> list[Item]:
    itens = []
    for bloco in re.findall(r"(?s)<item>(.*?)</item>", conteudo):
        campos = {
            c: html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", v)).strip()
            for c, v in re.findall(r"(?s)<(title|link|dc:date)[^>]*>(.*?)</\1>", bloco)
        }
        if campos.get("link"):
            data = campos.get("dc:date", "")[:10] or None
            itens.append(Item(fonte_id, campos["link"], campos.get("title", ""), data))
    return itens


def _texto_de(cliente: ClienteHttp, url: str) -> str:
    resposta = cliente.obter(url)
    if resposta.status_code >= 400:
        raise FalhaDeAcesso(f"{url} (HTTP {resposta.status_code})")
    return resposta.text


def ler_lista(cliente: ClienteHttp, fonte_id: str, listas: int = 1) -> list[Item]:
    """Páginas anunciadas pela fonte, da mais nova para a mais antiga.

    ``listas`` vale para o Conjur, que divide o mapa em arquivos de cerca de mil notícias.
    """
    fonte = fontes()[fonte_id]
    conteudo = _texto_de(cliente, fonte["endereco"])
    if fonte["lista"] == "sitemap_numerado":
        numeros = sorted({int(n) for n in re.findall(fonte["padrao"], conteudo)}, reverse=True)
        itens = []
        for numero in numeros[:listas]:
            url = fonte["padrao"].replace("(\\d+)", str(numero)).replace("\\", "")
            itens += _do_sitemap(fonte_id, _texto_de(cliente, url))
    elif fonte["lista"] == "rss":
        itens = _do_rss(fonte_id, conteudo)
    elif fonte["lista"] == "boletins":
        return _boletins(fonte, conteudo)
    else:
        itens = _do_sitemap(fonte_id, conteudo)
    if not itens:
        raise FalhaDeAcesso(f"{fonte['endereco']}: lista vazia ou em formato desconhecido")
    return sorted({i.url: i for i in itens}.values(), key=lambda i: i.data or "", reverse=True)


def _boletins(fonte: dict[str, Any], conteudo: str) -> list[Item]:
    achados = {}
    for url, rotulo in re.findall(r'(?s)href="([^"]+\.pdf)"[^>]*>(.*?)</a>', conteudo):
        no_rotulo = fonte.get("numero_no") == "rotulo"
        marca = re.search(
            fonte["padrao"], espacos(re.sub(r"<[^>]+>", " ", rotulo)) if no_rotulo else url
        )
        if marca and fonte["dominio"] in url:
            numero, ano = int(marca[1]), int(marca[2]) if marca.re.groups > 1 else 0
            nome = f"{fonte['veiculo']} n. {numero}" + (f"/{ano}" if ano else "")
            achados[(ano, numero)] = Item(fonte["fonte_id"], url, nome)
    if not achados:
        raise FalhaDeAcesso(f"{fonte['endereco']}: nenhum boletim na lista")
    return [achados[ordem] for ordem in sorted(achados, reverse=True)]


_SUMARIO = re.compile(
    r"(?i)(?P<stf>Supremo Tribunal Federal\s*[–-])"
    r"|(?P<stj>Superior Tribunal de Justi\S+\s*[–-]\s*(?P<stj_iac>Incidente de Assun)?)"
    r"|Tribunal de Justi\S+ do Estado da Bahia\s*[–-]\s*(?P<tjba>IRDR|IAC)"
    r"|Tema\s+(?P<numero>[\d.]+)\s*[–-]\s*(?P<situacao>[^(]+?)\s*\((?P<processo>[^)]*)\)\s*\.{3}"
)
_DE_2026 = re.compile(
    r"(?m)^\s*Tema:\s*(?P<numero>[\d.]+)\s*\n\s*(?P<situacao>[^|\n]+?)\s*\|\s*"
    r"(?P<data>\d\d\.\d\d\.\d{4})"
)
_DE_2025 = re.compile(
    r"(?m)^[ \t]*(?P<secao>Repercussão Geral|Recursos? Repe\S+vos?|Incidente de \S+ de [^\n\[]+?)"
    r"[ \t]*(?:\[[^\]\n]*\])?[ \t]*\n(?P<situacao>(?:(?![ \t]*Tema:)[^\n]*\n){1,6}?)"
    r"[ \t]*Tema:\s*(?P<numero>[\d.]+)"
)
"""A situação pode ter mais de uma linha; a última diz o andamento."""
_PROCESSO_DE_2025 = re.compile(
    r"\n[ \t]*((?:RE|ARE|REsp|AREsp|EREsp|EAREsp|RMS|CC|HC|Pet|PUIL|IRDR|IAC)s? \d[^\n]*"
    r"(?:\n[ \t]*(?!Data)[^\n]*\d/[A-Z]{2}[^\n]*)*)\n"
)
_TITULO_DE_PARTE = re.compile(
    r"(?i)SUPREMO TRIBUNAL FEDERAL\s*[–-]|SUPERIOR TRIBUNAL DE JUSTI\S+\s*[–-]"
    r"|\n(?=(?-i:DIREITO|TRIBUNAL|INCIDENTE)(?-i:[^a-z\n]*)\n)"
)
_TITULO_NO_PE = re.compile(
    r"(?:\n[ \t]*(?:SUPREMO TRIBUNAL FEDERAL|(?:SUPERIOR )?TRIBUNAL DE JUSTI)[^\n]*)+\s*\Z"
)
"""Título de seção que o PDF entrega no fim da página, no meio da frase que continua na outra."""
_TESE = re.compile(
    r"(?s)Tese\s+\S*rmada[^:\n]*:\s*(.+?)"
    r"(?=(?<![,;:\s])\s*\n\s*\n(?!\s*\(?(?:\d{1,2}|[ivxIVX]{1,4}|[b-h])\s?[.)–-]\s)"
    r"|\n\s*Anota\S+ |\n\s*(?:Modula|Tema:)|\Z)"
)
"""Linha em branco encerra a tese, salvo antes do item seguinte dela (``II -``, ``2.``, ``b)``)."""
_ANDAMENTO = re.compile(r"(?:O|A)\s[^,.;]{3,50},\s+por\s+(?:unanimidade|maioria)\b")
"""``O Tribunal, por unanimidade, reconheceu…``: andamento que o boletim põe no lugar da tese."""
_AVISO = re.compile(
    r"(?i)tema ainda n.o julgado|julgado o m.rito do tema, mas sem|considerando a extens.o da tese"
)
"""Aviso do núcleo no lugar da tese."""
_SINAL_NO_LUGAR_DE_LETRA = re.compile(r"[ƟơƞƩƫİĨﬀ-ﬆ\ufffd]")


@dataclass(frozen=True)
class NoBoletim:
    """Um tema do boletim, com o processo que o próprio boletim informa."""

    tribunal: str
    tipo: str
    numero: str
    situacao: str
    data: str
    processo: str
    tese: str
    texto: str

    @property
    def legivel(self) -> bool:
        """Falso quando o PDF troca letras por sinais (``submeƟda``): não serve para copiar."""
        return _SINAL_NO_LUGAR_DE_LETRA.search(self.tese) is None


def _do_sumario(inteiro: str) -> dict[str, list[tuple[str, str, str]]]:
    """Número → (tribunal e tipo, situação, processo) de cada linha do sumário."""
    linhas: dict[str, list[tuple[str, str, str]]] = {}
    tribunal, tipo = "", "tema"
    for marca in _SUMARIO.finditer(inteiro):
        if marca["stf"] or marca["stj"] or marca["tjba"]:
            tribunal = "STF" if marca["stf"] else "STJ" if marca["stj"] else "TJBA"
            tipo = "iac" if marca["stj_iac"] else (marca["tjba"] or "tema").lower()
        elif tribunal:
            dados = (f"{tribunal}:{tipo}", _chave(marca["situacao"]), espacos(marca["processo"]))
            linhas.setdefault(marca["numero"].replace(".", ""), []).append(dados)
    return linhas


def _dono(linhas: list[tuple[str, str, str]], situacao: str) -> tuple[str, str] | None:
    """Tribunal e processo do tema; ``None`` se o número é do STF e do STJ sem como separar."""
    if len({linha[0] for linha in linhas}) > 1:
        linhas = [linha for linha in linhas if linha[1] == _chave(situacao)]
    if len({linha[0] for linha in linhas}) != 1:
        return None
    return linhas[0][0], linhas[0][2]


def _data_em_2025(situacao: str, corpo: str) -> str:
    """Primeira data do tema; a de trânsito só com o rótulo de trânsito."""
    for rotulo, dia in re.findall(r"\n\s*Data([^:\n]*):\s*(\d\d/\d\d/\d{4})", corpo):
        if "nsito" not in situacao or "nsito" in rotulo:
            return str(dia)
    return ""


def _dono_em_2025(secao: str, processo: str) -> tuple[str, str]:
    """Tribunal e tipo pelo título da seção; IRDR e IAC, pela classe do processo."""
    if secao.startswith("Reper"):
        return "STF:tema", processo
    if secao.startswith("Recurso"):
        return "STJ:tema", processo
    tipo = "iac" if "Assun" in secao else "irdr"
    return (
        "STJ" if re.match(r"\w*(?:REsp|RMS|CC|Pet)", processo) else "TJBA"
    ) + f":{tipo}", processo


def _emendar(paginas: list[str]) -> str:
    """Páginas em um texto só, sem o número no alto, para a tese não parar na quebra de página."""
    inteiro = paginas[0] if paginas else ""
    for pagina in paginas[1:]:
        inteiro = _TITULO_NO_PE.sub("", inteiro)
        corpo = re.sub(r"\A\s*\d{1,3}\s*\n\s*", "", pagina)
        frase_acabou = re.search(r"(?<!\bart)(?<!\barts)(?<!\bn)(?<!\binc)[.!?”\"]\s*\Z", inteiro)
        segue_a_lista = re.match(r"(\d{1,2}|[IVX]{1,4})\s?[.)–-]", corpo)
        separador = "\n\n" if frase_acabou and not segue_a_lista else "\n"
        inteiro = inteiro.rstrip() + separador + corpo
    return inteiro


def ler_boletim(conteudo: bytes) -> list[NoBoletim]:
    """Temas de um boletim em PDF, pelos dois formatos do Informativo NUGEPNAC do TJBA.

    No de 2026, o tribunal e o processo saem do sumário: na página do tema, o título da seção
    pode vir antes ou depois. Tema que o sumário não deixa atribuir fica de fora.
    """
    paginas = [p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(conteudo)).pages]
    inteiro = _emendar(paginas)
    sumario = _do_sumario(inteiro)
    padrao = _DE_2026 if _DE_2026.search(inteiro) else _DE_2025
    marcas = list(padrao.finditer(inteiro))
    temas = []
    for i, marca in enumerate(marcas):
        fim = marcas[i + 1].start() if i + 1 < len(marcas) else len(inteiro)
        numero, situacao = marca["numero"].replace(".", ""), espacos(marca["situacao"])
        corpo = inteiro[marca.start() : fim]
        if padrao is _DE_2026:
            corpo, dia = _TITULO_DE_PARTE.split(corpo)[0], marca["data"].replace(".", "/")
            dono = _dono(sumario.get(numero, []), situacao)
        else:
            corpo = corpo[corpo.index("Tema:") :]
            linhas = [espacos(linha) for linha in marca["situacao"].split("\n") if linha.strip()]
            situacao = linhas[-1] if linhas else ""
            processo = _PROCESSO_DE_2025.search(corpo + "\n")
            dia = _data_em_2025(situacao, corpo)
            dono = _dono_em_2025(marca["secao"], espacos(processo[1])) if processo else None
        if dono is None:
            continue
        tese = _TESE.search(corpo)
        texto_da_tese = espacos(tese[1]).removeprefix(": ") if tese else ""
        if _ANDAMENTO.match(texto_da_tese) or _AVISO.match(texto_da_tese):
            texto_da_tese = ""
        tribunal, tipo = dono[0].split(":")
        temas.append(
            NoBoletim(tribunal, tipo, numero, situacao, dia, dono[1], texto_da_tese, corpo)
        )
    return temas


def leitor_de(fonte: dict[str, Any]) -> Callable[[bytes], list[NoBoletim]]:
    """Leitor do formato da fonte de boletim."""
    if fonte.get("formato") == "trt3":
        from claw_precedentes.verificacao import boletim_trt3

        return boletim_trt3.ler
    return ler_boletim


def _chave(situacao: str) -> str:
    return re.sub(r"[^a-z]", "", sem_acento(situacao))


def data_iso(texto: str) -> str | None:
    """``19 de outubro de 2026``, ``19/10/2026`` ou ``19.10.2026`` em ``2026-10-19``."""
    curta = re.search(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", texto)
    longa = re.search(r"\b(\d{1,2})º? de (\w+) de (\d{4})\b", texto)
    if curta:
        dia, mes, ano = int(curta[1]), int(curta[2]), int(curta[3])
    elif longa and longa[2].casefold() in _MESES:
        dia, mes, ano = int(longa[1]), _MESES[longa[2].casefold()], int(longa[3])
    else:
        return None
    return f"{ano:04d}-{mes:02d}-{dia:02d}" if 1 <= mes <= 12 and 1 <= dia <= 31 else None
