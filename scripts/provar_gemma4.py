"""Prova real de que o modelo local lê o texto inteiro (brief 038).

Uso: ``uv run python scripts/provar_gemma4.py``. Manda textos inventados de cerca de 1.500, 3.000
e 6.000 tokens, com um código no começo e outro no fim, e confere se os dois voltam. O maior
texto vai duas vezes, para mostrar que a contagem de tokens não muda quando o Ollama reaproveita
o texto anterior. Pede a vez na fila de memória uma vez, em volta de tudo.

Saída: 0 se todos os códigos voltaram; 1 se algum faltou; 2 se o modelo não serve; 3 sem a vez.
"""

from __future__ import annotations

import json
import sys
import time

import httpx

from claw_precedentes import ia
from claw_precedentes.ia.ollama import ModeloDiferente, ProvedorOllama
from claw_precedentes.ia.porteiro_cliente import SemVez, vez_do_modelo

TAMANHOS = (1500, 3000, 6000, 6000)
LIMITE_DE_CARACTERES_POR_LEITURA = 5
ESQUEMA = {
    "type": "object",
    "properties": {"primeiro": {"type": "string"}, "ultimo": {"type": "string"}},
    "required": ["primeiro", "ultimo"],
}
ASSUNTOS = ("adicional", "contribuição", "indenização", "competência", "prescrição", "licença")
SUJEITOS = ("servidor", "contribuinte", "empregado", "segurado", "consumidor", "município")


def texto_inventado(caracteres: int) -> str:
    """Frases inventadas e numeradas, até o tamanho pedido."""
    frases: list[str] = []
    total = 0
    while total < caracteres:
        n = len(frases) + 1
        frase = (
            f"{n}. A {ASSUNTOS[n % 6]} inventada do {SUJEITOS[n // 6 % 6]} número {n} depende de"
            " requerimento, segundo a regra fictícia deste texto de teste."
        )
        frases.append(frase)
        total += len(frase) + 1
    return "\n".join(frases)


def main() -> int:
    """Roda a prova e escreve uma linha por texto."""
    provedor = ProvedorOllama(ia.MODELO_IA, ia.DIGEST_IA, ia.PORTA_IA, ia.NUM_CTX_IA)
    faltou = False
    maior = 0.0
    por_leitura = 4.0
    try:
        provedor.conferir_modelo()
        with vez_do_modelo(ia.MODELO_IA, porta=ia.PORTA_IA, projeto=ia.PROJETO):
            prompts: dict[int, str] = {}
            for n, tamanho in enumerate(TAMANHOS):
                codigos = {"primeiro": f"INICIO-{tamanho}-QZ7", "ultimo": f"FIM-{tamanho}-XK4"}
                prompt = prompts.setdefault(
                    tamanho,
                    f"Primeiro código: {codigos['primeiro']}\n"
                    f"{texto_inventado(int(tamanho * por_leitura))}\n"
                    f"Último código: {codigos['ultimo']}\n"
                    "Copie em JSON o primeiro código (campo primeiro) e o último (campo ultimo).",
                )
                inicio = time.monotonic()
                resposta = json.loads(provedor.gerar(prompt, ESQUEMA))
                por_leitura = len(prompt) / provedor.tokens_lidos
                maior = max(maior, por_leitura)
                certo = resposta == codigos
                faltou = faltou or not certo
                print(
                    f"texto {n + 1}: {len(prompt)} caracteres, {provedor.tokens_lidos} tokens,"
                    f" {por_leitura:.2f} caracteres por token, {time.monotonic() - inicio:.1f} s,"
                    f" códigos {'certos' if certo else f'ERRADOS: {resposta}'}"
                )
    except SemVez as motivo:
        print(
            f"SEM A VEZ: {motivo}; para continuar: uv run python scripts/provar_gemma4.py",
            file=sys.stderr,
        )
        return ia.CODIGO_SEM_A_VEZ
    except (ModeloDiferente, httpx.HTTPError) as erro:
        print(f"prova não feita: {erro}", file=sys.stderr)
        return 2
    except (RuntimeError, ValueError) as erro:
        print(f"PROVA REPROVADA: {type(erro).__name__}: {erro}", file=sys.stderr)
        return 1
    finally:
        provedor.fechar()
    print(f"maior número de caracteres por token: {maior:.2f}")
    if maior > LIMITE_DE_CARACTERES_POR_LEITURA:
        print("passou de 5: subir DIVISOR_DE_LEITURA em ia/ollama.py")
    print("PROVA REPROVADA" if faltou else "PROVA APROVADA")
    return 1 if faltou else 0


if __name__ == "__main__":
    sys.exit(main())
