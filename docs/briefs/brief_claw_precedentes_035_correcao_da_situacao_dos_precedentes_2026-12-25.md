# Brief 035 — Correção da situação dos precedentes

**Projeto:** `claw_precedentes` · **Data:** 2026-12-25 · **Depende de:** briefs 006, 009, 010, 024 e 029
**Origem:** proposta `~/github/referencias/propostas/precedentes/proposta_padrao_precedentes_2026-12-24.md` e decisões do dono de 25/12/2026
**Situação na fila:** `pendente` (aprovado pelo dono em 25/12/2026)

## Objetivo

Fazer o acervo dizer a verdade sobre quatro grupos de registros, sem apagar nem alterar nenhum texto:

1. temas com repercussão geral negada deixam de constar como vigentes;
2. textos que não são tese deixam de ser tratados como tese;
3. os 18 temas que o STJ publicou sem tipo passam a ser coletados;
4. súmulas com item cancelado mostram qual item foi cancelado.

## Por que

Um projeto que gera petição não pode tratar como tese vinculante uma negativa de repercussão geral, um "Não admitido." ou um item cancelado de súmula.

## Decisões do dono que este brief executa

| Data | Decisão |
|---|---|
| 25/12/2026 | Os temas com repercussão geral negada continuam no banco, mas não saem como `vigente`. **Substitui** a decisão 3 da fase 1 do brief 009 (30/11/2026) |
| 25/12/2026 | Os textos que não são tese continuam guardados e nunca contam como vinculantes |
| 25/12/2026 | Os temas do STJ sem tipo são coletados, com o aviso "tipo não informado pelo STJ" |
| 25/12/2026 | A situação é informada por item de súmula |

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_009.md` e `execucao_brief_024.md`
3. `docs/execucao/execucao_brief_006_correcao_robots.md`, seção sobre `tipoPrecedente` vazio
4. `src/claw_precedentes/registro.py`, `vocabulario.py`, `fontes/tst_livro.py` e `fontes/stj_precedentes_qualificados.py`

## Escopo

**Criar:**

- `src/claw_precedentes/leitura.py`
- `src/claw_precedentes/vocabularios/textos_sem_tese.json`
- `tests/test_leitura.py`
- `docs/execucao/execucao_brief_035.md`

**Alterar:**

- `src/claw_precedentes/vocabularios/conversao_situacao.json`
- `src/claw_precedentes/fontes/stj_precedentes_qualificados.py`
- `tests/fontes/test_stj_precedentes_qualificados.py`, `tests/fontes/test_stf_repercussao_geral.py`, `tests/fontes/test_tst_livro.py`, `tests/vocabulario/test_vocabulario.py`
- `tests/fixtures/stj/` e `tests/fixtures/tst/`, só com dados inventados
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md`, `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- Exportação, efeito vinculante e coleta semanal: brief 036.
- Qualquer mudança em texto já gravado ou em `texto_tipo` do banco. O banco é só de acréscimo. O que este brief conclui sobre um texto é **calculado na leitura**, em `leitura.py`.
- Questão dos temas do STF que têm tese: a lista do STF não a traz.

## Especificação

### 1. Repercussão geral negada

- Em `conversao_situacao.json`, família `STF`, `"Sem repercussão geral (lista de teses)"` passa de `"vigente"` para `null`.
- Em `leitura.py`, criar `repercussao_geral_negada(especie, situacao_literal, campos_fonte) -> bool`. É verdadeira só para `TEMA_RG`, em um destes casos:
  - a situação literal é `Sem repercussão geral (lista de teses)`;
  - `campos_fonte["campos"]["Repercussão geral:"]` começa por `Não há repercussão geral`.
- Aplicar no banco com o comando que já existe: `reconverter-situacao STF`. Ele grava um evento por tema e não apaga nada.

**Esperado sobre os dados de 01/12/2026:** 488 temas, sendo 473 da lista e 15 da página do tema (38, 449, 481, 1354, 1432, 1433, 1434, 1439, 1440, 1442, 1446, 1447, 1448, 1450 e 1452). O comando grava 473 eventos.

**Tema 960.** Está na lista "sem repercussão geral", mas o texto publicado é de mérito. Segue a regra da lista. Registrar no relatório, sem tratamento especial.

### 2. Textos que não são tese

`textos_sem_tese.json` tem três partes:

| Parte | Conteúdo |
|---|---|
| `prefixos` | `*aguardando a publicação do acórdão`, `não foi fixada tese`, `não fixada`, `não houve tese`, `não houve fixação de tese`, `irdr julgado prejudicado`, `extinto sem resolução d`, `não admitido`, `inadmitido`, `irdr não admitido`, `[decisão]: não admitido` |
| `sem_conteudo` | texto sem nenhuma letra: só pontuação ou só número de processo |
| `registros` | casos irregulares conferidos um a um, por `external_id` e `sha256_texto`, com o motivo. Entra aqui `TRT11:IRDR:3`, cujo texto declara nulos os atos e extingue o feito |

- Criar `motivo_sem_tese(external_id, texto_tipo, sha256_texto, texto) -> str | None`. Só se aplica a `texto_tipo = TESE`.
- A comparação por prefixo junta os espaços e ignora maiúsculas.
- **Não usar busca no meio do texto.** Há teses legítimas com "prejudicado", "inadmissível" ou "sem resolução do mérito". Exemplos que **não** podem ser marcados: `TRT05:IRDR:21`, `TRT03:IRDR:11`, `TRT07:IRDR:8`, `TRT23:IAC:2` e `TJRS:IAC:5`.

**Esperado sobre os dados de 01/12/2026:** 45 registros pelas duas primeiras partes, mais `TRT11:IRDR:3`. Desses 46, 17 estão hoje como `vigente`:

- `STF:TEMA_RG:115`;
- `STJ:TEMA_REPETITIVO` 1180, 1243, 1322, 1403, 1412 e 1423;
- `TJPR:IRDR:8`, `TJRJ:IRDR:10` e `TJRS:IRDR` 10, 23 e 24;
- `TRT03:IRDR:8`, `TRT04:IRDR:33`, `TRT09:IAC:11`, `TRT11:IRDR:3` e `TRT23:IRDR:1`.

Se a coleta nova trouxer outra frase em que **o texto inteiro** só declara que não houve tese, acrescentar à lista e relatar. Na dúvida, não marcar e relatar.

### 3. Temas do STJ sem tipo

O `Temas.csv` tem 20 linhas com `tipoPrecedente` vazio, que são 18 temas: 1270 e 1475 a 1491. O resto da linha está completo. Hoje viram `QUEBRA_COLETA`.

Regra para `tipoPrecedente` vazio, nesta ordem:

1. a situação começa por `Relevância reconhecida` ou por `Não cabimento do recurso especial` → `RESP_RELEVANCIA`;
2. `dataPrimeiraAfetacao` igual ou posterior a `2026-09-03`, quando entrou em vigor a Lei 15.484/2026 → `RESP_RELEVANCIA`;
3. `dataPrimeiraAfetacao` anterior a essa data → `TEMA_REPETITIVO`;
4. sem data e sem uma das situações do item 1 → `QUEBRA_COLETA`, como hoje.

- Gravar em `campos_fonte`: `"_tipo_informado": false` e `"_regra_do_tipo"`, com o número da regra usada.
- **O identificador nunca muda.** Se o STJ preencher o tipo depois, e o número já existir como `TEMA_REPETITIVO` ou `RESP_RELEVANCIA`, manter o identificador já gravado. Gravar o tipo informado em `campos_fonte`. Nunca criar um segundo registro do mesmo tema. Isso exige teste.
- `"Não cabimento do recurso especial, com fixação de tese negativa"` passa de `"vigente"` para `null` na família `STJ`, porque é a relevância negada.
- Tipo preenchido e desconhecido continua `QUEBRA_COLETA`.

**Esperado com o arquivo de 30/11/2026:** `STJ:TEMA_REPETITIVO:1270` e 17 `STJ:RESP_RELEVANCIA`, de 1475 a 1491. As linhas repetidas do 1475 viram `DUPLICIDADE`.

### 4. Itens cancelados de súmula

**Situação geral.** Em `conversao_situacao.json`, família `TST`:

- em `prefixos`, incluir `"item "` e `"itens "` com o valor `"alterado"`;
- em `raizes_situacao`, incluir `"item"` e `"itens"`.

Antes de fechar, listar os parênteses de cabeçalho do Livro que começam por "item" ou "itens". Se algum não falar de cancelamento, parar e relatar.

**Situação por item.** Criar em `leitura.py` `itens_cancelados(campos_fonte, situacao_literal, texto) -> list[ItemCancelado]`, com os campos `item`, `alinea`, `no_texto_vigente` e `marca`, que é o trecho literal que justifica.

- **Fontes, nesta ordem:** `cabecalho`, situação literal, `documento_pangea.observacao`.
- **Formas aceitas:** "cancelado(s) o(s) item(ns) LISTA" e "item(ns) LISTA cancelado(s)". LISTA são números romanos, com alínea opcional.
- **`no_texto_vigente`:** verdadeiro quando o texto guardado ainda traz o item. É o caso mais perigoso, porque o item pode ser copiado para uma petição.

**Esperado sobre os dados de 01/12/2026:** nove enunciados.

| Enunciado | Itens cancelados |
|---|---|
| `TST:SUMULA:6` | I, II, VI (alínea b) e X |
| `TST:SUMULA:221` | II |
| `TST:SUMULA:331` | I |
| `TST:SUMULA:372` | I |
| `TST:SUMULA:417` | III |
| `TST:OJ:SDI1:142` | II |
| `TRT12:SUMULA:59` | IV |
| `TRT12:SUMULA:108` | I |
| `TRT17:SUMULA:21` | II |

Conferir os nove, um a um, contra a página ou o documento capturado. `no_texto_vigente` é verdadeiro na 6, na 331 e na 372 do TST e na 59 e na 108 do TRT12. É falso na 221, na 417 e na OJ 142 do TST e na 21 do TRT17.

### 5. Ordem de execução no banco real

1. Rodar `leitura.py` sobre o acervo atual, **antes de coletar**, e comparar com os números esperados.
2. `reconverter-situacao STF` e `reconverter-situacao STJ`.
3. `coletar stj-precedentes-qualificados`, duas vezes. A segunda não grava nada.
4. `coletar tst-sumulas`, duas vezes. A primeira grava mudança de situação nas súmulas 6, 331 e 372, e a segunda não grava nada.

Diferença entre o esperado e o medido **no passo 1**: parar e relatar. Diferença nos passos 3 e 4 por novidade publicada depois de 01/12/2026: relatar e seguir.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Testes sem rede e com dados inventados para:
   - cada regra dos itens 1 a 4;
   - uma tese legítima com a palavra "prejudicado", que não é marcada;
   - cada regra de tipo vazio;
   - o tipo que aparece depois sem mudar o identificador;
   - as duas formas de item cancelado e a alínea.
3. Os números medidos batem com os esperados no passo 1.
4. Nenhuma linha de `versao_enunciado` anterior mudou: comparar contagem e impressões digitais antes e depois.
5. Relatório com as listas completas dos itens 1 a 4.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos, com este brief, a fila, `CONTEXT` e `ESTADO_ATUAL`. A fila e o `CONTEXT` já têm alterações não gravadas do brief 034; elas entram no mesmo commit de documentos.

No `CONTEXT`, registrar a troca da decisão de 30/11/2026 como entrada nova, sem reescrever a antiga.

## Recomendação de execução

**Claude Opus.** Regras jurídicas com muitos casos de borda.
