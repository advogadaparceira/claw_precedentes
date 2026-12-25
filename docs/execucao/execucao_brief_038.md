# Execução do brief 038 — Troca do modelo local para o gemma4

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7).

**Resultado:** **parado na fase 2.** O brief pede algo que o `AGENTS` proíbe. Nenhum código foi alterado, e nenhum modelo foi chamado.

## O conflito

| O que diz | Onde |
|---|---|
| Copiar `porteiro_cliente.py` **sem editar** para `src/claw_precedentes/ia/` | brief 038, especificação 4 |
| Nenhum caminho absoluto de máquina no repositório; um teste garante isso | `AGENTS`, seção 5, e `tests/test_guarda.py` |

- A linha 38 do arquivo do porteiro (versão 0.4.0) traz o caminho absoluto da pasta do usuário nesta máquina. Com a cópia exata, o teste de guarda reprova e o gate não fica verde.
- `tests/test_guarda.py` e o `AGENTS` não estão no escopo do brief. Mudar qualquer um dos dois é decisão do dono (parada 5, e seção 6 do `AGENTS`).
- O resto do arquivo passa: `ruff`, formato e `mypy` estrito, sem nenhuma exceção. O sha256 é o que o brief espera.

## Pergunta ao dono

Como resolver?

- **(a) Exceção no teste de guarda, só para esse arquivo (recomendada).** O teste aceita `ia/porteiro_cliente.py` enquanto o sha256 dele for o da cópia registrada em `VERSOES_COPIADAS.toml`. Qualquer outro arquivo, ou essa cópia editada, continua reprovado. Exige incluir `tests/test_guarda.py` no escopo e uma frase na seção 5 do `AGENTS`.
- **(b) Corrigir na origem.** O `porteiro_local` passa a montar o caminho pela pasta do usuário, e este projeto copia a versão nova. É a solução mais limpa, mas depende de outro projeto e muda o arquivo que os demais já copiaram.

## O que já foi conferido

| Item | Situação em 2026-12-25, 15h43 |
|---|---|
| `gemma4:12b-mlx` na porta 11434 | instalado; digest começa por `ded7a2735003`, como o brief espera |
| Memória | livre: nenhum modelo carregado e ninguém na fila do porteiro |
| Amostra de 01/12 | 50 pares `external_id` e `versao_id` presentes no relatório |

**Atenção ao retomar:** o aceite 7 do brief espera que `exportar canonico --se-mudou` responda "sem mudança". Depois da coleta do brief 026 (repetitivos do TST), é preciso gerar a exportação nova antes.

## Decisões tomadas sem o dono

Nenhuma.
