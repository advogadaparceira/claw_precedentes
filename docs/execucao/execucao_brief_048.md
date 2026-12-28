# Execução do brief 048 — Planilha oficial do STF, trânsito em julgado e teses contrariadas

Data: 2026-12-27. Modo automático (`AGENTS`, seção 7), com aprovação do dono em 2026-12-27.

**Os precedentes que contam como vinculantes passaram de 2.782 para 2.635.** Saíram 160 e entraram 13, todos listados na seção 3.

- **Os 10 temas do STF sem tese agora têm tese.** Três já contam como vinculantes: 936, 1308 e 1382. Os outros sete aguardam a publicação do acórdão.
- **Nenhuma linha antiga do banco mudou**, conferido por impressão digital de cada tabela.
- **Para o dono decidir:** oito pares do STJ e do STF que também parecem contrários (seção 5).
- **Para avisar:** o `pet_sint` ainda não usa o campo que diz se o precedente vincula (seção 7).

## 1. Planilha do STF

Comando novo: `coletar stf-planilha-rg [--arquivo <xlsx>]`. Sem `--arquivo`, lê o mais novo de `dados/entrada/stf/`. Na rodada, sem arquivo novo, o passo é pulado e não conta como falha.

| Conferência | Resultado |
|---|---|
| Temas lidos | 1.511, até o 1511, que é novo |
| Teses iguais às do banco | 1.306 (30 delas só com quebra de linha diferente) |
| Teses com palavras coladas no banco, agora separadas | 5: temas 35, 356, 895, 1010 e 1321 |
| Teses cortadas pela planilha, não usadas | 6: temas 533, 966, 976, 987, 1031 e 1234; o banco já tem o texto inteiro |
| Teses lidas de dentro da decisão | 10: temas 118, 843, 936, 1016, 1218, 1308, 1310, 1324, 1382 e 1451 |
| Mudanças de situação | 129 |
| Suspensão nacional | 63 temas: 22 vigentes (14 em temas com mérito pendente) e 41 canceladas |

- **Tema 1016:** o texto termina em "situações consolidadas", como o brief pede.
- **Tema 63:** mantido como estava, com o aviso "fontes do STF divergentes".
- **Temas 155, 309, 533, 858, 1071 e 1412:** mantidos, com o aviso "publicação do acórdão a conferir".
- **Tema 38:** sai como "Cancelado".
- **140 temas pendentes** saem como "Repercussão geral reconhecida, mérito pendente".
- **Origem:** o próprio arquivo registra que foi baixado de `transparencia.stf.jus.br`, na página do painel de repercussão geral. É esse o endereço guardado. O programa não acessou o site.

## 2. Trânsito em julgado no segundo grau

IRDR e IAC de TJ, TRF e TRT só contam se a fonte informa o trânsito do próprio incidente. O número passou de 514 para 371; o brief previa cerca de 367.

| Diferença | Casos |
|---|---|
| 153 saídas, e não 154 | 151 por falta de trânsito e 2 por não terem tese (`TRT09:IAC:2` e `TJRJ:IAC:8`) |
| 10 entradas, e não 7 | frases de trânsito que a tabela não reconhecia (seção 3) |

- **"Tese firmada e arquivado definitivamente" não é trânsito.** São 5 no TRF6: IAC 1, 2 e 4 e os IRDR 10032010820224060000 e 10355391020214010000.
- **Data em campo próprio vale como informação da fonte:** `TRT05` IRDR 14, 18, 21 e 24 contam por ela. Os IRDR 7 e 19 trazem "pendente" e não contam.
- **`TRT01:IRDR:10`** passou de "Situação não confirmada" para "Julgado, sem trânsito em julgado". Os IRDR 7 e 16 do mesmo tribunal ("Admitido - Transitado em julgado em …") são ambíguos e seguem como "Afetado: julgamento pendente". (Corrigido em 2026-12-27: a versão anterior dizia "sem conversão".)
- **`efeito_concedido.json` está vazio**, à espera da primeira decisão que dê força vinculante antes do trânsito.

## 3. Vinculantes: o que entrou e o que saiu

**Entraram 13:**

