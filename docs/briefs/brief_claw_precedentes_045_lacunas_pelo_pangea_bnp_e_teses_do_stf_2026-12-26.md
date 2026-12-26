# Brief 045 — Lacunas dos tribunais pelo Pangea/BNP e teses do STF que o programa não leu

**Projeto:** `claw_precedentes` · **Data:** 2026-12-26 · **Depende de:** brief 044
**Origem:** as duas perguntas do relatório do brief 044
**Situação na fila:** `aguardando: aprovação do dono`
**Versão 2:** corrige a causa do caso do Tema 1444, depois que o dono enviou a página oficial do STF.

## Objetivo

1. Gravar a tese de temas do STF já julgados que o programa guardou só com a questão, porque leu a página errada.
2. Coletar pelo Pangea/BNP os tribunais e espécies que o banco não tem, depois de medir o texto.

## Decisões do dono que este brief executa

| Pergunta | Resposta |
|---|---|
| Súmulas do STF: usar o Pangea/BNP como aviso? | **Não.** A base está parada em 22/05/2025: não avisaria de nada posterior, não traz a Súmula Vinculante 63 e não mostra o cancelamento da 9 |
| Coletar os 1.115 enunciados que faltam? | Sim, só onde a medição da seção 2 passar |

## Por que a parte do STF é urgente

