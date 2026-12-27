"""Verificação do acervo por notícias e boletins, com a IA local (brief 046).

A notícia só serve para conferir. A página não é guardada, não vira texto de enunciado e não
entra em treinamento. A IA extrai campos; o código só aceita o que está na página e é ele quem
compara com o banco.
"""

MODULO = "verificacao"
LIGADA = False
"""Fora da rodada: a leitura das notícias acertou 93,8% dos campos, e o mínimo é 95% (brief 046)."""
