"""Página de andamento de um tema de repercussão geral do STF (brief 045).

``/jurisprudenciaRepercussao/verAndamentoProcesso.asp``: o link está na página do próprio tema
(``tema.asp``), que só traz a questão. É a página de andamento que mostra a "Tese:".

Escrito sem a página real, porque o site respondia 403: o leitor não depende de classes nem de
etiquetas. Acha o rótulo "Tese:" e fica com o que vem depois dele, no mesmo bloco, até o próximo
rótulo. Sem o rótulo, não há tese. Rótulo repetido com textos diferentes, mais de um bloco depois
do rótulo (não dá para saber onde a tese acaba), tese longa demais ou página de outro tema:
``FonteInvalida``, e nada é gravado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin

from claw_precedentes.extracao_html import aparar_pontas, texto_html_v1

ROTULO_TESE = "Tese:"
ROTULO_DESCRICAO = "Descrição:"
LIMITE_DA_TESE = 20_000
_SEM_FIM = frozenset(
    {"area", "base", "br", "col", "hr", "img", "input", "link", "meta", "source", "wbr"}
)
_NA_LINHA = frozenset(
    {"a", "b", "br", "em", "font", "i", "small", "span", "strong", "sub", "sup", "u"}
)
_ROTULO = re.compile(r"[A-ZÀ-Ú][^:;.\n]{1,45}[:?]")
_ANDAMENTO = re.compile(r"(\d{2}/\d{2}/\d{4})\s*(.*)", re.S)
_LINK = re.compile(r'(?i)href="([^"]*verAndamentoProcesso\.asp\?[^"]*)"')


class FonteInvalida(RuntimeError):
    """A página de andamento não tem a estrutura esperada."""


@dataclass
class Andamento:
    """O que a página de andamento diz do tema."""

    tese: str | None
    descricao: str | None
    andamentos: list[dict[str, str]] = field(default_factory=list)


@dataclass
class _No:
    etiqueta: str
    inicio: int
    pai: _No | None
    fim: int = 0
    filhos: list[_No] = field(default_factory=list)


class _Arvore(HTMLParser):
    def __init__(self, fonte: str) -> None:
        super().__init__(convert_charrefs=False)
        self._linhas = [0] + [i + 1 for i, c in enumerate(fonte) if c == "\n"]
        self.raiz = _No("", 0, None, len(fonte))
        self._atual = self.raiz
        self.feed(fonte)
        self.close()
        while self._atual is not self.raiz:
            self._fechar(len(fonte))

    def _posicao(self) -> int:
        linha, coluna = self.getpos()
        return self._linhas[linha - 1] + coluna

    def _fechar(self, posicao: int) -> None:
        self._atual.fim = posicao
        assert self._atual.pai is not None
        self._atual = self._atual.pai

    def _abrir(self, etiqueta: str) -> _No:
        no = _No(etiqueta, self._posicao(), self._atual)
        self._atual.filhos.append(no)
        return no

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        no = self._abrir(tag)
        if tag in _SEM_FIM:
            no.fim = no.inicio + len(self.get_starttag_text() or "")
        else:
            self._atual = no

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        no = self._abrir(tag)
        no.fim = no.inicio + len(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        no: _No | None = self._atual
        while no is not None and no.etiqueta != tag:
            no = no.pai
        if no is None:
            return
        while self._atual is not no:
            self._fechar(self._posicao())
        self._fechar(self._posicao() + len(tag) + 3)


def endereco_do_andamento(pagina_do_tema: str, url_tema: str, numero: int) -> str | None:
    """Link para a página de andamento que está na página do tema, só se for do mesmo tema."""
    for achado in _LINK.finditer(pagina_do_tema):
        endereco = achado.group(1).replace("&amp;", "&")
        if re.search(rf"[?&]numeroTema={numero}(?!\d)", endereco):
            return str(urljoin(url_tema, endereco))
    return None


def _limpo(fragmento: str) -> str:
    return re.sub(r"\s+", " ", texto_html_v1(fragmento)).strip()


def _nos(no: _No) -> list[_No]:
    return [no] + [n for filho in no.filhos for n in _nos(filho)]


def _um_bloco_so(fonte: str, irmaos: list[_No], inicio: int, fim: int) -> bool:
    """O valor é um bloco só ou texto corrido, sem bloco nenhum."""
    cheios = [i for i in irmaos if _limpo(fonte[i.inicio : i.fim])]
    blocos = [i for i in cheios if i.etiqueta not in _NA_LINHA]
    if not blocos:
        return True
    bloco = blocos[0]
    return len(blocos) == 1 and not _limpo(fonte[inicio : bloco.inicio] + fonte[bloco.fim : fim])


def _depois_do_rotulo(fonte: str, no: _No, rotulo: str) -> str:
    """Texto do valor: o resto do bloco do rótulo ou o bloco seguinte, até outro rótulo."""
    while _limpo(fonte[no.inicio : no.fim]) == rotulo and no.pai is not None:
        pai = no.pai
        fim, irmaos = pai.fim, []
        for irmao in pai.filhos[pai.filhos.index(no) + 1 :]:
            if _ROTULO.match(_limpo(fonte[irmao.inicio : irmao.fim])):
                fim = irmao.inicio
                break
            irmaos.append(irmao)
        valor = fonte[no.fim : fim]
        if _limpo(valor) and not _um_bloco_so(fonte, irmaos, no.fim, fim):
            raise FonteInvalida(f"mais de um bloco depois de {rotulo!r}")
        if _limpo(valor) or fim != pai.fim:
            return texto_html_v1(valor)
        no = pai
    # rótulo e valor no mesmo elemento: "<p>Tese: ...</p>"
    return texto_html_v1(fonte[no.inicio : no.fim]).split(rotulo, 1)[1]


def _valor(fonte: str, nos: list[_No], rotulo: str) -> str | None:
    """Texto do rótulo (``html_v1`` + pontas); ``None`` se a página não tem o rótulo."""
    valores: set[str] = set()
    for no in nos:
        if not no.etiqueta or not _limpo(fonte[no.inicio : no.fim]).startswith(rotulo):
            continue
        if any(_limpo(fonte[f.inicio : f.fim]).startswith(rotulo) for f in no.filhos):
            continue  # o rótulo está mais para dentro
        valores.add(aparar_pontas(_depois_do_rotulo(fonte, no, rotulo)))
    if not valores:
        return None
    if len(valores) > 1:
        raise FonteInvalida(f"{rotulo!r} aparece com {len(valores)} textos diferentes")
    return valores.pop()


def ler_andamento(fonte: str, numero: int) -> Andamento:
    """Tese, descrição e andamentos com data; página de outro tema é recusada."""
    if re.search(rf"(?i)tema\s*(?:n[.º°o]*\s*)?:?\s*{numero}(?!\d)", _limpo(fonte)) is None:
        raise FonteInvalida(f"tema {numero}: a página de andamento não cita o tema")
    nos = _nos(_Arvore(fonte).raiz)
    tese = _valor(fonte, nos, ROTULO_TESE)
    if tese is None and re.search(r"(?i)\btese\s*:", _limpo(fonte)):
        raise FonteInvalida(f"tema {numero}: rótulo da tese em lugar desconhecido")
    if tese is not None and not any(c.isalpha() for c in tese):
        tese = None  # "Tese: -", ainda sem tese
    if tese is not None and (len(tese) > LIMITE_DA_TESE or _ROTULO.fullmatch(tese)):
        raise FonteInvalida(f"tema {numero}: a tese não tem a estrutura esperada")
    andamentos = []
    for no in nos:
        achado = _ANDAMENTO.fullmatch(_limpo(fonte[no.inicio : no.fim]))
        if no.etiqueta == "tr" and achado is not None:
            andamentos.append({"data": achado.group(1), "texto": achado.group(2)})
    return Andamento(tese, _valor(fonte, nos, ROTULO_DESCRICAO), andamentos)