- **STF, 3:** temas 936, 1308 e 1382, com a tese lida da planilha.
- **Segundo grau, 10:** `TJPB:IRDR:10`, `TRT01:IRDR:25`, `TRT07:IRDR:6`, `TRT11:IRDR:1`, `TRT11:IRDR:2`, `TRT11:IRDR:11`, `TRT24:IAC:2`, `TRT24:IRDR:4`, `TRT24:IRDR:5` e `TRT24:IRDR:6`.

**Saíram 160:**

- **Contrariados pelo STF, 7:** repetitivos 110, 117, 369, 634, 652, 982 e 999 do STJ.
- **Sem tese no texto, 2:** `TRT09:IAC:2` e `TJRJ:IAC:8`.
- **Sem trânsito em julgado, 151:**
  - TJAM: IRDR 8
  - TJAP: IAC 2
  - TJCE: IAC 5
  - TJDFT: IRDR 17, IRDR 21, IRDR 9
  - TJMA: IAC 3
  - TJPA: IAC 5
  - TJPE: IAC 7
  - TJPR: IRDR 10, IRDR 18, IRDR 33, IRDR 43, IRDR 44, IRDR 45, IRDR 48, IRDR 49, IRDR 51, IRDR 54, IRDR 55
  - TJRJ: IAC 11, IRDR 16, IRDR 18, IRDR 21, IRDR 27, IRDR 30, IRDR 31, IRDR 32, IRDR 33, IRDR 37, IRDR 39, IRDR 42, IRDR 44, IRDR 45, IRDR 46, IRDR 48, IRDR 49, IRDR 50, IRDR 51, IRDR 52, IRDR 54, IRDR 55
  - TJRS: IAC 4, IRDR 11, IRDR 13, IRDR 15, IRDR 16, IRDR 18, IRDR 22, IRDR 25, IRDR 28, IRDR 31, IRDR 32, IRDR 36, IRDR 37
  - TJSC: IAC 25, IAC 33, IAC 34, IAC 35, IAC 37
  - TJSP: IAC 3, IAC 4, IRDR 11, IRDR 17, IRDR 18, IRDR 19, IRDR 21, IRDR 33, IRDR 38, IRDR 45, IRDR 49, IRDR 52, IRDR 54, IRDR 55, IRDR 57, IRDR 58, IRDR 59
  - TRF4: IAC 11, IAC 12, IAC 7, IRDR 18, IRDR 23, IRDR 26, IRDR 31, IRDR 33, IRDR 36, IRDR 37
  - TRF5: IAC 1
  - TRF6: IAC 1, IAC 2, IAC 4, IRDR 10032010820224060000, IRDR 10355391020214010000
  - TRT02: IAC 4, IRDR 1
  - TRT03: IRDR 29, IRDR 42, IRDR 45, IRDR 46
  - TRT04: IAC 4, IRDR 20, IRDR 22, IRDR 27, IRDR 36
  - TRT05: IRDR 19, IRDR 7
  - TRT06: IRDR 10, IRDR 11, IRDR 9
  - TRT07: IAC 6, IAC 8
  - TRT08: IRDR 16, IRDR 17, IRDR 2, IRDR 3
  - TRT09: IAC 16, IAC 9, IRDR 11, IRDR 18, IRDR 19, IRDR 21
  - TRT12: IRDR 24, IRDR 26, IRDR 32, IRDR 34
  - TRT13: IAC 10, IAC 11, IAC 13, IAC 15
  - TRT15: IRDR 21, IRDR 28
  - TRT18: IAC 2, IRDR 25, IRDR 26, IRDR 44, IRDR 48
  - TRT19: IAC 2, IAC 3
  - TRT20: IRDR 5
  - TRT22: IAC 1
  - TRT23: IAC 1, IAC 2, IAC 3, IAC 4
  - TRT24: IAC 3, IAC 4, IAC 6, IRDR 11, IRDR 12, IRDR 13, IRDR 7

## 4. Os sete pares contrariados pelo STF

Textos inteiros, como estão no banco. As sete contradições se confirmaram na leitura.