- **Tema 1444, correção do FGTS.** Não há dúvida jurídica: o STF julgou o mérito com reafirmação de jurisprudência em 16/02/2026, publicou o acórdão em 06/03/2026, e o tema transitou em julgado em 14/03/2026.
- **A tese está no site do STF**, na página de andamento do tema (`jurisprudenciaRepercussao/verAndamentoProcesso.asp?...&numeroTema=1444`), conferida pelo dono em 26/12/2026.
- **O erro é do programa.** Ele lê outra página, `tema.asp?num=1444`, que só traz a questão e a situação. A captura guardada em 01/12 já tem o link para a página certa, que nunca foi seguido.
- O texto do Pangea/BNP é igual, palavra por palavra, ao da página oficial.
- Hoje o tema sai para os outros projetos como "Situação não confirmada" e não conta como vinculante.
- O Tema 392 está no mesmo caso, e a captura dele também traz o link.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_043.md` e `execucao_brief_044.md`
3. `src/claw_precedentes/fontes/pangea_bnp.py` e `stf_temas_sem_tese.py`
4. `docs/execucao/execucao_brief_018.md` e `execucao_brief_019.md`, partes do TRF2, do TJSC e do TJES

## Escopo

**Criar:** `docs/execucao/execucao_brief_045.md` e exemplos sintéticos em `tests/fixtures/`

**Alterar:**

- `src/claw_precedentes/fontes/pangea_bnp.py`, `stf_temas_sem_tese.py` e, se for preciso separar, um módulo novo ao lado
- `src/claw_precedentes/cli.py`, `config.py`, `registro.py`, `exportacao.py`, `efeito.py`, `leitura.py` e `qualidade.py`, só no que este brief pede
- `src/claw_precedentes/coleta/http.py`: só o teto de acessos desta fonte
- vocabulários de situação, de espécie e de tribunal
- os testes desses arquivos
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

O comportamento das outras fontes não muda, e um teste garante isso. Se faltar arquivo nesta lista para cumprir a especificação, pode alterá-lo; registre no relatório.

## Fora do escopo

- Documento canônico (`AGENTS`, plano, contrato).
- API do BNP com credencial, e qualquer forma de contornar bloqueio.
- Súmulas do STF pelo Pangea/BNP.
- Notas técnicas, controle concentrado e IRDR do TJPB, em que o banco já tem mais.
- Trocar texto oficial já guardado.
- Classificar por IA. Os textos novos ficam na fila da próxima rodada do dono.
- Agendamento.

## Especificação

### 1. Teses do STF que faltam

**Agora, com o que já está guardado.** Quando o banco tem o tema só com a **questão** e o Pangea/BNP traz **tese**:

- gravar a tese como versão nova, `texto_tipo = TESE`, com origem Pangea/BNP. A questão oficial continua guardada como versão anterior;
- a situação passa a ser a do Pangea/BNP, convertida pela tabela do brief 044;
- repercussão geral negada continua sem contar;
- tese cortada em 4.000 caracteres não é gravada;
- quando o site do STF voltar e a página de andamento trouxer a tese, vale a dele. A questão de `tema.asp` nunca entra por cima da tese.

Vale para os 13 temas nessa situação: 392, 1444 e os 11 com repercussão geral negada. Usar os eventos e as capturas já guardados, sem novo acesso.

**Quando o site do STF voltar: ler a página certa.** Em `stf_temas_sem_tese.py`:

- para tema com mérito julgado, acórdão de mérito publicado ou trânsito em julgado, e sem tese de fonte oficial no banco, seguir o link `verAndamentoProcesso.asp` que está na própria página do tema;
- ler os campos "Tese:" e "Descrição:" e os andamentos com data. Com tese, gravar como `TESE`, com origem STF. Sem o rótulo "Tese:", nada muda;
- a página fica em `/jurisprudenciaRepercussao/`. O `robots.txt` lido em 01/12 só proibia `/processos`; conferir de novo quando ele responder;
- os acessos entram no teto de 200 por rodada do brief 043;
- **sem teste no site agora:** ele responde 403. O leitor é testado com exemplo sintético, e o relatório diz que falta a prova com a página real. Se a estrutura for outra, a página vai para `_falhas`, e nada é gravado.

**Tema 63:** nada muda. O banco segue o STF, que o lista com repercussão geral.

### 2. Medir o texto antes de coletar

**Referência:** tribunais em que o banco já tem o texto oficial.

| Espécie | Comparar com o banco |
|---|---|
| IRDR e IAC | TJSP, TJRJ, TJRS, TJPR, TJDFT, TJMS, TRF4, TRF5 e TRF6 |
| Súmulas | TJBA, TJSC, TJCE, TJMG, TJSP, TRF2 e TRF4, os que o Pangea/BNP tiver |

Para cada par, informar os textos:

1. **iguais**, sem diferença de espaços;
2. **iguais na leitura**, sem diferença de maiúsculas, acentos, pontuação, aspas e "nº";
3. **com palavra trocada, faltando ou sobrando**, com até 10 exemplos por espécie.

**Decisão, por espécie:**

- **Coletar** se 95% ou mais forem iguais na leitura (itens 1 e 2 somados).
- **Entre 85% e 95%:** não coletar, e trazer os exemplos ao dono.
- **Abaixo de 85%:** não coletar.

**Conferência em cada tribunal novo**, sobre todos os textos dele, sem acesso a mais: vazio ou "não informado"; cortado em 4.000 caracteres; caracteres estragados; mesmo texto em números diferentes; decisão ou andamento no lugar da tese. Texto com problema não é gravado como tese: o enunciado entra só com a questão, ou sem texto, e aparece em "a conferir".

**TRF2, TJSC e TJES** têm PDF oficial. Se o arquivo estiver acessível, com no máximo um acesso por tribunal, conferir cinco enunciados de cada, palavra por palavra, sem depender da ordem das colunas.

### 3. Coletar

**Tribunais:** TJGO, TJPE, TJMA, TJRN, TJSE, TJAP, TJSC, TJES, TJMT, TJPA, TJCE, TJBA, TRF1, TRF2, TRF3, TRT13, TRT16, TRT22 e STM, nas espécies do mapa do brief 044.

- Onde o banco já tem a espécie por fonte oficial, ela não é coletada daqui.
- Com os cancelados incluídos.
- Situação literal desconhecida não é convertida, e o enunciado não conta como vinculante. Listar no relatório as que mais aparecem.
- Efeito e alcance pela tabela que já existe: IRDR e IAC valem no próprio tribunal.
- `fonte_nome` e `sitio` dizem Pangea/BNP, nunca o tribunal.
- Uma consulta por tribunal, juntando as espécies, para reduzir acessos. Intervalo de 10 a 15 segundos.
- **Tetos:** 150 acessos neste brief e 60 por rodada, sem contar o STF. Bloqueio ou desafio encerra na hora.

**Na rodada do dono:** entram depois do Pangea/BNP do STF.

### 4. Limpeza

Incluir no git, sem mudar o conteúdo, `docs/proposta_evolucao_agente_local_claw_precedentes_2026-12-05.md`. Registrar no `CONTEXT` que é proposta **não aprovada**, guardada como histórico. Não citá-la mais como pendência.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, com testes da leitura da página de andamento: com tese, sem tese e com estrutura desconhecida.
2. Os temas 392 e 1444 saem com tese, origem Pangea/BNP e `conta_como_vinculante` verdadeiro. Os 11 negados não contam.
3. O relatório traz a tabela da medição e a decisão para cada espécie, com exemplos.
4. Total coletado por tribunal e espécie, comparado com o mapa do 044 (1.115), e o motivo de cada falta.
5. Segunda leitura das mesmas respostas, numa cópia do banco, não grava nada novo.
6. Cada mudança no total de vinculantes, hoje 2.701, está explicada por tribunal e espécie.
7. Nenhum registro antigo muda, fora os 13 temas da seção 1. Nenhuma linha antiga do banco mudou.
8. As paradas dos briefs 018 e 019 são encerradas, ou o relatório diz o que ainda falta.
9. `exportar canonico --se-mudou` e `qualidade` rodados uma vez, no fim.

## Execução

Modo automático (`AGENTS`, seção 7), depois da aprovação do dono. A seção 1 é fechada primeiro, com código e exportação, sem esperar a medição. Se uma espécie não passar, as outras seguem.

## Recomendação de execução

**Claude Opus.** A medição exige distinguir diferença de forma de diferença de conteúdo jurídico.
