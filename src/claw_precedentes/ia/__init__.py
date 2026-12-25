"""IA local: modelo em uso, provedor do Ollama e cliente do porteiro (briefs 031 e 038).

``porteiro_cliente.py`` é cópia exata do arquivo do ``porteiro_local``: não se edita aqui.
"""

MODELO_IA = "gemma4:12b-mlx"
DIGEST_IA = "ded7a2735003"
PORTA_IA = 11434
NUM_CTX_IA = 8192
PROJETO = "claw_precedentes"
CODIGO_SEM_A_VEZ = 3
"""Código de saída do comando que parou por não ter a vez na fila de memória."""
