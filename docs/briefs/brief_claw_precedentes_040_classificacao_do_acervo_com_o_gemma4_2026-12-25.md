# Brief 040 — Classificação do acervo com o gemma4, fora da entrega

**Projeto:** `claw_precedentes` · **Data:** 2026-12-25 · **Depende de:** briefs 038 e 039
**Origem:** as duas perguntas do relatório do brief 038
**Situação na fila:** `aguardando: aprovação do dono`

## Objetivo

1. Tirar as respostas da IA do arquivo entregue aos outros projetos.
2. Fazer público/privado sair de uma tabela fixa, e não da IA.
3. Confirmar o acerto em 50 enunciados novos.
4. Se confirmar, classificar o acervo inteiro. O resultado fica só no banco.

## Decisões do dono que este brief executa

| Pergunta | Resposta |
|---|---|
| A exportação deixa de levar as respostas da IA? | Sim |
| O acervo pode ser classificado com o gemma4? | Sim, se a prova da seção 3 passar. Não precisa de nova autorização |
| A classificação pode ser entregue aos outros projetos? | **Não neste brief.** Será decidido depois |

## Por que

Conferido no banco e nos arquivos em 25/12/2026:

- **Entrega:** entre `canonico_20261225-205203.jsonl` e `canonico_20261225-211425.jsonl`, só mudou o campo `eventos` de 50 registros. Hoje são 100 eventos `CLASSIFICACAO` entregues, metade do qwen.
- **Público/privado é incoerente:** com a mesma área, `trabalho`, o gemma4 marcou `privado` em `TST:PRECEDENTE_NORMATIVO:110` e `publico` em `TST:PRECEDENTE_NORMATIVO:39`. Marcou `STJ:SUMULA:464` como `tributario` e `privado`.
- **A tabela corrige isso.** Aplicada às respostas já gravadas, o acerto em público/privado sobe de 41 para 44 em 50. Também deixa de haver rejeição por "público" com acento.
- **A confiança informada pela IA não serve de alerta:** foi 1,0 em 45 das 47 respostas aceitas, inclusive nas erradas.
- **A margem é larga:** 50 enunciados são poucos para liberar 10.699.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_031.md` e `execucao_brief_038.md`
3. `src/claw_precedentes/classificacao.py` e `exportacao.py`
4. `docs/plano_claw_precedentes_v4_2026-11-28.md`, seção 11

## Escopo

**Criar:**

- `src/claw_precedentes/vocabularios/area_publico_privado.json`
- `docs/execucao/execucao_brief_040.md`

**Alterar:**

- `src/claw_precedentes/exportacao.py`: só a lista de eventos
- `src/claw_precedentes/classificacao.py` e `vocabulario.py`
- `src/claw_precedentes/cli.py`: só o comando `classificar`
- `tests/test_exportacao.py` e `tests/test_classificacao.py`
- `docs/contrato_exportacao_v1_1.md`: só a linha do campo `eventos`
- `docs/plano_claw_precedentes_v4_2026-11-28.md`: só o que a seção 5 manda
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- Entregar a classificação a outro projeto, em qualquer campo.
- Alterar ou apagar linha do banco. As respostas antigas, do qwen e do gemma4, continuam lá.
- Trocar de modelo ou usar o `gemma4:26b-mlx`.
- Detecção de duplicidade.

## Especificação

### 1. Entrega sem as respostas da IA

- O arquivo canônico deixa de levar eventos `CLASSIFICACAO`. Os outros tipos continuam.
- Contrato, na linha de `eventos`: "todos os eventos do enunciado, menos os `CLASSIFICACAO`, que são internos". A versão continua `1.1`.
- Rodar `exportar canonico --se-mudou`. O arquivo novo deve ser igual ao `canonico_20261225-205203.jsonl` em todos os registros.

### 2. Público/privado por tabela

- `area_publico_privado.json` traz os 46 códigos de `legal_category_2`, cada um com `publico` ou `privado`. A regra é a do gabarito do brief 031: a lista de áreas públicas escrita lá, e `privado` para as demais.
- Um teste garante que todo código do vocabulário está na tabela, uma vez só.
- **Prompt `cls_v2`:** igual ao `cls_v1`, sem a pergunta sobre `legal_category_1`, que também sai do esquema da resposta. Nenhuma outra frase muda.
- `legal_category_1` gravado vem da primeira área, pela tabela. O registro traz `"legal_category_1_origem": "tabela"`.

### 3. Prova antes do acervo

1. **Gabarito dos 50 novos:** os enunciados seguintes na ordem do sha256 do `external_id`, sem nenhum dos 50 antigos. Escrever as áreas aceitáveis no relatório, pela mesma regra do brief 031, e **fazer o commit do relatório antes de rodar o modelo**.
2. Rodar o `cls_v2` nos 50 antigos e nos 50 novos.
3. **Passa** se a área e o público/privado tiverem 80% ou mais nos 50 novos **e** nos 100 somados. Rejeitada conta como erro.
4. **Não passou:** parar e relatar, com os erros por área. Não ajustar o prompt.

### 4. Acervo

Só depois de a prova passar:

1. Fazer uma cópia do banco em `dados/copias_locais/`, pelo mecanismo de cópia do SQLite, e conferir a integridade dela.
2. Rodar `classificar acervo` em segundo plano, com `caffeinate -i` para o Mac não dormir, e log em `dados/logs/`.
3. **Sem a vez na memória** (código 3): esperar 10 minutos e repetir o mesmo comando, que continua de onde parou. No máximo 24 tentativas; depois, parar e relatar quantos faltam.
4. **Freio:** se mais de 15% dos primeiros 500 forem rejeitados, parar e relatar.
5. Se a sessão acabar no meio, o relatório traz o comando exato para continuar.

O relatório informa:

- quantos foram classificados, rejeitados (por motivo) e quantos faltam;
- a contagem por área e por tribunal;
- os 20 casos em que a área mais destoa do tribunal, como `trabalho` em súmula do STJ. É o erro que mais apareceu na amostra;
- o tempo total.

### 5. Plano

- **11.2 ou 11.5:** público/privado vem de tabela fixa.
- **11.5:** a confiança informada pelo modelo não serve para escolher o que vai à revisão humana.
- **11.5:** a classificação do acervo fica só no banco. O conjunto de referência conferido por advogado continua sendo a condição para entregá-la.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. O arquivo canônico novo não tem evento `CLASSIFICACAO` e é igual ao das 20:52 nos 10.811 registros, com 2.696 vinculantes.
3. O commit do gabarito é anterior à primeira resposta do modelo para os 50 novos.
4. Depois do acervo, `exportar canonico --se-mudou` responde "sem mudança".
5. Nenhuma linha antiga do banco mudou.
6. Ao fim, `porteiro fila` não mostra este projeto com a vez.

## Execução

Modo automático (`AGENTS`, seção 7), depois da aprovação do dono. Fechar código e documentos das seções 1 a 3 antes de começar o acervo. Na fila, encerrar as perguntas do 038 e do 031.

## Recomendação de execução

**Claude Opus**, pelo gabarito dos 50 enunciados novos. O acervo é classificado só pela IA local.
