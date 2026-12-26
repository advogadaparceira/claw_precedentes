# Execução do brief 043 — STF com poucos acessos e duas situações da TNU

Data: 2026-12-26. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Resultado:** a rodada do STF passa de cerca de 970 acessos para cerca de 149, e os temas 87 e 130 da TNU saem como `revisado` e `superado`. **O STF continua recusando o acesso:** 403 no `robots.txt` em 26/12/2026, às 19:33:02 (Brasília). Foi um acesso só, sem nova tentativa.

Código no commit `d60efb0`; gate verde, 610 testes.

## 1. O que cada rodada lê do STF

| Ordem | Fonte | Páginas | Acessos |
|---|---|---|---|
| 1 | Teses de repercussão geral | tudo | 3 |
| 2 | Súmulas vinculantes | a lista e as 63 páginas | 64 |
| 3 | Temas sem tese | os saltos novos e 40 em rodízio | 40 |
| 4 | Súmulas comuns | a lista, as novas e 40 em rodízio | 41 |
| — | `robots.txt` | uma leitura para as quatro | 1 |

- **Rodízio:** entram primeiro as páginas lidas há mais tempo. A ordem sai das capturas de coletas concluídas; não há tabela nova. Página lida numa coleta que falhou não conta como lida.
- **Teto:** 200 acessos por rodada, somando as quatro fontes, o `robots.txt` e as novas tentativas. Ao chegar nele, a fonte grava o que leu e registra o ponto (`PONTO`, com o número em que parou).
- **Intervalo:** de 10 a 15 segundos, no código. A configuração só consegue aumentar.
- **`--completo`:** existe em `stf-sumulas` e `stf-temas-sem-tese`, sem teto. As outras duas fontes já leem tudo. A rodada nunca usa essa opção.

## 2. Leitura parcial não é desaparecimento

- Página fora do grupo continua contada como presente. Só gera `DESAPARECIMENTO` a súmula que sai da lista oficial.
- A lista traz a marca de situação de todas as súmulas. Por isso, uma súmula cancelada é percebida na mesma rodada, mesmo fora do grupo e sem acesso a mais.
- O relatório de qualidade mostra a data da leitura mais antiga de cada fonte em rodízio. Acima de 180 dias, vira ponto de atenção.

## 3. TNU

| Tema | Literal | Antes | Agora |
|---|---|---|---|
| 87 | Julgado (Revisado pelo Tema 128) | `vigente` | `revisado` |
| 130 | Julgado - Superado pelo Tema 375/TNU | `vigente` | `superado` |

Gravado com `reconverter-situacao TNU`, depois de conferido numa cópia do banco: dois eventos `MUDANCA_SITUACAO`, nenhum outro registro.

## Aceite

| # | Item | Resultado |
|---|---|---|
| 1 | Gate | verde, 610 testes |
| 2 | Com respostas falsas, num site inventado do tamanho do verdadeiro | 149 acessos por rodada; as 736 súmulas cobertas em 19 rodadas; `robots.txt` negado gera um acesso; nenhum desaparecimento falso |
| 3 | Temas 87 e 130 | corrigidos; nenhum outro registro da TNU mudou |
| 4 | Total de vinculantes | 2.698, igual |
| 5 | Linhas antigas do banco | intactas, por impressão digital de todas as tabelas |

Arquivo dos outros projetos: `canonico_20261226-223315.jsonl`; mudaram só os temas 87 e 130. Relatório de qualidade: `ATENÇÃO: 3 pontos`.

## Arquivos fora do Escopo, autorizados pelo dono

O brief pedia coisas que ficam em arquivos fora da lista. O trabalho parou antes de qualquer alteração, e o dono autorizou: `cli.py` (ordem e `--completo`), `config.py` (intervalo), `coleta/http.py` (`robots.txt` e teto divididos pelas quatro fontes) e `registro.py` (presença sem leitura), com os testes deles.

## Decisões tomadas sem o dono

1. **Tema que já ganhou tese não é mais lido como "tema sem tese".** Sem isso, assim que o STF voltasse, a questão entraria por cima da tese nova como versão mais recente. Hoje nenhum tema está nessa situação.
2. **Rótulos já vistos contam como estrutura conhecida nos temas sem tese.** Um grupo de 40 não mostra todos os campos do site, e cada rodada pareceria uma página nova, com risco de suspender a coleta.
3. **O arquivo de testes `tests/fontes/test_stf_rodizio.py` é novo**, porque os casos envolvem as quatro fontes.

## Pendências

- As quatro fontes do STF seguem sem coleta desde 01/12/2026.