| STJ × STF | Tese do STJ | Tese do STF | Conclusão |
|---|---|---|---|
| 110 × 608 | Não estão prescritas as parcelas anteriores aos trinta anos que antecederam a propositura da ação. | O prazo prescricional aplicável à cobrança de valores não depositados no Fundo de Garantia por Tempo de Serviço (FGTS) é quinquenal, nos termos do art. 7º, XXIX, da Constituição Federal. | **Contrário:** trinta anos contra cinco anos para o FGTS; efeitos só para a frente, a partir de 13/11/2014 |
| 117 × 116 | O art. 29-C da Lei 8.036/90, introduzido pela Medida Provisória 2.164-40/2001 (dispensando a condenação em honorários em demandas sobre FGTS), é norma especial em relação aos arts. 20 e 21 do CPC e somente se aplica às ações ajuizadas após a sua vigência, que se deu em 27.07.2001. | É inconstitucional o art. 29-C da Lei 8.036/1990, introduzido pelo art. 9º da MP 2.164-41/2001, que veda a condenação em honorários advocatícios nas ações entre o FGTS e os titulares de contas vinculadas, bem como naquelas em que figuram os respectivos representantes ou substitutos processuais. | **Contrário:** o STJ aplica o art. 29-C; o STF o declarou inconstitucional |
| 369 × 1016 | A correção monetária dos depósitos judiciais deve incluir os expurgos inflacionários. | 1. O depósito judicial é figura processual de direito público, e a relação entre o depositante e a instituição depositária tem natureza estatutária, e não contratual. Dessa natureza estatutária decorre que não há direito adquirido a determinado índice ou padrão monetário e que não se estendem aos depósitos judiciais os critérios de correção reconhecidos às cadernetas de poupança em razão da natureza contratual destas. 2. A correção monetária dos depósitos judiciais é a prevista na legislação de regência vigente ao longo da custódia. Reconhecida a constitucionalidade dos planos econômicos na ADPF 165, e inexistindo direito constitucional à recomposição integral da inflação, é indevida a inclusão dos expurgos inflacionários na correção dos depósitos judiciais, e não cabe ao Poder Judiciário substituir o índice legal por outro que considere mais representativo da inflação do período. 3. Reafirma-se o contido no tema 881 da repercussão geral e o assentado na Questão de Ordem na AR 2.876, preservados os valores já levantados e as situações consolidadas | **Contrário:** expurgos devidos contra expurgos indevidos; ficam preservados os valores já levantados |
| 634 × 118 | O valor suportado pelo beneficiário do serviço, nele incluindo a quantia referente ao ISSQN, compõe o conceito de receita ou faturamento para fins de adequação à hipótese de incidência do PIS e da COFINS. | O valor correspondente ao ISS não integra a base de cálculo das contribuições sociais referentes ao PIS e à COFINS, pelo fato de o ISS qualificar-se como simples ingresso financeiro que meramente transita, sem qualquer caráter de definitividade, pelo patrimônio e pela contabilidade do contribuinte, sob pena de transgressão ao art. 195, I, ‘b’, da Constituição da República (na redação dada pela EC nº 20/98) | **Contrário:** ISS dentro contra ISS fora da base do PIS e da Cofins; acórdão do STF ainda não publicado |
| 652 × 941 | Para o reconhecimento da prática de falta disciplinar, no âmbito da execução penal, é imprescindível a instauração de procedimento administrativo pelo diretor do estabelecimento prisional, assegurado o direito de defesa, a ser realizado por advogado constituído ou defensor público nomeado. | A oitiva do condenado pelo Juízo da Execução Penal, em audiência de justificação realizada na presença do defensor e do Ministério Público, afasta a necessidade de prévio Procedimento Administrativo Disciplinar (PAD), assim como supre eventual ausência ou insuficiência de defesa técnica no PAD instaurado para apurar a prática de falta grave durante o cumprimento da pena. | **Contrário:** PAD imprescindível contra PAD dispensável com a audiência de justificação |
| 982 × 1095 | Comprovadas a invalidez e a necessidade de assistência permanente de terceiro, é devido o acréscimo de 25% (vinte e cinco por cento), previsto no art. 45 da Lei n. 8.213/91, a todos os aposentados pelo RGPS, independentemente da modalidade de aposentadoria. | No âmbito do Regime Geral de Previdência Social (RGPS), somente lei pode criar ou ampliar benefícios e vantagens previdenciárias, não havendo, por ora, previsão de extensão do auxílio da grande invalidez a todas às espécies de aposentadoria. | **Contrário:** acréscimo de 25% para toda aposentadoria contra só com previsão em lei |
| 999 × 1102 | Aplica-se a regra definitiva prevista no art. 29, I e II da Lei 8.213/1991, na apuração do salário de benefício, quando mais favorável do que a regra de transição contida no art. 3o. da Lei 9.876/1999, aos Segurado que ingressaram no Regime Geral da Previdência Social até o dia anterior à publicação da Lei 9.876/1999. | 1. A declaração de constitucionalidade do art. 3º da Lei n. 9.876/1999 impõe que o dispositivo legal seja observado de forma cogente pelos demais órgãos do Poder Judiciário e pela Administração Pública, em sua interpretação textual, que não permite exceção. O segurado do INSS que se enquadre no dispositivo não pode optar pela regra definitiva prevista no art. 29, I e II, da Lei n. 8.213/1991, independentemente de lhe ser mais favorável. 2. Ficam modulados os efeitos dessa decisão para determinar: a) a irrepetibilidade dos valores percebidos pelos segurados em virtude de decisões judiciais, definitivas ou provisórias, prolatadas até 5/4/24, data da publicação da ata de julgamento do mérito das ADI nºs 2.110/DF e 2.111/DF; b) excepcionalmente, no presente caso, a impossibilidade de se cobrarem valores a título de honorários sucumbenciais, custas e perícias contábeis dos autores que buscavam, por meio de ações judiciais pendentes de conclusão até a referida data, a revisão da vida toda. Ficam mantidas as eventuais repetições realizadas quanto aos valores a que se refere o item a) e os eventuais pagamentos quanto aos valores a que se refere o item b) efetuados. | **Contrário:** regra definitiva quando mais favorável contra regra de transição obrigatória; tese atual do STF, dos embargos de declaração; valores recebidos até 5/4/2024 não se devolvem |

