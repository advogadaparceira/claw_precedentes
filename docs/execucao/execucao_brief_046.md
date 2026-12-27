# Execução do brief 046 — Verificação do acervo pelas notícias, com a IA local

Data: 2026-12-26 e 2026-12-27. Modo automático (`AGENTS`, seção 7), com aprovação do dono em 2026-12-26.

**O programa está pronto e fica desligado na rodada.** A leitura das notícias pela IA acertou 93,8% dos campos, e o mínimo é 95%. As outras duas medições passaram.

- **Nada foi gravado no banco real.** O que as provas encontraram está nas seções 3 e 4, para conferência humana.
- **Dos 13 temas do STF sem tese:** 11 têm a tese em notícia ou boletim, "a conferir"; 266 e 1507 continuam abertos.
- **Os boletins trouxeram quase tudo**, e são lidos sem IA: 235 das 237 confirmações e 14 das 17 lacunas.

## 1. Acesso a cada site

Testado em 2026-12-26, com a identificação normal do programa e intervalo de 10 a 15 segundos.

| Site | Responde | Como achar notícia recente | Busca por tema | Texto no HTML | Uso |
|---|---|---|---|---|---|
| Conjur | sim | mapa do site, em 281 arquivos | desafio anti-robô (403): não usada, sem nova tentativa | sim | sim |
| Migalhas | sim | `news-sitemap.xml`, 603 notícias de 19 dias | só com JavaScript: não usada | sim | sim |
| TST, notícias | sim | `/rss`, 10 itens | funciona, em HTML; o programa ainda não a usa | sim | sim |
| TJBA, Informativo NUGEPNAC | sim | página com 191 PDFs | não há | PDF com texto | sim, sem IA |
| STJ, notícias | em parte | a lista não traz as notícias no HTML; o feed tem `robots.txt` 403 | — | — | `SEM_COLETA_AUTOMATICA` |
| STF, notícias | não | `robots.txt` responde 403 | — | — | `SEM_COLETA_AUTOMATICA` |

- **Regra de uso do Conjur:** `search=yes, ai-train=no, use=reference`. O uso daqui é referência; está no cadastro da fonte.
- **Sem busca no Conjur e no Migalhas**, a suspeita encontra a notícia pelo título, pelo endereço e pelas palavras-chave das listas.
- **Acessos:** 189 de 200. Conjur 59, Migalhas 52, TST 44, TJBA 28, STJ e STF 6. Nenhum site passou de 60.

## 2. Medições

### 2.1 Acerto da extração (mínimo 95%)

**Não passou: 364 de 388 campos certos, 93,8%.** São 72 páginas, conferidas campo a campo pelo Claude Code, em três amostras. Nenhuma tinha sido usada para ajustar o programa.

| Amostra | Páginas | Campos certos | Acerto |
|---|---|---|---|
| 1 | 23, inéditas | 160 de 171 | 93,6% |
| 2 | 25, do Migalhas | 78 de 83 | 94,0% |
| 3 | 24, do TST, achadas pela busca do site | 126 de 134 | 94,0% |

- **Antes delas**, 39 páginas do Conjur, do Migalhas e do TST serviram para ajustar. Nelas o acerto foi de cerca de 91% para 99%, número que não vale como medição.
- **Os erros das amostras 1 e 2 foram corrigidos** antes da seguinte. A cada amostra apareceram erros de outro tipo, e por isso o resultado não subiu. A terceira era a última; o que ela mostrou não foi corrigido.

**Erros da amostra 3:**

| Página do TST | Erro |
|---|---|
| "TST vai definir tese sobre estabilidade financeira…" (2 erros) | a **questão** a ser julgada foi lida como tese, sem o ponto de interrogação, e o caso como julgado |
| "TST acolhe duas novas propostas de recursos repetitivos" | caso só admitido, lido como julgado |
| "TST fixará jurisprudência em 29 novos temas" | julgamento ainda por fazer, lido como feito |
| "TST define tese jurídica sobre… licitude da terceirização" | tese cortada no item 3 de 5, numa aspa dentro do texto |
| "TST define teses jurídicas sobre honorários advocatícios" | só o primeiro item das teses |
| "Recurso de revista é inválido contra decisão…" | decisão comum lida como IAC |
| "Confira a pauta… segunda-feira (25)" | Tema 2 ligado ao processo que pede a revisão dele |

**Erros das amostras 1 e 2:** decisões comuns lidas como tema (AREsp 1.492.971, RHC 137.368 e AREsp 484.267); data do Diário como data do julgamento; frase de voto e ementa como tese; cinco temas julgados dados como pendentes; ADIn 3.772 e Rcl 17.426 lidas como temas; Tema 967 do STF atribuído ao STJ.

**Acertos:** Temas 220, 227, 228 e 231 do TST com o processo de cada um; Tema 112 do TST com a tese inteira, em três itens e quatro alíneas; Súmula 665 do STJ com tese e data; Tema 1396 como ainda em julgamento.

