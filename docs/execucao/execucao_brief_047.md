# Execução do brief 047 — Boletins na rodada, notícias, duas fontes, IRDR sem tese e tipo de ato do STJ

Data: 2026-12-27. Modo automático (`AGENTS`, seção 7), com aprovação do dono em 2026-12-27.

**O número de precedentes que contam como vinculantes não mudou: 2.635.** Nenhuma tese nova foi gravada, porque nenhum tema tem hoje duas fontes com o mesmo texto.

| Parte | Resultado | Na rodada |
|---|---|---|
| Boletim do TJBA | 99,4% dos campos certos (mínimo 98%) | **ligado** |
| Boletim do TRT3, segunda fonte | 99,4% dos campos certos | **ligado** |
| Notícias | 5 de 12 teses iguais às oficiais (mínimo 95%) | **desligadas** |
| Análise do acervo pela IA | — | desligada, como o brief manda |
| Tese por duas fontes | regra pronta e testada; nenhuma tese gravada | ligada, com os dois boletins |
| IRDR sem tese | 609 enunciados novos | ligado, na coleta do Pangea/BNP |

Nada pede decisão do dono.

## 1. Boletins

### Leitura

| Boletim | Amostra | Campos | Erros | Acerto |
|---|---|---|---|---|
| TJBA, 2025 (n. 7, 12, 16 e 18) | 60 temas sorteados de boletins nunca abertos antes | 360 | 2 | 99,4% |
| TJBA, 2026 (n. 2, 5, 6 e 8) | 30 temas | 180 | 0 | 100% |
| TRT3, n. 63 a 68 | 30 temas de seis edições nunca abertas antes | 180 | 1 | 99,4% |

**Ressalvas:**

- Os boletins de 2026 do TJBA já tinham servido para ajustar o leitor no brief 046. O resultado que vale é o de 2025.
- O TRT3 foi **reprovado na primeira medição**, com cerca de 86% (edições 76 a 85). O leitor foi corrigido, ajustado de novo com as edições 69 a 75 e só então medido nas edições 63 a 68.
- O leitor do TRT3 prefere deixar um tema de fora a adivinhar um campo. Nas seis edições medidas, leu 32 blocos de tema; várias outras menções a temas, sem processo ou sem andamento no formato conhecido, ficaram de fora. A medição só vale para os temas lidos.

**Exemplos de erro:**

- Tema 1366 do STF, no TJBA: data da publicação no lugar da data do trânsito. Corrigido depois da medição.
- IRDR 23 do TJBA: data de outro andamento.
- Tema 26 do TST, no TRT3: lido só o primeiro dos dois processos.

### Fidelidade ao tribunal, só como informação

Teses do boletim comparadas com as do banco:

| Boletim | Comparáveis | Iguais na leitura |
|---|---|---|
| TJBA | 130 | 120 (92,3%) |
| TRT3, n. 63 a 68 | 15 | 14 |
| TRT3, n. 69 a 87 | 89 | 80 (89,9%) |

O boletim erra ao transcrever: "relacione" por "relationem" (Tema 1306 do STJ), "oneroso" por "gravoso" (Tema 1325 do STJ), texto de outro assunto (Tema 1367 do STF). Por isso um boletim sozinho nunca grava tese.

## 2. Notícias

Foram usadas as 88 páginas já lidas pela IA no brief 046, com as regras de hoje. Não houve acesso novo nem uso da IA.

- **Só 12 temas, e não 20,** têm tese no banco e notícia que cita o número e o processo e transcreve a tese.
- **5 dos 12 têm a mesma tese na leitura:** 843 do STF, 1285 do STJ, e 46, 112 e 115 do TST.
- **Os outros sete têm palavras trocadas:** 118, 936, 1016, 1218, 1308 e 1324 do STF, e 1432 do STJ. Exemplos: "artigo" por "art.", "produção" por "realização", falta de "jurídica".
- **Os 8 temas que faltam não mudariam o resultado:** se todos acertassem, seriam 13 de 20, ou 65%.

As notícias só rodam com a opção `--noticias`, para teste. O comando comum não abre jornal e não precisa do Ollama.

## 3. Os 16 temas da regra das duas fontes

| Tema | Resultado |
|---|---|
| STF 118, 843, 1016, 1218, 1324 e 1451 | já têm tese, da planilha do STF; não contam como vinculantes até a publicação do acórdão |
| STF 936, 1308 e 1382 | já têm tese, da planilha do STF; contam como vinculantes |
| STF 1348 | não gravado: tese só no boletim do TJBA n. 19/2026, e o tribunal ainda não publicou o acórdão |
| STF 950 | não gravado: tese só no boletim do TJBA n. 22/2025, cujo PDF troca letras por sinais |
| STF 266 e 1507 | não gravados: nenhuma página lida traz a tese |
| STF 1493 e 1494 | não gravados: o STF ainda não registra o julgamento |
| STJ 1243 | não gravado: tese só no boletim do TJBA n. 19/2026 |