Se o STJ trocar o texto de um deles, a marca cai e o relatório de qualidade pede nova conferência.

## 5. Outros pares que parecem contrários, para o dono

Lidos os 101 pares em que o STJ informa um tema do STF já julgado. **Nada mudou nestes**: continuam contando como vinculantes, com o aviso "há tema do STF sobre a mesma questão". "[…]" marca trecho cortado só nesta tabela.

| STJ × STF | Assunto | Tese do STJ | Tese do STF |
|---|---|---|---|
| 4 × 435 | juros do art. 1º-F nas ações anteriores | O art. 1º-F, da Lei 9.494/97, que fixa os juros moratórios nas ações ajuizadas contra a Fazenda Pública no patamar de 6%, é de ser aplicado tão somente às demandas ajuizadas após a sua entrada em vigor. | É compatível com a Constituição a aplicabilidade imediata do art. 1º-F da Lei 9.494/97, com alteração pela Medida Provisória nº 2.180-35/2001, ainda que em relação às ações ajuizadas antes de sua entrada em vigor. |
| 18 × 165 | lei nova do auxílio-acidente em benefício anterior | A majoração do auxílio-acidente, estabelecida pela Lei 9.032/95 (lei nova mais benéfica), que alterou o § 1º, do art. 86, da Lei n.º 8.213/91, deve ser aplicada imediatamente, atingindo todos os segurados que estiverem na mesma situação, seja referente aos casos pendentes de concessão ou aos benefícios já concedidos. | A revisão de pensão por morte e demais benefícios, constituídos antes da entrada em vigor da Lei 9.032/1995, não pode ser realizada com base em novo coeficiente de cálculo estabelecido no referido diploma legal. |
| 303 × 284 | Plano Collor I | Quanto ao Plano Collor I (março/1990), é de 84,32% fixado com base no índice de Preços ao Consumidor (IPC), conforme disposto nos arts. 10 e 17, III, da Lei 7.730/89, o índice a ser aplicado no mês de março de 1990 aos ativos financeiros retidos até o momento do respectivo aniversário da conta; ressalva-se, contudo, que devem ser atualizados pelo BTN Fiscal os valores excedentes ao limite estabelecido em NCz$ […] | 1. Considerando que o STF declarou a constitucionalidade do Plano Collor I na ADPF 165, o direito a diferenças de correção monetária de depósitos em cadernetas de poupança, por alegados expurgos inflacionários decorrentes de referido plano, dependerá de adesão ao acordo coletivo e seus aditamentos, homologados no âmbito da ADPF 165, no prazo de 24 meses da publicação da ata de julgamento da referida ação. 2. Com o […] |
| 304 × 285 | Plano Collor II | Quanto ao Plano Collor II, é de 20,21%* o índice de correção monetária a ser aplicado no mês de março de 1991, nas hipóteses em que já iniciado o período mensal aquisitivo da caderneta de poupança quando do advento do Plano, pois o poupador adquiriu o direito de ter o valor aplicado remunerado de acordo com o disposto na Lei n. 8.088/90, não podendo ser aplicado o novo critério de remuneração previsto na Medida […] | 1. Considerando que o STF declarou a constitucionalidade do Plano Collor II na ADPF 165, o direito a diferenças de correção monetária de depósitos em cadernetas de poupança, não bloqueados pelo Banco Central do Brasil, por alegados expurgos inflacionários decorrentes de referido plano, dependerá de adesão ao acordo coletivo e seus aditamentos, homologados no âmbito da ADPF 165, no prazo de 24 meses da publicação da […] |
| 313 × 69 | ICMS na base do PIS e da Cofins (item ii) | i) O artigo 3º, § 2º, III, da Lei n.º 9718/98 não teve eficácia jurídica, de modo que integram o faturamento e também o conceito maior de receita bruta, base de cálculo das contribuições ao PIS/PASEP e COFINS, os valores que, computados como receita, tenham sido transferidos para outra pessoa jurídica;ii) O valor do ICMS, destacado na nota, devido e recolhido pela empresa compõe seu faturamento, submetendo-se à […] | O ICMS não compõe a base de cálculo para a incidência do PIS e da COFINS. |
| 340 × 881 | coisa julgada em matéria tributária | Não é possível a cobrança da Contribuição Social sobre o Lucro (CSLL) do contribuinte que tem a seu favor decisão judicial transitada em julgado declarando a inconstitucionalidade formal e material da exação conforme concebida pela Lei 7.689/88, assim como a inexistência de relação jurídica material a seu recolhimento. O fato de o Supremo Tribunal Federal posteriormente manifestar-se em sentido oposto à decisão […] | 1. As decisões do STF em controle incidental de constitucionalidade, anteriores à instituição do regime de repercussão geral, não impactam automaticamente a coisa julgada que se tenha formado, mesmo nas relações jurídicas tributárias de trato sucessivo. 2. Já as decisões proferidas em ação direta ou em sede de repercussão geral interrompem automaticamente os efeitos temporais das decisões transitadas em julgado nas […] |
| 491 × 810 | índice de correção contra a Fazenda (parte) | Os valores resultantes de condenações proferidas contra a Fazenda Pública após a entrada em vigor da Lei 11.960/09 devem observar os critérios de atualização (correção monetária e juros) nela disciplinados, enquanto vigorarem. Por outro lado, no período anterior, tais acessórios deverão seguir os parâmetros definidos pela legislação então vigente. | 1) O art. 1º-F da Lei nº 9.494/97, com a redação dada pela Lei nº 11.960/09, na parte em que disciplina os juros moratórios aplicáveis a condenações da Fazenda Pública, é inconstitucional ao incidir sobre débitos oriundos de relação jurídico-tributária, aos quais devem ser aplicados os mesmos juros de mora pelos quais a Fazenda Pública remunera seu crédito tributário, em respeito ao princípio constitucional da […] |
| 492 × 810 | índice de correção contra a Fazenda (parte) | Os valores resultantes de condenações proferidas contra a Fazenda Pública após a entrada em vigor da Lei 11.960/09 devem observar os critérios de atualização (correção monetária e juros) nela disciplinados, enquanto vigorarem. Por outro lado, no período anterior, tais acessórios deverão seguir os parâmetros definidos pela legislação então vigente. | 1) O art. 1º-F da Lei nº 9.494/97, com a redação dada pela Lei nº 11.960/09, na parte em que disciplina os juros moratórios aplicáveis a condenações da Fazenda Pública, é inconstitucional ao incidir sobre débitos oriundos de relação jurídico-tributária, aos quais devem ser aplicados os mesmos juros de mora pelos quais a Fazenda Pública remunera seu crédito tributário, em respeito ao princípio constitucional da […] |