**O que a IA deixou em branco** não conta como erro pela regra do brief. É muito nas páginas com várias teses: da que traz 13 temas, saíram 4; da que traz 40 teses, nenhuma.

### 2.2 Erros plantados

Numa cópia do banco. Universo: 146 enunciados que têm notícia ou boletim. Mínimo: 12 de 15 lacunas, 10 de 15 erros, até 2 alarmes falsos em 30.

| Sorteio | Lacunas achadas | Erros achados | Alarmes falsos |
|---|---|---|---|
| 46 | 15 de 15 | 15 de 15 | 0 de 30 |
| 1 | 15 de 15 | 15 de 15 | 0 de 30 |
| 2 | 15 de 15 | 15 de 15 | 1 de 30 |
| 3 | 14 de 15 | 13 de 15 | 1 de 30 |
| 4 | 15 de 15 | 15 de 15 | 0 de 30 |
| 5 | 15 de 15 | 14 de 15 | 0 de 30 |
| **Total** | **89 de 90** | **87 de 90** | **2 de 180** |

**Aprovada nos seis sorteios.**

- **Correção no meio da medição:** a primeira versão deu 4 alarmes em 30. O boletim do TJBA tem erros de cópia, e o programa os apontava como erro do banco. Agora ele relê a página oficial: se ela confirma o banco, vale ela (`AGENTS`, regra 9).
- **Erros não percebidos:** número trocado nos Temas 67 e 1158 do STJ, onde o trecho comparado não o continha, e situação trocada no 1158.
- **O alarme falso** é sempre o Tema 100 do STF. O boletim traz outra redação, e o site do STF não pode ser relido.

### 2.3 Análise do acervo pela IA

60 textos: 40 vinculantes sorteados e 20 suspeitos. **2 avisos, 1 certo.**

| Enunciado | Aviso | Conferência |
|---|---|---|
| TRT9, IAC 2 | não é tese | **certo**: "Determinar a observância do divisor salário-hora… e, por conseguinte, excluir, da condenação…" é comando de um caso |
| TRT5, súmula 14 | texto cortado | **errado**: o texto está inteiro e termina com uma anotação do tribunal |

- **Metade certa: passou no limite** da regra ("se menos da metade estiver, não entra"). Com só dois avisos, a prova é fraca. Faz parte do mesmo passo e fica desligada com ele.
- **O que a IA não apontou:** textos com sobras do Pangea do TRT4, como "Imagem do Documento." e "Disponível em: https…" em súmulas dos TRTs 9 e 12. Não é defeito que as três perguntas cubram.
- **Custo:** 48 segundos por texto. Usaria só o tempo que sobra dos 90 minutos de IA, cerca de 110 textos por rodada. Os 2.782 vinculantes levam perto de 25 rodadas.
- Aviso é suspeita, nunca correção. Tem interruptor próprio em `verificacao/analise.py`.

## 3. Os 13 temas do STF e o controle

Feitos numa cópia do banco. **Nenhuma tese foi gravada.** Em 11 temas a tese existe, mas só em notícia ou em boletim. Nenhum acórdão completo foi achado nos sites de notícias.

| Tema | Situação no banco | Tese encontrada em | Resultado |
|---|---|---|---|
| 118, ISS na base do PIS/Cofins | mérito julgado | boletim 19/2026 e Conjur, 21/10/2026 | a conferir |
| 266 | acórdão publicado em 20/08/2010 | nenhuma página | **aberto**: julgamento antigo, fora das listas de notícias; depende do site do STF |
| 843, créditos presumidos de ICMS | mérito julgado | boletim 18/2026 e Conjur, 14/10/2026 | a conferir |
| 936, inscrição de advogado público na OAB | acórdão publicado em 09/07/2026 | boletim 07/2026 e Conjur, 30/04/2026 | a conferir |
| 950, imunidade parlamentar | trânsito em 10/12/2025 | boletim 22/2025 | a conferir |
| 1016, expurgos em depósito judicial | mérito julgado | boletim 18/2026 e Conjur, 14/10/2026 | a conferir: **os dois textos diferem** |
| 1218, reflexos do piso do magistério | mérito julgado | Conjur, 26/11/2026, tese conjunta com o 1324 | a conferir |
| 1308, piso para temporários | acórdão publicado em 17/11/2026 | boletins 07 e 15/2026 e Conjur, 16/04/2026 | a conferir; datas abaixo |
| 1324, piso do magistério | mérito julgado | Conjur, 26/11/2026 | a conferir |
| 1348, ITBI na integralização de capital | mérito julgado | boletim 19/2026 e Conjur | a conferir |
| 1382, despesas do Ministério Público | acórdão publicado em 01/07/2026 | boletim 07/2026 | a conferir |
| 1451, provas com desrespeito à vítima | mérito julgado | Conjur, 18/06/2026 | a conferir |
| 1507 | repercussão geral com reafirmação de jurisprudência | nenhuma página | **aberto**: só o Pangea/BNP fala dele, e sem a tese |
| 1444 (controle) | trânsito em julgado | boletim 04/2026 | **confirma**, texto igual |