- **Tema 1016:** os dois boletins trazem o texto da planilha do STF. A diferença que havia estava no Conjur.
- **Os quatro com tese em uma só fonte** (1348, 1493, 1494 e 1243) aparecem no relatório de qualidade, com o link. Não é tarefa do dono. O 950 não aparece: o boletim dele não está entre os doze lidos nesta execução, e foi visto na prova em cópia.

## 4. IRDR sem tese

O mapa do brief 045 tem 612: são **609 enunciados** e 3 registros de teste do próprio serviço (IRDR 10, 11 e 12 do TJPE), não gravados.

| Tribunal | IRDR | Tribunal | IRDR | Tribunal | IRDR |
|---|---|---|---|---|---|
| TJES | 113 | TRT22 | 25 | TJPE | 8 (+3 de teste) |
| TRF1 | 105 | TRT13 | 20 | TJRN | 7 |
| TJBA | 86 | TJSE | 19 | TRF2 | 7 |
| TJGO | 54 | TJMT | 17 | TRT16 | 6 |
| TJSC | 42 | TJPA | 16 | STM | 2 |
| TRF3 | 36 | TJMA | 11 | | |
| TJAP | 26 | TJCE | 9 | | |

- **502 têm a questão;** 107 ficaram sem texto, por questão ausente, cortada, repetida em outro número ou com caracteres estragados.
- **Nenhum tem tese e nenhum conta como vinculante.** A tese que o serviço traz não foi guardada em campo nenhum da exportação.
- **O rótulo avisa:** por exemplo, "Transitado em julgado; tese não coletada, consultar o tribunal", em 184 deles.

## 5. Tipo de ato do STJ

- **PUIL:** 27 saem para o `pandora_96` como `tese`, sem nível.
- **Fora da exportação para o `pandora_96`:** 830 controvérsias e 11 SIRDR, com o motivo no manifesto. Continuam na canônica.

## 6. Execução real

Uma coleta dos 19 tribunais no Pangea/BNP e uma conferência dos 12 boletins mais novos de cada tribunal.

| Conferência | Resultado |
|---|---|
| Enunciados confirmados | 174 |
| Divergências a olhar | 2 |
| Diferenças só no boletim, com o site oficial relido | 15 |
| Linhas antigas do banco | intactas em todas as tabelas, por impressão digital |
| Textos oficiais trocados | nenhum |
| Segunda execução, em cópia | nada gravado |

**As duas divergências:**

- **Tema 100 do STF:** o boletim do TJBA traz redação diferente. O site do STF recusa o acesso, e a página não foi relida. Vale o texto do banco.
- **IRDR 47 do TRT3:** o banco, pelo Pangea do TRT4, diz 11/06/2024. O boletim do próprio TRT3 diz admitido em 21/05/2026 e acórdão publicado em 11/06/2026. Parece erro de ano no Pangea. O banco não foi alterado.

**Acessos:** cerca de 130, de 150 permitidos: TRT3 50, Pangea/BNP 42 na coleta, TJBA 28 e outros 10. Nenhum site passou de 60, e nenhum bloqueou.

**Entrega:** `canonico_20261228-002619.jsonl`, com 11.982 enunciados. A exportação para o `pandora_96` foi testada em pasta temporária: 10.959 arquivos.

## 7. Decisões tomadas sem o dono

- **Acessos ao TRT3 além de cinco:** o brief dá até 5 para testar acesso e formato. O formato serviu dentro disso; os demais foram da medição e da execução, dentro do teto de 60 por site.
- **TJSC não usado:** o brief manda parar na primeira fonte que servir. Antes da aprovação do TRT3, houve 3 acessos ao TJSC, em endereços que não existem.
- **"Julgado" para a busca em notícias** exige acórdão publicado ou trânsito, como na seção 2 do brief. Por isso o Tema 1348 não entraria nela.
- **Tese copiada não cai** quando a fonte oficial volta a mostrar só a questão; cai quando a oficial traz a tese.
- **Pangea do TRT4 deixou de ser relido** nas divergências: só responde a consulta por formulário, e a releitura dava erro 405.
- **IRDR do STM** entrou na tabela de efeito, como os demais IRDR.
- **Arquivos fora da lista do escopo:** `registro.py`, `efeito.py`, `leitura.py`, `verificacao/boletim_trt3.py` e `verificacao/duas_fontes.py`, com os testes.

## 8. Observações

- **1.076 textos aguardam classificação** na próxima rodada do dono, 502 deles dos IRDR novos.
- **Temas 266, 950 e 1507 do STF** saem com o rótulo "Vigente" embora o banco só tenha a questão, e `motivo_sem_tese` vai vazio. Quem lê só o rótulo pode achar que há tese. `texto_tipo` (`QUESTAO`) e `conta_como_vinculante` (falso) estão certos. Já era assim antes deste brief e não foi alterado; vale corrigir num próximo.
- **O relatório do brief 048 foi corrigido** no ponto dos IRDR 7, 10 e 16 do TRT1.