**Duvidosos ou só em parte:** 106 × 6 (requisitos para medicamentos), 504 × 962 (Selic, objetos diferentes), 529 × 395 (quintos), 882 × 492 (associação de moradores depois da Lei 13.465/2017), 948 × 82 e 1020 × 308.

Os demais tratam de assunto compatível ou diverso.

## 6. Casos conferidos pelo dono

- **`TJAM:IRDR:7`:** tese 4 marcada como excluída, com o motivo publicado. As teses 1, 2, 3 e 5 ficam, mas o incidente **não conta como vinculante**, porque a fonte não informa o trânsito.
- **`TRT09:IRDR:20`:** ligado à Tese 6, que sai como "Superado", e à Súmula 59, que sai como "Cancelado". O texto é igual ao do PDF oficial do TRT9, lido com um único acesso (resposta 200) depois do `robots.txt`.
- **Ligações gravadas:** 324, sendo 323 do STJ e 1 do TRT9.

## 7. Contrato 1.2 e quem lê o arquivo

Quatro campos novos: `suspensao_nacional`, `prevalece`, `temas_relacionados` e `motivo_nao_vinculante`. Está em `docs/contrato_exportacao_v1_2.md`.

- **`trf6`:** nenhum código dele lê a exportação; só documentos citam o projeto.
- **`pet_sint`:** `scripts/conferir_normas.py` não confere a versão do contrato, então não quebra. **Mas ele só olha `situacao.convertida`**, que não reflete o trânsito nem a tese contrariada. O repetitivo 999 do STJ, por exemplo, ainda sairia como confirmado. Ele precisa passar a olhar `conta_como_vinculante`. Nada foi alterado lá.

