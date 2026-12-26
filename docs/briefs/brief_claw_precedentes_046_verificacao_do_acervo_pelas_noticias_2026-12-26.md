# Brief 046 — Verificação do acervo pelas notícias, com a IA local

**Projeto:** `claw_precedentes` · **Data:** 2026-12-26 · **Depende de:** brief 045
**Substitui:** brief 033 (sinais de terceiros)
**Situação na fila:** `aguardando: aprovação do dono`

## Objetivo

Usar notícias jurídicas e boletins de tribunais para achar lacunas e erros no que foi coletado dos sites oficiais, e fechar cada lacuna com documento oficial.

## Decisões do dono que este brief executa

1. O `claw_precedentes` assume as notícias. O `pandora_96` só recebe o resultado.
2. Conjur e Migalhas entram, além dos sites de notícias dos tribunais. JOTA fica fora, porque exige login.
3. Notícia serve para **verificar** o dado coletado. Isso não é treinamento de IA: o modelo lê a página para conferir e não aprende com ela.
4. PDF de decisão hospedado em site de notícias tem o conteúdo tratado como oficial, com a origem registrada, nas condições da seção 5.
5. A IA local analisa o material coletado e procura as falhas.

## Por que

Há falhas reais, medidas no arquivo `canonico_20261226-225032.jsonl`:

- **15 temas de repercussão geral** estão como julgados, com acórdão de mérito publicado ou com trânsito em julgado, mas sem tese no banco: 118, 266, 392, 843, 936, 950, 1016, 1218, 1308, 1324, 1348, 1382, 1444, 1451 e 1507. O brief 045 resolve o 392 e o 1444. **Sobram 13.** Alguns podem estar certos assim, por não terem tese firmada.
- **Tema 1308, piso do magistério.** O banco leu a página do STF em 01/12/2026: acórdão de mérito publicado em 17/11/2026, sem tese. Um boletim do Núcleo de Precedentes do TJBA, de setembro de 2026, já traz a tese e informa publicação em 18/08/2026. Há uma lacuna e uma data a explicar.
- **Tema 1444, FGTS.** O Conjur noticiou o julgamento em 18/02/2026, com o número do tema e o do processo. O banco ainda não tem a tese.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 5 e 7
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`: seção 4, seção 5 e etapa 6
3. `src/claw_precedentes/classificacao.py`, `ia/ollama.py`, `coleta/http.py` e `qualidade.py`
4. `docs/execucao/execucao_brief_041.md`, `execucao_brief_044.md` e `execucao_brief_045.md`

## Escopo

**Criar:**

- `src/claw_precedentes/verificacao/`: suspeitas, leitura das notícias, extração pela IA, comparação e tratamento do PDF
- `src/claw_precedentes/vocabularios/fontes_de_verificacao.json`
- os testes desses módulos e exemplos sintéticos em `tests/fixtures/`
- `docs/execucao/execucao_brief_046.md`

**Alterar:**

- `cli.py`, `config.py`, `coleta/http.py` (intervalo e teto dos domínios novos), `qualidade.py`, `registro.py` e `exportacao.py`, só no que este brief pede
- `scripts/coleta_semanal.sh`: um passo novo
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

**Alterar documento canônico, autorizado só nestes pontos:**

- `AGENTS`, seção 5: a IA local passa a ser usada por dois módulos, classificação e verificação
- `AGENTS`, seção 4, regra nova: "Texto de notícia serve para conferência. Não é guardado inteiro, não vira texto de enunciado e não entra em conjunto de treinamento."
- plano, seções 4 e 5 e etapa 6: notícia deixa de ser só sinal de novidade e passa a ser também fonte de verificação

Se faltar arquivo nesta lista para cumprir a especificação, pode alterá-lo; registre no relatório.

## Fora do escopo

- Guardar o texto integral de notícias.
- Trocar texto oficial já guardado por texto de notícia.
- Contornar bloqueio, desafio ou assinatura paga.
- Coletar decisões que não sejam de precedentes. O envio de outras decisões ao `pandora_96` e o desligamento das fontes repetidas de lá ficam para briefs seguintes, depois da medição deste.
- Mudar o contrato de exportação.
- Agendamento.

## Especificação

### 1. Testar o acesso, antes de programar o resto

Para cada site: ler o `robots.txt`, depois até 5 acessos, com intervalo de 10 a 15 segundos e a identificação normal do programa.

| Fonte | O que testar |
|---|---|
| Conjur | mapa do site (`sitemap_index.xml`, os dois `post-sitemap` mais recentes), busca do site e uma notícia |
| Migalhas | `news-sitemap.xml`, que traz título, data e palavras-chave; busca do site; uma notícia. Respeitar as pastas proibidas, como `/conteudo` |
| STF, STJ e TST, notícias | página de lista ou feed, busca e uma notícia |
| Boletins de núcleos de precedentes | TJBA (Informativo NUGEPNAC, em PDF) e, se fácil, mais um tribunal |

Registrar para cada um: responde ou não, forma de achar notícia recente, forma de buscar por tema, e se a página traz o texto no HTML. O site que bloquear fica `SEM_COLETA_AUTOMATICA` e o trabalho segue. **Se nem Conjur nem Migalhas responderem, seguir com as notícias e os boletins dos tribunais.**

O `robots.txt` do Conjur separa os usos: aceita referência e recusa treinamento de IA. O uso daqui é o primeiro. Registrar isso no cadastro da fonte.

### 2. Lista de suspeitas, por regra e sem IA

O programa monta a lista a partir do banco:

1. tema julgado, com acórdão publicado ou transitado, sem tese;
2. situação não convertida ou contraditória com o texto;
3. salto de numeração sem explicação;
4. divergência já gravada entre o site oficial e o Pangea/BNP;
5. enunciado cuja fonte oficial está sem resposta há mais de 14 dias.

Ordem: primeiro os que seriam vinculantes.

### 3. Análise pela IA local do que foi coletado

O gemma4 lê o texto oficial e a ficha do enunciado e responde a três perguntas fechadas, com o trecho literal que justifica:

- o texto é mesmo uma tese ou um enunciado, e não uma decisão, uma questão ou um andamento?
- o texto parece cortado?
- a situação registrada combina com o que o texto diz?

Resposta negativa vira suspeita, nunca correção. Cada versão de texto é analisada uma vez. Começar pelos que contam como vinculantes.

### 4. Conferência nas notícias

**Dois caminhos:**

- **da suspeita para a notícia:** buscar pelo número do tema ou da súmula e pelo processo;
- **da notícia para o banco:** ler as listas recentes desde a última rodada. O código escolhe pelo título, endereço e palavras-chave quais páginas abrir: tema, súmula, tese, repercussão geral, repetitivo, IRDR ou IAC.

**A IA lê a página e extrai**, em campos fechados: tribunal, espécie, número, processo, data do julgamento, se houve tese firmada, a tese entre aspas e os links para a decisão. O código só aceita o que estiver literalmente na página. Campo ausente fica vazio.

**Quem compara é o código, não a IA:**

| Resultado | Quando |
|---|---|
| `CONFIRMA` | número, processo e situação batem e, se houver tese entre aspas, o texto é igual na leitura |
| `LACUNA` | a página informa tese, súmula ou julgamento que o banco não tem |
| `DIVERGE` | palavra, número, data ou situação diferente do banco |
| `NÃO SERVE` | a página não identifica o enunciado com segurança |

Tema do STF e tema do STJ com o mesmo número são coisas diferentes: sem tribunal e processo coerentes, o resultado é `NÃO SERVE`. Resumo do jornalista nunca é comparado como se fosse a tese.

**O que fica guardado da notícia:** título, veículo, data, endereço, data e hora da leitura, impressão digital da página, os campos extraídos e a tese citada entre aspas. A página não é guardada. Usar os eventos que já existem (`LIGACAO` e `DIVERGENCIA`), sem mudar o banco.

### 5. Fechar a lacuna com documento oficial

Nesta ordem:

1. página ou PDF do tribunal, pelo link da notícia ou pelo endereço conhecido;
2. Pangea/BNP;
3. boletim ou página de outro tribunal que transcreva a tese;
4. PDF do acórdão hospedado no site de notícias.

**Tratamento do PDF e da transcrição:**

| Situação | Tratamento |
|---|---|
| Igual ao arquivo do tribunal | oficial, confirmado |
| Só em outro site, com tribunal, número do processo, relator e data coerentes com a notícia e com o banco | **conteúdo oficial, com a origem registrada** e a marca "autenticação não conferida" |
| Dado faltando ou contraditório; voto isolado, minuta ou boletim apresentado como acórdão | guardado, sem uso, em "a conferir" |
| Processo em segredo de justiça | não é guardado |

**Gravar a tese** quando ela for copiada, letra por letra, de documento das duas primeiras linhas:

- versão nova, `texto_tipo = TESE`; a questão anterior continua guardada;
- `fonte_nome` e `sitio` dizem de onde o arquivo veio, nunca só "STF" ou "STJ". Exemplo: "Acórdão do STF, cópia no Migalhas";
- conta como vinculante só se a situação oficial já guardada for de acórdão de mérito publicado ou trânsito em julgado;
- quando o site do tribunal voltar a mostrar a tese, vale o texto dele, e a diferença vira `DIVERGENCIA`.

**Tese que só existe no texto da notícia não é gravada como tese.** Vai para "a conferir", com o link. Se o banco já tem texto oficial, a notícia nunca o altera: em `DIVERGE`, o programa relê a página oficial e registra o resultado.

### 6. Na rodada do dono

- Passo novo, "verificação", depois da coleta e antes da exportação.
- Usa a fila do porteiro. Com o Ollama fechado, o passo é pulado com aviso, como na classificação.
- Tetos por rodada: 40 acessos por site e 90 minutos de IA. O que sobrar fica para a próxima.
- O relatório de qualidade ganha uma parte curta: quantos confirmados, lacunas fechadas, lacunas abertas e divergências, com os links das que precisam de olho humano.
- Item já conferido, sem mudança no banco nem na página, não é repetido.

### 7. Medir antes de ligar

1. **Acerto da extração:** 40 páginas de notícias ou boletins, de fontes variadas, conferidas pelo Claude Code campo a campo. Mínimo: 95% dos campos preenchidos corretos.
2. **Erros plantados:** numa cópia do banco, apagar a tese de 15 temas e trocar uma palavra, número ou situação em outros 15, todos com notícia ou boletim disponível. Mínimo: achar 12 das 15 lacunas e 10 dos 15 erros, com no máximo 2 alarmes falsos em 30 enunciados corretos.
3. **Análise pela IA (seção 3):** 60 enunciados. Informar quantos avisos estavam certos. Se menos da metade estiver, a seção 3 não entra na rodada.

Se a extração ou os erros plantados não passarem, o passo fica desligado, e o relatório mostra os exemplos.

### 8. Primeira prova real

Os 13 temas que sobram, mais o 1444 como controle. Para o 1308, começar pelo boletim do TJBA: `https://www.tjba.jus.br/nugep/wp-content/uploads/2026/09/Informativo-15-NUGEPNAC-2026.pdf`. Explicar também as duas datas de publicação, sem supor.

**Teto de acessos deste brief:** 200 no total e 60 por site.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, com testes de: página sem tese, tese entre aspas, mesmo número em dois tribunais, resumo no lugar da tese, PDF incompleto, segredo de justiça, resposta da IA fora da página e site bloqueado.
2. Tabela do acesso de cada site.
3. As três medições da seção 7, com exemplos de acerto e de erro.
4. Os 13 temas, um a um: tese encontrada e de onde veio, sem tese firmada, ou ainda aberto e por quê.
5. Nenhum texto oficial antigo mudou. Nenhuma linha antiga do banco mudou. Nenhum texto integral de notícia foi guardado.
6. Segunda execução, numa cópia do banco, não grava nada novo.
7. Mudança no total de vinculantes explicada tema a tema.
8. `exportar canonico --se-mudou` e `qualidade` rodados uma vez, no fim.

## Execução

Modo automático (`AGENTS`, seção 7), em 5 fases, depois da aprovação do dono e do fechamento do brief 045. A seção 1 vem primeiro, porque decide as fontes. O Claude Code roda só as medições e os 14 temas; a verificação do acervo inteiro é da rodada do dono.

## Recomendação de execução

**Claude Opus.** É preciso separar tese, resumo jornalístico e texto de decisão.
