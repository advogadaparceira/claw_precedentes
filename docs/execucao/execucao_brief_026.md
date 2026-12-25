# Execução do brief 026 — Nova tentativa única: repetitivos do TST e robots.txt do TSE

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7). A condição da fila (não antes de 07/12/2026) estava cumprida.

| Alvo | Resultado | Decisão |
|---|---|---|
| Repetitivos do TST | o portal respondeu; 327 enunciados coletados | coletado (`CERTIFICADO_COM_RESSALVAS`) |
| `robots.txt` do TSE | HTTP 403 (Akamai), como em 30/11/2026 | continua `SEM_COLETA_AUTOMATICA`; o brief 011 (súmulas do TSE) não volta à fila |

Gate verde (519 testes). Código no commit `050b823`: `certificacao.json` 1.10 e o motivo da fonte fora da rodada semanal.

## Pedidos feitos

| Hora (Brasília) | Endereço | Resposta |
|---|---|---|
| 15:44:10 | `www.tse.jus.br/robots.txt` | 403, "Access Denied" (1 pedido, sem repetição) |
| 15:44:11 a 15:44:59 | `www.tst.jus.br`: `robots.txt` e quatro páginas | 200 nos cinco |
| 15:45:14 em diante | os mesmos cinco, na segunda coleta | 200 nos cinco |

Intervalo de 10 a 15 s entre os pedidos ao TST.

## Coleta do TST

| Espécie | Lidos | Com tese | Só questão | Sem texto | Saltos |
|---|---|---|---|---|---|
| `TEMA_REPETITIVO` (IRR) | 322 | 226 | 96 | 0 | 0 |
| `IAC` | 3 | 1 | 1 | 1 (inadmitido) | 0 |
| `IRDR` | 2 | 1 (suspensa) | 1 | 0 | 0 |

- **Segunda coleta:** 0 enunciados, 0 versões, 0 mudanças e 0 eventos.
- **Conferência:** os 326 textos foram achados na página capturada, comparados sem espaços nem pontuação.
- **Banco:** as linhas antigas ficaram intactas em todas as tabelas.
- **Origem:** os 327 têm fonte, site, endereço, data e hora.

**Efeito na exportação, calculado sem gerar arquivo:** 227 registros novos contam como vinculantes (226 IRR e o IAC 2). O total iria de 2.472 para 2.699, em 10.811 enunciados.

## Parada — Tema 272 do TST (parada obrigatória 2)

As duas páginas oficiais trazem o mesmo texto, mas só uma tem o ponto final ("…art. 143 da CLT." e "…art. 143 da CLT"). O módulo guardou o texto da Tabela Completa e registrou o outro em `texto_em_precedentes_vinculantes`, como previsto no brief 010.

**Pergunta ao dono:** posso manter o texto da Tabela Completa? Recomendo que sim: a diferença não muda o sentido, e os dois textos estão guardados.

## Observações para o dono

1. **Os repetitivos do TST não estão na rodada semanal.** A exclusão foi decisão do dono, por causa do bloqueio. Sem ela, as teses novas não entram. São cinco pedidos por semana.
2. **Temas 112, 321 e 322:** contam como vinculantes, porque estão na lista oficial de Precedentes Vinculantes, mas o TST informa "aguardando a publicação do acórdão".
3. **Tema 36:** já traz tese julgada em 19/11/2026, mas não está na lista de vinculantes. Fica como questão afetada, e não conta.
4. **Tema 13:** transitou em julgado e não está na lista de vinculantes. Não conta, mas o rótulo sai "Afetado: julgamento pendente", que é impreciso.

## Decisões tomadas sem o dono

1. **Nenhum arquivo de exportação foi gerado.** O brief não pede, e os outros projetos leem o `ULTIMA.json`.
2. **A fonte continua fora da rodada semanal** até decisão do dono. Só o motivo escrito no código foi atualizado.