## 8. Provas

| Prova | Resultado |
|---|---|
| Gate, rodado pelo script de fechamento | verde, 824 testes |
| Linhas antigas do banco | intactas nas 10 tabelas |
| Segunda leitura do mesmo arquivo, no banco real | "planilha já lida, nada a gravar" |
| Releitura forçada, numa cópia do banco | só a captura é nova; 0 enunciados, 0 versões, 0 eventos |
| `exportar canonico --se-mudou`, uma vez | `canonico_20261227-234901.jsonl`, 11.373 enunciados |
| `qualidade`, uma vez | `qualidade_20261227-234901.md` |

## Decisões tomadas sem o dono

1. **Tema 1511 criado**, só com a questão: está na planilha e não estava no banco.
2. **Situação só muda quando o significado muda.** Diferença de redação entre a página e a planilha não gera evento.
3. **A tese da planilha não é desfeita** quando outra fonte traz só a questão ou o mesmo texto com palavras coladas.
4. **Data de trânsito em campo próprio da fonte vale** tanto quanto a frase na situação.
5. **Julgados do segundo grau que saíam como "Situação não confirmada"** agora saem como julgados, por frases acrescentadas à tabela de conversão. "Recurso de Revista provido para afastar tese firmada…", do TRT7, ficou sem conversão.
6. **Arquivos fora do escopo do brief, alterados só no necessário:** `coleta/captura.py`, `fontes/pangea_bnp.py`, `fontes/stj_precedentes_qualificados.py` e `verificacao/comparacao.py`. Novos: `ligacoes.py`, com o comando `ligar-temas`, e `ligacoes_conferidas.json`. `config.py` não precisou mudar.

## Pendências

- Oito pares da seção 5, para o dono.
- Ajuste no `pet_sint`, para usar `conta_como_vinculante`.
- Sete temas do STF com tese, à espera da publicação do acórdão: 118, 843, 1016, 1218, 1310, 1324 e 1451. Mudam quando o dono puser uma planilha nova na pasta.
