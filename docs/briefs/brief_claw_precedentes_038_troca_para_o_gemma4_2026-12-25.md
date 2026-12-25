# Brief 038 — Troca do modelo local para o gemma4

**Projeto:** `claw_precedentes` · **Data:** 2026-12-25 · **Depende de:** brief 031 (código da classificação)
**Substitui:** brief 034 (corte silencioso do prompt), incorporado aqui
**Origem:** pedido do dono em 25/12/2026: atualizar os modelos locais para o Gemma antes de qualquer outro trabalho
**Situação na fila:** `pendente`

## Objetivo

1. Trocar o `qwen2.5:7b` pelo `gemma4:12b-mlx`, na porta 11434.
2. Entrar na fila de memória do `porteiro` e retirar o "rodar assim mesmo".
3. Recusar resposta vazia, cortada ou feita sobre texto lido pela metade.
4. Repetir a amostra de 50 enunciados do brief 031 e dizer se a classificação pode ser usada.

O acervo **não** é classificado neste brief.

## Por que

- O projeto ainda usa o `qwen2.5:7b` na porta 11435 (`cli.py`, `MODELO_IA` e `PORTA_IA`). O `pandora_96` classifica com o `gemma4:12b-mlx`, e o plano (11.2) manda este projeto acompanhar o modelo dele.
- Por decisão do dono de 24/12/2026, todos os projetos passam para a porta 11434. O servidor da 11435 será desligado depois.
- Só cabe um modelo de linguagem por vez na memória do Mac. O `ia/porteiro.py` atual roda mesmo com a memória ocupada, e isso não vale mais desde o porteiro 0.4.0.
- Na amostra do brief 031, o acerto foi de 62% na área e 54% em público/privado. O mínimo é 80%.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_031.md`
3. `~/github/porteiro_local/docs/INTEGRACAO.md`, inteiro (só leitura)
4. No `pandora_96`, só leitura:
   - `pandora/llm/adapters/ollama_adapter.py`
   - `pandora/llm/resposta_completa.py`
   - `pandora/llm/porteiro_gate.py`

## Escopo

**Criar:**

- `src/claw_precedentes/ia/porteiro_cliente.py`: cópia exata do arquivo do porteiro
- `scripts/provar_gemma4.py`
- `tests/test_ollama.py`
- `docs/execucao/execucao_brief_038.md`

**Alterar:**

- `src/claw_precedentes/ia/ollama.py` e `ia/__init__.py`
- `src/claw_precedentes/classificacao.py`
- `src/claw_precedentes/cli.py`: só o comando `classificar` e suas constantes
- `src/claw_precedentes/comum/VERSOES_COPIADAS.toml`
- `pyproject.toml`: só exceção de formato para o arquivo copiado, se for preciso
- `tests/test_classificacao.py`
- `docs/plano_claw_precedentes_v4_2026-11-28.md`: só o que a especificação 7 manda
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

**Retirar:** `src/claw_precedentes/ia/porteiro.py`, trocado pelo arquivo do porteiro.

**Só se a etapa B acontecer:** `src/claw_precedentes/vocabularios/area_publico_privado.json`.

## Fora do escopo

- Classificar o acervo ou exportar classificação.
- Usar o `gemma4:26b-mlx`. Este projeto ainda não tem tarefa que precise dele.
- Detecção de duplicidade (item 5 do brief 031).
- Alterar o Ollama, o `porteiro_local` ou o `pandora_96`.
- Baixar modelo. Se o `gemma4:12b-mlx` não estiver na porta 11434, parar e relatar.

## Especificação

### 1. Modelo e porta

| Opção | Valor |
|---|---|
| Modelo | `gemma4:12b-mlx` |
| Identificação esperada (digest) | começa por `ded7a2735003` |
| Porta | 11434 |
| Janela (`num_ctx`) | 8192 |
| Temperatura | 0 |
| Semente (`seed`) | 0 |
| Raciocínio (`think`) | `false`, sempre enviado |
| Limite de saída (`num_predict`) | 1024 |

- Antes do primeiro item, conferir o digest em `/api/tags`. Se for outro, não rodar e dizer qual foi achado.
- O campo `modelo` gravado passa a ter nome, início do digest, janela, temperatura e semente.

### 2. Chamada

Usar `/api/chat`, como o `pandora_96`, com o esquema em `format`.

- **Resposta cortada** (`done_reason = length`): repetir uma vez, com semente 1 e limite de saída 2048. O trf6 mediu que o gemma4 pode repetir a saída sem parar, e que outra semente resolveu.
- **Resposta vazia:** repetir uma vez, com semente 1.
- **Segunda resposta também ruim:** rejeitar, com o motivo `resposta_vazia` ou `saida_cortada`.

### 3. Texto lido por inteiro

- Manter a recusa quando `prompt_eval_count` chega a 98% da janela.
- Acrescentar: recusar quando `prompt_eval_count` for menor que `ceil(len(prompt) / 6)`.
- `scripts/provar_gemma4.py` testa com texto inventado de cerca de 1.500, 3.000 e 6.000 tokens. Cada texto leva um código no começo e outro no fim, e o modelo precisa devolver os dois.
- O script informa o maior número de caracteres por token. Se passar de 5, o divisor 6 sobe para esse número arredondado para cima, mais 1.
- Se algum código não voltar: parar e relatar. Não seguir para a amostra.

### 4. Fila de memória

- Copiar `~/github/porteiro_local/cliente/porteiro_cliente.py` sem editar (versão 0.4.0, sha256 `43ffa6bde534fdef449d9d5fda4e5c168c8e6bd88e2d0d7396fae2927ee485dc`). Se o sha256 da origem for outro, usar o atual e registrar.
- Uma vez por rodada, em volta do lote, com `projeto="claw_precedentes"` e sem `tela`.
- Depois de cada item, perguntar `deve_devolver()`. Se for hora, sair, pedir a vez de novo e continuar do próximo item.
- **Sem a vez:** não rodar. Escrever no terminal `SEM A VEZ:`, com quem está usando a memória, quantos itens foram feitos, quantos faltam e o comando para continuar. Sair com código 3.
- `scripts/provar_gemma4.py` segue a mesma regra.
- Nenhum teste automático fala com o porteiro ou com o Ollama de verdade.

### 5. Continuação sem repetir nem pular

Hoje o comando `classificar acervo` considera feito tudo o que tem o mesmo `prompt_versao`, **sem olhar o modelo**. Com a troca, as 48 respostas do qwen seriam tomadas como feitas pelo gemma4.

- "Feito" passa a ser: mesmo enunciado (`versao_id`), mesmo `modelo` e mesmo `prompt_versao`.
- Contam as aceitas e as rejeitadas, lidas da tabela `classificacao` e dos eventos `CLASSIFICACAO`.
- A mesma regra vale para `amostra`.
- As 48 linhas do qwen continuam no banco.

### 6. Medição

**Os mesmos 50 enunciados.** A coleta cresceu desde 01/12, e sortear de novo pode trazer outros. Criar a opção `classificar amostra --do-relatorio <arquivo>`, que usa os pares `external_id` e `versao_id` de `dados/relatorios/classificacao_amostra_20261201-201843.json`.

**Conta do acerto:** sobre os 50, com rejeitada contando como erro. Nessa conta, o qwen fez 60% na área e 52% em público/privado. Informar também a conta sobre as respondidas, para comparar com 62% e 54%.

**Etapa A — só o modelo muda.** Mesmo prompt (`cls_v1`) e mesmo gabarito do brief 031, sem alterar o gabarito.

- 80% ou mais nas duas medidas: aprovado. Pular a etapa B.
- Menos que isso em qualquer uma: etapa B.

**Etapa B — prompt novo (`cls_v2`).**

- A IA responde só a área, o trecho e a confiança.
- `legal_category_1` (público ou privado) deixa de ser pergunta para a IA. Sai da área principal, pela tabela fixa `area_publico_privado.json`, com os 46 códigos de `legal_category_2`. A regra é a do gabarito do brief 031: a lista de áreas públicas escrita lá, e `privado` para as demais. O registro indica que o valor veio da tabela.
- O prompt explica as confusões já vistas: `obrigacoes` não serve para tema processual, tributário ou administrativo; previdenciário e tributário não são `trabalho`.
- Ajustar o prompt olhando só os 50 enunciados antigos, com no máximo **3** versões testadas.
- **Prova final em 50 enunciados novos:** os 50 seguintes na ordem do sha256, sem nenhum dos antigos. O gabarito deles é escrito e gravado no relatório **antes** de rodar o modelo.
- Vale o resultado dos 50 novos: 80% ou mais nas duas medidas aprova.

**Resultado:** aprovado ou não, o relatório traz a tabela com qwen, etapa A e etapa B, os erros por área e o tempo por enunciado. Se não aprovar, parar e relatar. Se aprovar, informar o tempo estimado do acervo e esperar o dono.

### 7. Documentos

- **Plano, 11.2:** porta 11434; modelo `gemma4:12b-mlx`; e a tabela dos códigos do porteiro, em que o código 1 passa a ser "não roda, deixa pendente e avisa", e o 3, "só roda se não houver outro modelo de texto na memória".
- **Plano, tabela de decisões:** a linha "Modelo único igual ao do M02.4" passa a citar o `gemma4:12b-mlx`.
- **Plano, etapa B:** se `cls_v2` for aprovado, registrar que público/privado vem de tabela fixa.
- **Relatório:** seção "Para o porteiro_local", dizendo que este projeto saiu da 11435 e que o mapa do `INTEGRACAO.md` precisa mudar. A mudança é feita lá, não aqui.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Testes com respostas falsas para:
   - `think: false` e limite de saída enviados em toda chamada;
   - resposta vazia e cortada, com repetição que resolve e que não resolve;
   - texto lido pela metade;
   - digest diferente;
   - sem a vez na entrada e no meio, com continuação correta;
   - respostas do qwen que não contam como feitas pelo gemma4.
3. Nenhuma ocorrência de `qwen` ou `11435` em `src/`, `scripts/` e `config/`.
4. A prova real devolveu os códigos do começo e do fim nos três tamanhos.
5. A amostra rodou com os mesmos 50 pares do relatório de 01/12.
6. Nenhuma linha antiga do banco mudou.
7. O arquivo de exportação não mudou: `exportar canonico --se-mudou` responde "sem mudança".
8. Depois da rodada, `porteiro fila` não mostra este projeto com a vez.

## Execução

Modo automático (`AGENTS`, seção 7). Fechamento: código, depois documentos. Na fila, o 034 passa a `substituído pelo 038`, e a parada do 031 é atualizada com o resultado.

## Recomendação de execução

**Claude Opus.** O código é pequeno, mas o gabarito dos 50 enunciados novos exige leitura jurídica cuidadosa. O Claude só constrói e mede; em operação, só a IA local é usada.
