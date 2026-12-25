# Execução do brief 035 — Correção da situação dos precedentes

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7).

**Resultado:** os quatro grupos foram corrigidos, e todos os números medidos no passo 1 bateram com os esperados.

| Grupo | Medido no acervo de 01/12/2026 | Esperado |
|---|---|---|
| Temas com repercussão geral negada | 488 (473 da lista e 15 da página do tema) | 488 |
| Textos que não são tese | 46, dos quais 17 constavam como `vigente` | 46 e 17 |
| Temas do STJ sem tipo | 18 (1270 e 1475 a 1491) | 18 |
| Enunciados com item cancelado | 9 | 9 |

- **Banco:** nenhuma linha antiga mudou. Só houve acréscimo.
- **Segunda coleta do STJ e do TST:** não gravou nada.
- **Gate:** verde (445 testes).
- **Pergunta ao dono:** três casos ficaram fora das regras do brief. Estão em "Pergunta ao dono".

| Commit | Conteúdo |
|---|---|
| `a1ee8d6` | `leitura.py`, `textos_sem_tese.json`, regras do tipo vazio, tabela de situação 1.30 e testes |

## Fase 1 — Proposta

```python
# leitura.py
def repercussao_geral_negada(especie, situacao_literal, campos_fonte) -> bool
def motivo_sem_tese(external_id, texto_tipo, sha256_texto, texto) -> str | None
def itens_cancelados(campos_fonte, situacao_literal, texto) -> list[ItemCancelado]
class ItemCancelado: item, alinea, no_texto_vigente, marca
# fontes/stj_precedentes_qualificados.py
def especie_sem_tipo(situacao, data_afetacao) -> tuple[str, int] | None
```

## Fase 2 — Crítica

1. **"Item I da Súmula nº 108 cancelado".** A forma "item LISTA cancelado" do brief não cobria o trecho "da Súmula nº N" no meio, que aparece em duas das nove súmulas esperadas. A regra aceita esse trecho, e só no masculino: "item II da Súmula nº 437 cancelada" fala da súmula, não do item.
2. **Tipo informado depois, com o mesmo texto.** O registro só grava campos quando o texto muda. O tipo informado se perderia. Um evento `LIGACAO`, gravado uma vez, guarda o tipo nesse caso.
3. **Tipo novo e desconhecido.** Continua `QUEBRA_COLETA`, mesmo que o número já exista. Aproveitar o número poderia juntar textos de espécies diferentes.

## Fase 5 — Certificação

### Execução no banco real

| Passo | Resultado |
|---|---|
| `leitura.py` antes de coletar | igual ao esperado nos quatro grupos |
| `reconverter-situacao STF` | 473 eventos |
| `reconverter-situacao STJ` | 0 eventos: nenhum tema gravado tinha a situação alterada |
| STJ, primeira coleta | 2.447 linhas, 40 enunciados novos, 58 versões novas, 42 mudanças de situação, 44 linhas repetidas |
| STJ, segunda coleta | 0 enunciados, 0 versões, 0 mudanças, 0 eventos |
| TST súmulas, primeira coleta | 3 mudanças de situação: súmulas 6, 331 e 372, agora `alterado` |
| TST súmulas, segunda coleta | 0 enunciados, 0 versões, 0 mudanças, 0 eventos |

### Linhas antigas intactas

Contagem e impressão digital das linhas que já existiam, antes e depois:

| Tabela | Linhas antigas | Impressão (início), antes e depois | Total agora |
|---|---|---|---|
| `versao_enunciado` | 10.351 | `848c5e364fba8ef2f32f6926` | 10.409 |
| `enunciado` | 10.444 | `2785ff2dc243ba56125706d7` | 10.484 |
| `evento` | 12.970 | `877d04908aaeeff09bd4e570` | 13.590 |

### Novidades do STJ publicadas depois de 01/12/2026

- **22 temas novos sem tipo:** 1492 a 1513, todos pela regra 1 (`RESP_RELEVANCIA`).
- **18 textos novos em temas que já existiam.** Nos temas 1180, 1322, 1403, 1412 e 1423, a tese substituiu o aviso "*Aguardando a publicação do acórdão". Eles deixam de ser marcados.
- **Quatro temas passaram a trazer esse aviso:** 1341, 1351, 1359 e 1415. A tabela já os marca.
- **Nenhuma frase nova** precisou entrar na tabela.

## Lista 1 — Repercussão geral negada (488)

