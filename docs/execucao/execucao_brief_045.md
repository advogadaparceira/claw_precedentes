# Execução do brief 045 — Tribunais que faltam pelo Pangea/BNP e teses do STF

Data: 2026-12-26. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Resultado:**

- **Teses do STF:** 13 temas ganharam a tese que faltava. Os temas 392 e 1444 passaram a contar como vinculantes; os outros 11 têm repercussão geral negada.
- **Tribunais que faltavam:** entraram 501 enunciados de 16 tribunais (348 súmulas e 153 IAC).
- **IRDR: não coletados.** Só 90,0% dos textos são iguais aos oficiais, abaixo do mínimo de 95%. São 612 enunciados à espera do dono.
- **Vinculantes:** de 2.701 para **2.782**.

Código nos commits `d96ad5d` e `e62b667`; gate verde, 669 testes. Acessos ao Pangea/BNP: **56** (38 na medição, 18 na coleta), de um teto de 150. Mais um acesso ao PDF oficial de cada um de três tribunais. Nenhum bloqueio.

## 1. Teses do STF

- O programa agora lê a página de andamento do processo, de onde sai a tese quando a página do tema não a traz. **Não foi provado com a página real:** o site do STF responde 403 e não foi acessado. A estrutura foi feita pelo que o brief descreve e testada com páginas inventadas; estrutura desconhecida vira erro registrado, nunca texto.
- Enquanto o site não volta, a tese vem do Pangea/BNP, relida das respostas já guardadas, sem acesso novo.

| Temas | Resultado |
|---|---|
| 392 e 1444 | com tese, origem Pangea/BNP, contam como vinculantes |
| 1432, 1433, 1434, 1439, 1440, 1442, 1446, 1447, 1448, 1450 e 1452 | com tese, repercussão geral negada, não contam |
| 63 | continua a conferir: o STF lista com repercussão geral, e o Pangea/BNP diz que não há |

## 2. Medição do texto

Comparação com os tribunais que o banco já tem por fonte oficial, sem contar textos vazios.

| Espécie | Tribunais comparados | Comparados | Iguais | Iguais na leitura | Diferentes | Total | Decisão |
|---|---|---|---|---|---|---|---|
| Súmula | TJSP, TJBA | 178 | 162 | 16 | 0 | **100%** | coletar |
| IAC (tese) | TJRJ, TJRS, TJSP, TRF4, TRF5, TRF6 | 31 | 29 | 1 | 1 | **96,8%** | coletar |
| IRDR (tese) | TJPR, TJRJ, TJRS, TJSP, TRF4 | 201 | 164 | 17 | 20 | **90,0%** | não coletar; exemplos ao dono |

Vazios no Pangea/BNP: 6 IRDR e 2 IAC. A amostra de IAC é pequena: um erro a mais a levaria a 93,5%.

### Exemplos de IRDR diferentes

| Caso | Fonte oficial | Pangea/BNP |
|---|---|---|
| **TJPR 45: sentido oposto** | "Havendo previsão legal específica, **é possível a incidência** do Adicional por Tempo de Serviço…" | "O Adicional por Tempo de Serviço (ATS) **não pode ser incluído** na base…" |
| TJPR 54: outra redação | "Nos casos de pagamento a menor de valores remuneratórios a professores contratados temporariamente…" | "Atrasar ou parcelar vencimentos, soldos, proventos ou pensões de servidores públicos…" |
| TJPR 55: falta um trecho | "de ambos os sexos, **no contexto de violência doméstica e familiar**" | "de ambos os sexos" |
| TJPR 37: sobra um item | uma tese | a mesma tese e um item 2 |
| TJPR 5: uma letra | "caracterizam" | "caracteriza" |
| TJRS 11: sem tese | tese completa, 588 palavras | "Tese excede número máximo de caracteres." |
| TJSP 13: outra tese | tese do TJSP | "TESE FIRMADA NO STJ (TEMA 1097)…" |
| TJSP 4: acréscimo | "Tese jurídica aprovada relativa ao tema 01" | um endereço de acórdão e "TESES FIRMADAS PELO TJSP EM IRDR" |
| TJSP 47: uma palavra | "nos termos o art. 3º" | "nos termos do art. 3º" |
| TJRJ 37: acréscimo na oficial | "… 1.ED desprovido em 15.12.2025." | sem a frase |

Cerca de metade dos 20 é acréscimo de um dos lados (endereço, observação, andamento). Nos outros, há palavra da tese trocada, faltando ou sobrando.

### Conferência com o PDF oficial, um acesso por tribunal

| Tribunal | Conferidos | Iguais, em sequência | O que há nos demais |
|---|---|---|---|
| TJSC, IAC | 37 | 33 | 1, 9 e 24: tese igual, com anotação do serviço ("tese revista…", "TESE CANCELADA…", "Revisão da redação…"); 8, cancelado: o Pangea/BNP traz os motivos da inadmissão, e o PDF diz só "Não admitido" |
| TJES, súmulas | 23 | 19 | 5, 12, 17 e 22: todas as palavras estão no PDF, na mesma ordem; a linha da tabela é cortada por outra coluna |
| TRF2, IAC | 1 | 1 | — |

Foram conferidos todos os enunciados com texto, e não só cinco de cada.

## 3. Coleta

