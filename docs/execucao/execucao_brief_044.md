# Execução do brief 044 — STF e lacunas pela consulta pública do Pangea/BNP

Data: 2026-12-26. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Resultado:** a repercussão geral do STF voltou a ser acompanhada, agora pela consulta pública do Pangea/BNP. Entraram 55 temas que o banco não tinha (1456 a 1510). As súmulas e as súmulas vinculantes não passaram na medição e continuam sem fonte reserva.

Código no commit `767181a`; gate verde, 631 testes. Acessos ao Pangea/BNP: **72**, dentro do teto de 120 (55 na medição e no mapa, 17 na coleta real). Nenhum bloqueio.

## 1. Acesso

- **Busca:** `POST https://pangeabnp.pdpj.jus.br/api/v1/precedentes`, com o corpo `{"filtro": {...}}`. É a chamada que a própria página faz; o endereço está em `assets/config/env.js`, no campo `apiUrl`.
- Sem login, token, sessão ou cabeçalho especial. Robô identificado, de 10 a 15 segundos entre acessos, páginas de 100, a maior que a tela oferece.
- `robots.txt` devolve a própria página do site, sem regras.
- No código: intervalo mínimo de 10 a 15 segundos e teto de 120 acessos por rodada.

## 2. Medição do STF, com os cancelados

| Espécie | No banco | No Pangea/BNP | Cobertura | Textos iguais | Atualização | Decisão |
|---|---|---|---|---|---|---|
| Repercussão geral (`RG`) | 1.455 | 1.510 (1.455 comuns) | 100% | 1.449 de 1.455 (99,6%) | 15/10 a 17/12/2026 | **usar** |
| Súmula (`SUM`) | 736 | 734 | 99,7% | 449 de 734 (61%) | todas de 22/05/2025 | não usar |
| Súmula vinculante (`SV`) | 63 | 62 | 98,4% | 42 de 62 (68%) | todas de 22/05/2025 | não usar |

**Campo comparado:** nas súmulas, "Questão". Na repercussão geral, "Tese" com a tese oficial (1.286 de 1.292 iguais) e "Questão" com o título da página do tema (163 de 163). O banco guarda como texto do tema sem tese a descrição longa, que o Pangea/BNP não traz; comparada com ela, só 1 de 163 seria igual.

**As 6 teses diferentes são cortes do serviço.** O Pangea/BNP corta a tese em 4.000 caracteres, sem avisar: temas 533, 966, 976, 987, 1031 e 1234. O programa reconhece esse tamanho e nunca grava tese cortada.

**Situação:** nas súmulas, 734 de 734 equivalentes, comparadas pelo sentido ("APROVADO" com "Em vigor"), porque os literais do Pangea/BNP para súmulas não foram postos no vocabulário. Nas vinculantes, 60 de 62. As duas diferenças: a 9, que o STF marca como cancelada, aparece como "APROVADO"; a 30 está na lista em vigor do STF, com o aviso "pendente de publicação", e aparece como "PUBLICACAO_SUSPENSA". Nenhuma das duas conta como vinculante no banco. Na repercussão geral, com a conversão do programa, 1.321 de 1.322 comparáveis; os outros 133 têm no banco um literal sem conversão.

**O que faltou:** súmulas 152 e 274, revogadas, e a súmula vinculante 63.

### Tipos de diferença nas súmulas

| Tipo | Exemplo (oficial → Pangea/BNP) |
|---|---|
| Ortografia antiga | Súmula 2: "preso" → "prêso" |
| Abreviação | Súmula 672: "leis 8622/1993" → "Leis 8.622/93"; Súmula 678: "Consolidação das Leis do Trabalho" → "CLT" |
| Erro de digitação | Súmula 6: "antes de aprovada" → "antes de 7" |
| "nº", caixa e aspas | Súmula Vinculante 1: "Lei Complementar 110/2001" → "Lei Complementar nº 110/2001" |
| Palavra trocada | Súmula Vinculante 8: "da prescrição" → "de prescrição" |
| Texto diferente | **Súmula 131**, abaixo |