**Pela lista de teses (473):** 7, 9, 10, 11, 12, 14, 23, 35, 37, 39, 62, 65, 68, 73, 78, 81, 83, 85, 86, 99, 103, 105, 108, 119, 120, 122, 127, 133, 134, 140, 143, 144, 151, 164, 174, 175, 178, 180, 181, 182, 183, 186, 188, 189, 193, 194, 195, 196, 197, 198, 199, 200, 205, 213, 215, 218, 219, 229, 230, 232, 233, 234, 236, 243, 245, 248, 250, 251, 252, 255, 260, 263, 267, 268, 269, 270, 271, 273, 274, 275, 276, 286, 287, 288, 290, 291, 292, 301, 306, 307, 310, 316, 318, 319, 320, 321, 330, 331, 332, 333, 341, 347, 352, 353, 354, 356, 357, 375, 378, 389, 397, 398, 401, 404, 405, 406, 407, 413, 417, 418, 419, 420, 421, 422, 424, 425, 426, 427, 428, 429, 433, 436, 442, 443, 444, 446, 458, 459, 460, 461, 462, 463, 464, 466, 467, 468, 482, 489, 493, 502, 507, 534, 538, 539, 547, 552, 557, 560, 563, 566, 567, 568, 570, 574, 575, 577, 583, 584, 585, 586, 587, 588, 589, 591, 596, 597, 601, 604, 605, 609, 610, 611, 614, 617, 618, 620, 621, 623, 625, 628, 629, 631, 632, 634, 636, 637, 640, 641, 654, 655, 657, 658, 659, 660, 662, 663, 673, 675, 677, 681, 687, 695, 701, 702, 706, 710, 711, 714, 715, 716, 717, 718, 719, 720, 726, 729, 730, 731, 734, 735, 740, 741, 742, 746, 747, 749, 750, 751, 752, 753, 759, 760, 762, 764, 765, 766, 767, 769, 770, 773, 776, 780, 783, 785, 787, 789, 790, 791, 795, 797, 798, 799, 800, 802, 803, 804, 805, 807, 812, 813, 814, 819, 824, 828, 834, 845, 848, 851, 852, 861, 862, 866, 867, 868, 869, 870, 871, 875, 876, 878, 879, 880, 882, 883, 886, 887, 889, 890, 892, 893, 895, 896, 898, 901, 902, 904, 908, 909, 910, 911, 913, 920, 923, 926, 927, 929, 931, 938, 943, 945, 949, 954, 955, 956, 957, 960, 963, 978, 981, 993, 997, 1005, 1006, 1007, 1008, 1014, 1017, 1018, 1023, 1025, 1026, 1028, 1029, 1030, 1045, 1058, 1060, 1064, 1073, 1076, 1077, 1078, 1088, 1089, 1098, 1100, 1104, 1105, 1106, 1107, 1109, 1110, 1111, 1115, 1116, 1117, 1123, 1129, 1131, 1133, 1134, 1136, 1139, 1144, 1146, 1149, 1151, 1152, 1159, 1160, 1162, 1163, 1165, 1168, 1173, 1176, 1179, 1181, 1183, 1188, 1197, 1201, 1203, 1206, 1212, 1215, 1216, 1221, 1222, 1225, 1227, 1228, 1230, 1233, 1243, 1245, 1248, 1249, 1257, 1259, 1261, 1263, 1264, 1265, 1269, 1272, 1273, 1278, 1281, 1283, 1285, 1288, 1292, 1294, 1295, 1296, 1301, 1306, 1307, 1312, 1314, 1318, 1321, 1325, 1327, 1328, 1330, 1331, 1333, 1334, 1336, 1339, 1340, 1342, 1345, 1346, 1350, 1351, 1356, 1357, 1358, 1359, 1362, 1363, 1364, 1365, 1372, 1377, 1378, 1379, 1384, 1385, 1387, 1393, 1394, 1395, 1402, 1405, 1409, 1414, 1416, 1418, 1430.

**Pela página do tema (15):** 38, 449, 481, 1354, 1432, 1433, 1434, 1439, 1440, 1442, 1446, 1447, 1448, 1450, 1452.

**Tema 960:** está na lista "sem repercussão geral", mas o texto publicado é de mérito ("É constitucional a incidência do fator previdenciário…"). Segue a regra da lista, como manda o brief.

## Lista 2 — Textos que não são tese (46)