**PDFs nos sites de notícias:** um foi aberto, o do Tema 1382, no Migalhas. É o voto do relator nos embargos, e não o acórdão: ficou "a conferir", só na cópia. Cinco PDFs do Conjur não foram abertos, pelo teto de acessos: dois votos, um artigo e um documento de 2017 sobre prerrogativas, ligados ao Tema 936, e um de nome neutro (`Documento_bbdc31f.pdf`), ligado aos Temas 1218 e 1324, que só abrindo se sabe o que é.

**Por que o boletim não basta:** ele não informa o relator, e a tabela da seção 5 exige tribunal, processo, relator e data. O Tema 1016 mostra o risco: o boletim termina o item 3 em "situações consolidadas"; o Conjur segue com "pela coisa julgada ou por acordo celebrado entre as partes até a publicação da ata deste julgamento".

**Tema 1308, as duas datas:** o boletim 15/2026 informa acórdão de mérito publicado em 18/08/2026; a página do STF, lida em 01/12/2026, informa 17/11/2026. Nenhum documento baixado explica a diferença. Fica registrada; só o andamento do processo no STF resolve.

## 4. O que mais a prova encontrou

- **Outras lacunas:** Temas 1493 e 1494 do STF e 1243 do STJ, com tese no boletim; Tema 1462 do STF, julgado, sem tese na página; IRDR 19 e 23 do TJBA, que o banco não tem.
- **Divergências que o site do STF bloqueado não deixa resolver:** Temas 100 e 1234, na redação; 1423 e 1445, na data.
- **237 enunciados confirmados** por boletim ou notícia.
- **12 diferenças só no boletim** (STJ): a página oficial relida confirma o banco.

## 5. Na rodada do dono

- **Nada muda:** o passo aparece, avisa que está desligado e não faz acesso nem usa a IA.
- O relatório de qualidade diz que o passo está desligado, em vez de mostrar zero lacunas.
- O comando `verificar` continua disponível à mão, com o risco de erro medido acima. Ele grava as conferências no banco, nunca texto de notícia como tese.
- Pronto para quando for ligado: teto de 40 acessos por site e 90 minutos de IA; página já lida não é reaberta; lacuna fecha sozinha quando a tese entra no banco; com o Ollama fechado, o passo é pulado com aviso.

## 6. Pergunta ao dono

O que fazer com a verificação:

- **(a)** ligar só os boletins de tribunais, que são lidos sem IA, depois de medir o acerto deles em separado; as notícias continuam desligadas. **Recomendado:** eles deram 235 das 237 confirmações e 14 das 17 lacunas.
- **(b)** novo brief para corrigir a leitura das notícias e medir de novo.
- **(c)** deixar tudo desligado.

## Aceite

| # | Item | Resultado |
|---|---|---|
| 1 | Gate com os oito testes pedidos | `GATE VERDE` |
| 2 | Tabela de acesso | seção 1 |
| 3 | Três medições, com exemplos | seção 2: a extração não passou; as outras duas passaram |
| 4 | 13 temas, um a um | seção 3 |
| 5 | Nada antigo mudou; nenhuma notícia guardada inteira | banco real igual ao de antes, linha por linha, nas 10 tabelas; na cópia, só linhas novas, e das notícias ficaram campos e endereço |
| 6 | Segunda execução numa cópia | nenhuma linha nova além do registro da execução (2 linhas) |
| 7 | Vinculantes | 2.782, sem mudança: nenhuma tese gravada |
| 8 | `exportar canonico --se-mudou` e `qualidade` | "sem mudança desde canonico_20261226-235733.jsonl"; relatório de qualidade gerado, 3 pontos de atenção, nenhum deste brief. Ele foi gerado duas vezes, a segunda para conferir o aviso de passo desligado |

## Decisões tomadas sem o dono

1. **Boletim sem relator fica "a conferir"**, pela leitura estrita da tabela da seção 5, embora a ordem de fechamento o admita como fonte.
2. **Três amostras na medição da extração**, em vez de uma de 40 páginas: cada uma serviu para corrigir o programa e exigiu outra inédita. Parei na terceira.
3. **Boletim lido por formato fixo, sem IA**: é mais barato, e o texto sai igual ao do PDF.
4. **Página oficial relida prevalece** sobre o boletim na contagem de divergências.
5. **Nenhuma gravação no banco real.** Com a leitura reprovada, as conferências ficariam no histórico permanente com erro conhecido. Os 13 temas foram conferidos na cópia.
6. **Arquivo fora da lista do brief:** `tests/test_agendamento.py`, pelo passo novo da rodada. `exportacao.py` não precisou mudar.

## Limites conhecidos

- O banco não tem o número do processo dos temas do STJ. A conferência deles usa tribunal, número e texto.
- Notícia que não cita o número do tema dá `NÃO SERVE`, mesmo com o processo; é comum no TST.
- `portal.stf.jus.br` não é relido enquanto responder 403.