**Súmula 131: o texto suspeito é o do site do STF.** A página oficial repete, palavra por palavra, o enunciado da Súmula 130. O Pangea/BNP traz outro, que trata das "mercadorias incluídas na vigente lista III". O banco guarda o que o site publicou; nada foi alterado. Convém conferir com a publicação original.

## 3. O que foi gravado

| | Quantidade |
|---|---|
| Temas novos (1456 a 1510) | 55: 12 com tese e 43 só com a questão |
| Passam a contar como vinculantes | 3: temas 1456, 1483 e 1486 |
| Com repercussão geral negada, sem efeito | 20 |
| Divergências registradas | 14 |

Total de vinculantes: de 2.698 para **2.701**. Os três têm tese, repercussão geral reconhecida com reafirmação de jurisprudência e acórdão publicado ou trânsito em julgado.

**Temas a conferir com o site do STF (14):**

- **63:** o STF lista com repercussão geral; o Pangea/BNP diz "Não há repercussão geral".
- **392 e 1444:** o Pangea/BNP traz tese com repercussão geral reconhecida, e a lista de teses do STF de 01/12/2026 não a trazia. O 1444 trata da correção do FGTS. Continuam sem contar como vinculantes.
- **1432, 1433, 1434, 1439, 1440, 1442, 1446, 1447, 1448, 1450 e 1452:** tese que só declara a matéria infraconstitucional; repercussão geral negada.

## 4. Convivência com o site do STF

- Tema que veio do site do STF nunca recebe texto nem situação daqui; a diferença vira `DIVERGENCIA`, gravada uma vez.
- Se as duas coletas oficiais de repercussão geral deram certo nas últimas 24 horas, a fonte faz um acesso só e registra as datas de atualização. Se falharam, lê tudo (17 acessos).
- Quando o site voltar, o texto e a situação oficiais entram por cima.
- A fonte se chama `pangea-bnp-stf-rg` e roda logo depois das quatro do STF.

## 5. Os cinco requisitos do plano (etapa 2, item 3)

| # | Requisito | Resposta |
|---|---|---|
| 1 | Lista tudo, por tribunal e tipo | sim: total declarado e conferido, páginas de 100 |
| 2 | Traz o texto | sim, com ressalva: corta em 4.000 caracteres, e as súmulas do STF não são o texto oficial literal |
| 3 | Traz situação e datas | sim, com ressalva: só a data da última atualização, e ao menos um cancelamento não aparece (Súmula Vinculante 9) |
| 4 | Cobre todos, ou informa quem não enviou | sim: TSE, os 27 TREs e os três TJMs aparecem marcados como sem precedentes |
| 5 | Responde de forma estável | sim: duas leituras completas da repercussão geral no mesmo dia, 1.510 temas idênticos |

**Conclusão:** razoável para a repercussão geral. Para outra espécie ou tribunal, medir o texto antes.

## 6. Mapa das lacunas

Uma consulta por tribunal, com os cancelados. "NT" são notas técnicas, que não são precedente.