| Enunciado | Situação convertida em 01/12/2026 | Motivo |
|---|---|---|
| `STF:TEMA_RG:115` | vigente | a fonte declara que não foi fixada tese |
| `STJ:TEMA_REPETITIVO:1180` | vigente | a fonte aguarda a publicação do acórdão e ainda não traz a tese |
| `STJ:TEMA_REPETITIVO:1243` | vigente | a fonte aguarda a publicação do acórdão e ainda não traz a tese |
| `STJ:TEMA_REPETITIVO:1322` | vigente | a fonte aguarda a publicação do acórdão e ainda não traz a tese |
| `STJ:TEMA_REPETITIVO:1403` | vigente | a fonte aguarda a publicação do acórdão e ainda não traz a tese |
| `STJ:TEMA_REPETITIVO:1412` | vigente | a fonte aguarda a publicação do acórdão e ainda não traz a tese |
| `STJ:TEMA_REPETITIVO:1423` | vigente | a fonte aguarda a publicação do acórdão e ainda não traz a tese |
| `TJPR:IRDR:8` | vigente | incidente julgado prejudicado, sem tese |
| `TJRJ:IRDR:10` | vigente | a fonte declara que não foi fixada tese |
| `TJRS:IRDR:10` | vigente | a fonte declara que não foi fixada tese |
| `TJRS:IRDR:23` | vigente | a fonte declara que não foi fixada tese |
| `TJRS:IRDR:24` | vigente | a fonte declara que não foi fixada tese |
| `TRT03:IRDR:8` | vigente | incidente extinto sem resolução do mérito |
| `TRT04:IRDR:33` | vigente | o campo da tese só traz pontuação ou número de processo |
| `TRT09:IAC:11` | vigente | incidente extinto sem resolução do mérito |
| `TRT11:IRDR:3` | vigente | o texto declara nulos os atos processuais e extingue o feito sem resolução do mérito |
| `TRT23:IRDR:1` | vigente | incidente não admitido |
| `TRT01:IRDR:22` | sem conversão | o campo da tese só traz pontuação ou número de processo |
| `TRT01:IRDR:32` | sem conversão | o campo da tese só traz pontuação ou número de processo |
| `TRT02:IRDR:28` | afetado | o campo da tese só traz pontuação ou número de processo |
| `TRT02:IRDR:3` | sem conversão | a fonte declara que não foi fixada tese |
| `TRT02:IRDR:8` | sem conversão | a fonte declara que não foi fixada tese |
| `TRT03:IRDR:28` | sem conversão | incidente não admitido |
| `TRT03:IRDR:31` | sem conversão | incidente não admitido |
| `TRT03:IRDR:32` | sem conversão | incidente não admitido |
| `TRT03:IRDR:33` | sem conversão | incidente não admitido |
| `TRT04:IAC:2` | sem conversão | o campo da tese só traz pontuação ou número de processo |
| `TRT04:IRDR:32` | sem conversão | o campo da tese só traz pontuação ou número de processo |
| `TRT04:IRDR:34` | sem conversão | o campo da tese só traz pontuação ou número de processo |
| `TRT04:IRDR:38` | sem conversão | o campo da tese só traz pontuação ou número de processo |
| `TRT05:IAC:4` | sem conversão | a fonte declara que não foi fixada tese |
| `TRT05:IRDR:11` | sem conversão | a fonte declara que não foi fixada tese |
| `TRT05:IRDR:12` | sem conversão | a fonte declara que não foi fixada tese |
| `TRT05:IRDR:23` | sem conversão | a fonte declara que não foi fixada tese |
| `TRT05:IRDR:6` | sem conversão | a fonte declara que não foi fixada tese |
| `TRT09:IAC:14` | sem conversão | incidente não admitido |
| `TRT09:IAC:8` | sem conversão | incidente não admitido |
| `TRT09:IRDR:2` | cancelado | incidente não admitido |
| `TRT09:IRDR:27` | sem conversão | incidente não admitido |
| `TRT09:IRDR:28` | sem conversão | incidente não admitido |
| `TRT09:IRDR:3` | sem conversão | incidente não admitido |
| `TRT09:IRDR:6` | sem conversão | incidente não admitido |
| `TRT09:IRDR:7` | sem conversão | incidente não admitido |
| `TRT09:IRDR:8` | sem conversão | incidente não admitido |
| `TRT11:IRDR:14` | sem conversão | incidente não admitido |
| `TRT24:IAC:8` | sem conversão | incidente não admitido |

