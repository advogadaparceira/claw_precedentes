"""Verificação do acervo por notícias e boletins, com a IA local (brief 046).

A notícia só serve para conferir. A página não é guardada, não vira texto de enunciado e não
entra em treinamento. A IA extrai campos; o código só aceita o que está na página e é ele quem
compara com o banco.
"""

MODULO = "verificacao"
BOLETINS_LIGADOS = True
"""Boletins de tribunais, lidos sem IA (brief 047)."""
NOTICIAS_LIGADAS = False
"""Notícias, com IA, só para tema já julgado e sem tese (brief 047)."""