| Tribunal | Súmulas | IAC | IRDR não coletados | Novos vinculantes |
|---|---|---|---|---|
| TJGO | 83 | 3 | 54 | 0 |
| TJPE | 168 | 9 de 11 | 11 | 6 |
| TJMA | — | 12 | 11 | 9 |
| TJRN | — | 4 | 7 | 0 |
| TJSE | — | 1 | 19 | 1 |
| TJAP | — | 4 | 26 | 3 |
| TJSC | já tinha | 37 | 42 | 35 |
| TJES | 23 | 15 | 113 | 2 |
| TJPA | 32 | 9 | 16 | 5 |
| TJCE | já tinha | 5 | 9 | 1 |
| TJBA | já tinha | 5 | 86 | 2 |
| TRF1 | — | 6 | 105 | 0 |
| TRF2 | já tinha | 1 | 7 | 0 |
| TRF3 | 42 | 9 | 36 | 0 |
| TRT13 | — | 31 | 20 | 14 |
| TRT22 | — | 2 | 25 | 1 |
| TJMT, TRT16, STM | — | — | 17, 6 e 2 | 0 |
| **Total** | **348** | **153** | **612** | **79** |

**Conta com o mapa do brief 044:** 501 gravados + 2 registros de teste do próprio serviço ("TESTE IAC 4" e "TESTE IAC 5", do TJPE) + 612 IRDR = 1.115.

Só IAC conta como vinculante, e só com tese e situação de acórdão publicado ou trânsito em julgado. Súmula de tribunal estadual ou regional é orientação.

### Textos com problema, não usados (38)

| Problema | Onde | O que ficou no banco |
|---|---|---|
| Caracteres estragados | 9 súmulas e o IAC 2 do TJGO; IAC 10, 11 e 12 do TJMA | súmula sem texto; IAC só com a questão |
| Mesmo texto em números diferentes | 14 IAC do TRT13; súmulas 76 e 77 do TJPE | idem |
| Andamento no lugar da tese | TJGO IAC 1; TJCE IAC 1, 2 e 3; TRT13 IAC 5 e 7 | só a questão |
| Cortado pelo serviço | TJPE IAC 8 | só a questão |
| "Tese sugerida" | TJRN IAC 1 | só a questão |
| Declara que não houve tese | TRF1 IAC 1 | só a questão |

- **TRT13:** o serviço registra o mesmo processo com até três números (1, 67 e 73, por exemplo). Pela regra do brief, nenhum dos textos é usado.
- **TJPE IAC 8:** tem 3.986 caracteres e termina no meio da frase. A margem do reconhecimento de corte passou de 10 para 100 caracteres.
- O relatório de qualidade lista esses casos em "Textos com problema no Pangea/BNP".

### Situações

- **Não convertidas:** "Em revisão" (17 súmulas do TRF3), "Não admitido" e "Suscitado" (um IAC do TRT13 cada). Saem como "Situação não confirmada".
- **Entraram na tabela:** "Superado" e "Sobrestado por tema do STJ" (TJ); "Vigente", "Revisado" e "Em julgamento" (TRF). "Não admitido" ficou registrado como sem situação para TJ e TRF. Nenhum enunciado antigo desses tribunais muda por isso.

## 4. Na rodada

- As 16 fontes (`pangea-bnp-tjgo` a `pangea-bnp-trt22`) rodam logo depois da repercussão geral do Pangea/BNP, uma consulta por tribunal.
- Teto de 60 acessos por rodada, sem contar os do STF. Uma rodada usa cerca de 18.
- Recusa de acesso (401, 403, 429 ou desafio) encerra o Pangea/BNP até o fim da rodada.
- Se um tribunal passar a ter fonte oficial, o texto dela prevalece, e o Pangea/BNP não o altera.

## 5. Achado fora da lista do brief

O Pangea/BNP também tem 82 súmulas e 17 IAC do TJPR e 8 IAC do TJMG, que o banco não tem. Não foram coletados.

## Aceite

| # | Item | Resultado |
|---|---|---|
| 1 | Gate, com testes da página de andamento | verde, 669 testes |
| 2 | Temas 392 e 1444 vinculantes; 11 negados não | sim |
| 3 | Medição e decisão por espécie | seção 2 |
| 4 | Total por tribunal comparado com o mapa | seção 3 |
| 5 | Segunda leitura das mesmas respostas, numa cópia | 0 enunciados, 0 versões, 0 eventos |
| 6 | Vinculantes explicados | 2.701 + 2 (STF) + 79 (IAC) = 2.782; nenhum saiu |
| 7 | Registros antigos | só os 13 temas do STF mudaram; linhas antigas de todas as tabelas intactas, por impressão digital |
| 8 | Paradas 018 e 019 | encerradas para IAC e súmulas; falta a decisão sobre os IRDR |
| 9 | `exportar canonico --se-mudou` e `qualidade` | feitos: `canonico_20261226-235733.jsonl`, 11.372 enunciados |

A exportação rodou duas vezes: uma depois da seção 1 e outra no fim.

## Decisões tomadas sem o dono

1. **"Superado" e outras quatro situações na tabela.** O sentido é literal, e outra família já as convertia do mesmo modo. "Em revisão" ficou de fora: não diz se a súmula ainda vale.
2. **"Tese sugerida" não é usada.** O próprio texto não diz se foi firmada.
3. **Registros de teste do serviço** ficam só como aviso de coleta, sem virar enunciado.
4. **Conferência com os PDFs em todos os enunciados**, em vez de cinco: o acesso era o mesmo.
5. **Módulo novo** `fontes/pangea_bnp_tribunais.py` e vocabulário `textos_do_pangea_bnp.json`, para não mexer na fonte do STF.

## Pergunta ao dono

**Os 612 IRDR:** 90,0% iguais, abaixo dos 95%. Opções:

- (a) não coletar;
- (b) coletar só número, situação e questão, sem a tese e sem contar como vinculante;
- (c) coletar a tese com a marca "a conferir", sem contar como vinculante.

Recomendação: **(b)**. O banco passa a saber que o incidente existe, e nenhuma tese trocada entra. As questões também não são cópia fiel (47 de 54 iguais, 87%), por isso levariam a mesma marca.
