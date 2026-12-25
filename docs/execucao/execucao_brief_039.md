# Execução do brief 039 — Repetitivos do TST na entrega e liberação do brief 038

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Resultado:** tudo o que o brief pede foi feito, e os números bateram.

| Aceite | Esperado | Medido |
|---|---|---|
| Gate | verde | verde (528 testes) |
| `conta_como_vinculante` | 2.472 → 2.696, em 10.811 enunciados | igual |
| Novos vinculantes | 224 (223 temas e o IAC 2) | igual |
| Temas 36, 112, 321 e 322 | não contam; rótulo novo | sim |
| Tema 13 | "Superado" | sim |
| Temas 11, 25, 32 e 39 | não afetados | iguais |
| 10.484 registros antigos | nenhum muda | nenhum mudou, em memória e no arquivo gerado |
| Linhas antigas do banco | intactas | intactas em todas as tabelas |
| Teste de guarda | aceita só a cópia exata do cliente do porteiro | sim |

Código no commit `9d08777`.

## Coleta e arquivos

- **`coletar tst-repetitivos`, uma vez:** 327 lidos, 0 enunciados, 0 versões e 4 mudanças de situação (temas 36, 112, 321 e 322).
- **`trf6` e `pet_sint`:** `dados/exportacoes/ULTIMA.json`; hoje, `canonico_20261225-205203.jsonl`.
- **`pandora_96`:** `dados/exportacoes/pandora_96_20261225-205203/` (9.849 arquivos).
- **Pastas anteriores do `pandora_96`:** as três têm `NAO_IMPORTAR.txt`, que aponta para a nova.

## O que mudou no código

| Arquivo | Mudança |
|---|---|
| `fontes/tst_repetitivos.py` | situação própria quando "Último Movimento" traz "aguardando a publicação do acórdão" |
| `conversao_situacao.json` 1.31 | as duas situações novas viram `afetado` |
| `efeito.py`, `leitura.py` | rótulo "Julgado: aguardando a publicação do acórdão" |
| `textos_sem_tese.json` 1.2 | Tema 13 em `superados` |
| `cli.py` | `tst-repetitivos` na rodada semanal; nenhuma fonte fica fora |
| `tests/test_guarda.py` | exceção pelo sha256 de `VERSOES_COPIADAS.toml`; testada com cópia exata, editada, sem registro, em outra pasta e com segredo |

- **`exportacao.py` não precisou mudar.** A regra de `superados` já não olhava o tipo do texto. O teste passou a cobrir `QUESTAO`.
- **Quebra só na linha:** o código já se comportava assim em IAC e IRDR. O teste passou a conferir que os repetitivos continuam gravados.

## Observação para o dono

**A primeira situação nova de um IAC ou IRDR do TST vira quebra.** O módulo só conhece os textos exatos de "Último Movimento" vistos em 30/11/2026, que trazem datas. Quando um deles mudar, a linha não é atualizada até a tabela ser ampliada. Hoje são cinco registros.

## Decisões tomadas sem o dono

1. **Avisos das duas pastas mais antigas** também passaram a apontar para a exportação nova.
2. **As duas situações novas ficam em `leitura.py`**, usadas pela coleta e pelo rótulo, para não haver dois textos diferentes.