Os cinco exemplos que não podiam ser marcados (`TRT05:IRDR:21`, `TRT03:IRDR:11`, `TRT07:IRDR:8`, `TRT23:IAC:2` e `TJRS:IAC:5`) não foram.

## Lista 3 — Temas do STJ sem tipo

| Regra | Temas | Espécie |
|---|---|---|
| 1, situação de relevância | 1475 a 1478, 1480 a 1487 e 1489 a 1491; novos: 1492 a 1513 | `RESP_RELEVANCIA` |
| 2, afetado a partir de 03/09/2026 | 1479 e 1488 | `RESP_RELEVANCIA` |
| 3, afetado antes dessa data | 1270 | `TEMA_REPETITIVO` |

- As duas linhas repetidas do 1475 viraram `DUPLICIDADE`.
- O 1488 estava como "Relevância reconhecida com reafirmação de jurisprudência" em 30/11/2026 (regra 1). Agora está "Trânsito em Julgado", e por isso entrou pela regra 2.
- Só o 1476 é relevância negada.

## Lista 4 — Itens cancelados (9)

| Enunciado | Itens | O texto guardado ainda traz o item? | Trecho que justifica |
|---|---|---|---|
| `TST:SUMULA:6` | I, II, VI (alínea b) e X | sim | itens I, II, VI, alínea “b”, e item X cancelados |
| `TST:SUMULA:221` | II | não | cancelado o item II |
| `TST:SUMULA:331` | I | sim | item I cancelado |
| `TST:SUMULA:372` | I | sim | item I cancelado |
| `TST:SUMULA:417` | III | não | cancelado o item III |
| `TST:OJ:SDI1:142` | II | não | cancelado o item II |
| `TRT12:SUMULA:59` | IV | sim | Item IV da Súmula nº 59 cancelado |
| `TRT12:SUMULA:108` | I | sim | Item I da Súmula nº 108 cancelado |
| `TRT17:SUMULA:21` | II | não | Cancelado o item II |

- Os nove foram conferidos no documento capturado: o RTF do Livro do TST e o JSON do Pangea.
- **Parênteses do Livro que começam por "item" ou "itens":** são três, nas súmulas 6, 331 e 372. Os três falam de cancelamento.

## Pergunta ao dono

Três registros antigos escapam das regras aprovadas. Não foram marcados, porque o brief fixa as listas e só autoriza ampliá-las com frase trazida por coleta nova. **Os três continuam `vigente`, com tese, e contarão como vinculantes na exportação.**

| Enunciado | O que o texto diz | Por que escapou |
|---|---|---|
| `TRT08:IRDR:11` | "NÃO FOI FIRMADA TESE JURÍDICA PORQUE NÃO FOI ALCANÇADA A MAIORIA DE DOIS TERÇOS…" | a tabela tem "não foi fixada tese", não "não foi firmada tese" |
| `TJDFT:IRDR:5` | "Declarou-se extinto o Incidente de Resolução de Demandas Repetitivas, sem formulação de qualquer tese jurídica…" | nenhum prefixo da tabela |
| `TRT03:IRDR:10` | a observação diz "Item 2 CANCELADO", e o texto ainda traz o item 2 | o item é numerado em algarismo arábico; a regra só aceita romano |

**Pergunta:** posso incluir os dois primeiros na tabela de textos sem tese e aceitar algarismo arábico em item cancelado? Recomendo que sim.

## Observações

- **Sem tese, mas fora do risco.** Outros textos também não são tese, e não contam como vinculantes porque a situação não é `vigente` nem `alterado`. Exemplos: `TRT01:IRDR:30` ("Sem tese - extinto"), `TRT11:IRDR:12` e `13` ("Tese jurídica não fixada…"), `TRT23:IRDR:7` e `8` ("Não foi julgado") e `TRT04:IRDR:35`, `40`, `41` e `42` (só o número do processo).
- **Risco futuro na relevância negada.** A negativa só aparece na situação. Se o STJ trocar a situação do tema 1476 por "Trânsito em Julgado", como fez com o 1488, a tabela o converterá em `vigente`. O histórico guarda a situação antiga, mas a regra atual não a consulta.

## Decisões tomadas sem o dono

1. **Aceitar "da Súmula nº N"** entre o item e "cancelado" (crítica 1).
2. **Evento `LIGACAO`** para o tipo informado depois com o mesmo texto (crítica 2).
3. **Item repetido em duas fontes** fica com o trecho da primeira, na ordem do brief.
4. **Cada prefixo tem um motivo próprio** na tabela, para a exportação explicar o caso.
