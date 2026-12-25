# Brief 037 — Registros que ainda contam como vinculantes sem dever

**Projeto:** `claw_precedentes` · **Data:** 2026-12-25 · **Depende de:** briefs 035 e 036
**Origem:** pergunta ao dono no relatório do brief 035 e conferência do arquivo `canonico_20261225-163151.jsonl`
**Situação na fila:** `aguardando: aprovação do dono`

## Objetivo

Corrigir sete registros e uma falha futura, e gerar o arquivo de novo. Sem coleta nova e sem mudar nada do que já está no banco.

## Por que

Outros projetos vão citar em petição o que sair com `conta_como_vinculante` verdadeiro. Seis registros saem assim sem dever, e um traz item cancelado sem aviso.

| Registro | O que a fonte publica | Correção |
|---|---|---|
| `TRT08:IRDR:11` | "NÃO FOI FIRMADA TESE JURÍDICA…" | sem tese |
| `TJDFT:IRDR:5` | extinto "sem formulação de qualquer tese jurídica" | sem tese |
| `STF:SUMULA_VINCULANTE:30` | "A Súmula Vinculante 30 está pendente de publicação." | sem enunciado em vigor. A súmula vinculante só produz efeito depois de publicada (Constituição, art. 103-A) |
| `TRT03:IRDR:19` | decisão que só cancela a tese do Tema 1 e manda aplicar a do TST | sem tese própria |
| `STJ:TEMA_REPETITIVO:1080` | tese antiga, seguida de "Tese após revisão: *Aguardando a publicação do acórdão" | revisão julgada, tese nova ainda não publicada |
| `TJDFT:IRDR:11` | "(Tese superada pela decisão monocrática proferida no RE 1498883/DF)" | situação `superado` |
| `TRT03:IRDR:10` | "Item 2 CANCELADO"; o texto ainda traz o item 2 | continua vinculante, com o item 2 em `itens_cancelados` |

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_035.md` e `execucao_brief_036.md`
3. `src/claw_precedentes/leitura.py`, `efeito.py` e `exportacao.py`

## Escopo

**Criar:** `docs/execucao/execucao_brief_037.md`

**Alterar:**

- `src/claw_precedentes/leitura.py`, `efeito.py` e `exportacao.py`
- `src/claw_precedentes/vocabularios/textos_sem_tese.json`
- `tests/test_leitura.py`, `tests/test_efeito.py` e `tests/test_exportacao.py`
- `docs/contrato_exportacao_v1_1.md`: só o que a especificação manda
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- Coleta nova e alteração de linha do banco.
- Leitura de texto por IA ou busca de palavra no meio do texto.
- Campo novo no contrato. A versão continua `1.1`.

## Especificação

### 1. `textos_sem_tese.json`, versão 1.1

- **`prefixos`:** incluir `não foi firmada tese`.
- **`sufixos`** (parte nova): `tese após revisão: *aguardando a publicação do acórdão do julgamento de mérito.`, com o motivo "a revisão da tese foi julgada, e a fonte ainda não traz a tese nova". Compara o fim do texto, com espaços juntados e sem diferença de maiúsculas. O ponto final é opcional.
- **`registros`:** incluir `TJDFT:IRDR:5`, `TRT03:IRDR:19` e `STF:SUMULA_VINCULANTE:30`, cada um com seu `sha256_texto` e seu motivo.
- **`superados`** (parte nova, por `external_id` e `sha256_texto`): `TJDFT:IRDR:11`, com a marca literal da fonte.

`registros` passa a valer também para `texto_tipo = ENUNCIADO`. `prefixos`, `sufixos` e `sem_conteudo` continuam só para `TESE`.

Se a fonte mudar o texto, a impressão digital muda e o registro sai da tabela sozinho. Isso é desejado: a Súmula Vinculante 30 volta a contar no dia em que for publicada.

### 2. Tese superada declarada no texto

Na exportação, registro da parte `superados` sai com `situacao.convertida = "superado"` e `rotulo = "Superado"`. `situacao.literal` não muda. Explicar no contrato.

### 3. Itens em algarismo arábico

`itens_cancelados` aceita também "Item 2 CANCELADO" e "cancelado o item 2", com subitem, como "3.1". Vale só para as fontes que a função já lê. `no_texto_vigente` reconhece `2.`, `2)` e `2 -` no começo de linha.

Não confundir com data, número de lei ou número de súmula. Exige teste.

### 4. Relevância negada que muda de situação

O STJ pode trocar a situação do tema 1476 por "Trânsito em Julgado", como fez com o 1488. Hoje isso o tornaria vinculante.

`relevancia_negada` passa a olhar todas as situações literais já registradas nos eventos do enunciado. Se alguma foi "Não cabimento do recurso especial, com fixação de tese negativa", a relevância continua negada.

### 5. Rótulos

A frase "Sem tese firmada" serve para os casos de `registros`, menos para a Súmula Vinculante 30. Nela, o rótulo é "Pendente de publicação". Acrescentar ao contrato, na lista de rótulos.

### 6. Arquivos

1. `exportar canonico --se-mudou`, que deve gerar arquivo novo e atualizar o `ULTIMA.json`.
2. `exportar pandora-96`.
3. Gravar `NAO_IMPORTAR.txt` em `pandora_96_20261225-163152/`, apontando a pasta nova. Não apagar a antiga.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. `conta_como_vinculante` cai de 2.478 para **2.472**. Os seis que saem são exatamente os seis primeiros da tabela.
3. `TRT03:IRDR:10` sai com o item 2 em `itens_cancelados` e `no_texto_vigente` verdadeiro.
4. Itens cancelados: de 9 para **10** enunciados, sem nenhum outro novo.
5. Comparação registro a registro com `canonico_20261225-163151.jsonl`: só os sete registros mudam. Qualquer outro: parar e relatar.
6. Não são afetados: `STJ:TEMA_REPETITIVO` 65, 66 e 67, cuja revisão foi rejeitada; `TJRS:IRDR:1` e `TRT07:IRDR:7`, que trazem a tese já revista; e `TRT18:IRDR:36`, que cancela a tese de outro enunciado e fixa a própria.
7. Nenhuma linha antiga do banco mudou.

## Execução

Modo automático (`AGENTS`, seção 7), depois da aprovação do dono. Fechamento: código, depois documentos.

## Recomendação de execução

**Claude Sonnet.** Mudança pequena, com resultado esperado conhecido.