| Tribunal | No Pangea/BNP | No banco | Recomendação |
|---|---|---|---|
| TJGO | 83 súmulas, 54 IRDR, 3 IAC (15 NT) | nada | coletar |
| TJPE | 168 súmulas, 11 IRDR, 11 IAC | nada | coletar |
| TJMA | 11 IRDR, 12 IAC | nada | coletar |
| TJPB | 10 IRDR | 19 IRDR | não coletar: o banco tem mais |
| TJRN | 7 IRDR, 4 IAC | nada | coletar |
| TJSE | 19 IRDR, 1 IAC (3 NT) | nada | coletar |
| TJAP | 26 IRDR, 4 IAC (15 NT) | nada | coletar |
| TJSC | 42 IRDR, 37 IAC (12 NT) | 68 súmulas | coletar IRDR e IAC |
| TJES | 23 súmulas, 113 IRDR, 15 IAC (18 NT) | nada | coletar |
| TJMT | 17 IRDR (12 NT) | nada | coletar |
| TJPA | 32 súmulas, 16 IRDR, 9 IAC (14 NT) | nada | coletar |
| TJCE | 9 IRDR, 5 IAC (3 NT) | 72 súmulas | coletar IRDR e IAC |
| TJBA | 17 súmulas, 86 IRDR, 5 IAC (15 NT) | 17 súmulas | coletar IRDR e IAC |
| TRF1 | 105 IRDR, 6 IAC | nada | coletar |
| TRF2 | 7 IRDR, 1 IAC (17 NT) | 62 súmulas | coletar IRDR e IAC |
| TRF3 | 42 súmulas, 36 IRDR, 9 IAC (26 NT) | nada | coletar |
| TRT13 | 20 IRDR, 31 IAC (17 NT) | nada | coletar |
| TRT16 | 6 IRDR (12 NT) | nada | coletar |
| TRT22 | 25 IRDR, 2 IAC (12 NT) | nada | coletar |
| STM | 2 IRDR | 18 súmulas | coletar os 2 IRDR; não serve para conferir as súmulas |
| TNU | 394 PUIL | 402 temas | só conferência |

São **1.115 enunciados** em tribunais ou espécies que o banco não tem. O mapa conta; não mede a qualidade do texto. As paradas dos briefs 018 (TRF2) e 019 (TJSC e TJES), de PDF em tabela, podem ser resolvidas por aqui.

## Aceite

| # | Item | Resultado |
|---|---|---|
| 1 | Gate | verde, 631 testes |
| 2 | Cinco requisitos do plano | seção 5 |
| 3 | Tabela do STF e decisão | seção 2 |
| 4 | Segunda leitura das mesmas respostas | 0 novos, numa cópia do banco |
| 5 | Texto ou situação oficial trocado; linhas antigas | nenhum; intactas, por impressão digital de todas as tabelas |
| 6 | Acessos | 72 de 120 |
| 7 | Exportação e qualidade | `canonico_20261226-225032.jsonl`: 10.871 enunciados, 55 novos; nos antigos, só o evento de divergência em 14. Qualidade: `ATENÇÃO: 4 pontos` |
| 8 | Mapa das lacunas | seção 6 |

## Perguntas ao dono

1. **Súmulas e súmulas vinculantes do STF:** o texto do Pangea/BNP não serve, mas os números e quase todas as situações batem. Usar só como aviso de súmula nova ou de mudança de situação, sem gravar texto? Recomendação: sim. Limite: a base é de 22/05/2025 e não traz a Súmula Vinculante 63.
2. **Lacunas:** autorizar um brief para coletar os 1.115 enunciados do mapa, medindo antes o texto por amostra?

## Decisões tomadas sem o dono

1. **A questão foi comparada com o título da página do tema**, e não com a descrição longa. O brief manda usar o campo certo de cada espécie. Com a descrição, a repercussão geral teria 88,5% e ficaria de fora.
2. **Tese cortada nunca é gravada.** Em tema novo, entra só a questão, e o tema vai para a lista a conferir. Hoje não há nenhum.
3. **"Mérito julgado" sem acórdão publicado não é convertido em `vigente`.** Segue a regra já usada para o TST.
4. **A lista "a conferir" inclui também tese que a coleta oficial não tem**, e não só diferença de situação. No relatório de qualidade, vira ponto só quando há tema novo nela.
5. **`conferido_em` corrigido.** No código do brief 043, fechado horas antes, um tema sem tese fora do rodízio sairia como conferido sem ter sido lido. Foi corrigido antes de qualquer rodada, e nenhum dado saiu errado.
6. **`registro.py`, `config.py` e `coleta/http.py`** estão fora da lista do 044 e entram pela autorização que o dono deu para os dois briefs.

## Pendências

- Os 55 temas novos estão na fila da classificação, que a próxima rodada do dono resolve.
- O Tema 1462 aparece com acórdão publicado, mas sem tese no Pangea/BNP; não conta como vinculante.
