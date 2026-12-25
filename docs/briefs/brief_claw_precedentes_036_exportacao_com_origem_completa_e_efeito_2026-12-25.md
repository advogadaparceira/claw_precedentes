# Brief 036 — Exportação com origem completa, efeito e entrega semanal

**Projeto:** `claw_precedentes` · **Data:** 2026-12-25 · **Depende de:** brief 035 (`leitura.py`)
**Origem:** proposta `~/github/referencias/propostas/precedentes/proposta_padrao_precedentes_2026-12-24.md` e decisões do dono de 24 e 25/12/2026
**Situação na fila:** `pendente` (aprovado pelo dono em 25/12/2026)

## Objetivo

1. Todo registro entregue diz **de que fonte veio, de qual site, de qual endereço e em que data e hora foi coletado**.
2. Todo registro diz se é vinculante e, quando não é, por quê.
3. A coleta semanal passa a gerar o arquivo para os outros projetos, só quando houver mudança.

## Por que

- O banco já guarda a origem dos 10.444 registros. O arquivo geral a perde em 111, os que não têm texto. O arquivo do `pandora_96` traz o endereço, mas não a data e a hora.
- `scripts/coleta_semanal.sh` coleta e não exporta. Instalado como está, nenhum projeto receberia novidade.

## Decisões do dono que este brief executa

| Data | Decisão |
|---|---|
| 24/12/2026 | Três valores de efeito: `VINCULANTE`, `OBSERVANCIA` e `ORIENTACAO` |
| 25/12/2026 | Fonte, site, data e hora de coleta no banco e nos arquivos |
| 25/12/2026 | Arquivo novo após a coleta semanal, só quando houver mudança, com data no nome. Os antigos ficam |

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/contrato_exportacao_v1.md`
3. `docs/execucao/execucao_brief_029.md` e `execucao_brief_030.md`
4. `src/claw_precedentes/exportacao.py`, `leitura.py` e `padronizacao.py`

## Escopo

**Criar:**

- `src/claw_precedentes/efeito.py`
- `src/claw_precedentes/vocabularios/efeito.json`
- `tests/test_efeito.py`
- `docs/contrato_exportacao_v1_1.md`
- `docs/execucao/execucao_brief_036.md`

**Alterar:**

- `src/claw_precedentes/exportacao.py`, `src/claw_precedentes/cli.py`, `scripts/coleta_semanal.sh`
- `tests/test_exportacao.py`, `tests/test_cli.py`, `tests/fixtures/exportacao/exemplo_canonico.json`
- `docs/contrato_exportacao_v1.md`: só uma linha no topo, apontando para a versão 1.1
- `docs/plano_claw_precedentes_v4_2026-11-28.md`: só as notas da seção 7 deste brief
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md`, `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- Instalar o agendamento e escolher o destino da cópia de segurança: são do dono.
- Importar dados em outro projeto.
- Mudar a escala de níveis do `pandora_96`. A lista `vinculantes.json` continua vazia.
- Buscar a questão dos temas do STF com tese, página a página.

## Especificação

### 1. Contrato 1.1

`contrato_versao` passa a `"1.1"`. **Todos os campos da versão 1.0 continuam, com o mesmo nome e o mesmo sentido.** Quem lê a 1.0 lê a 1.1. Os campos novos são os das seções 2 a 4.

### 2. Origem completa

O bloco `origem` deixa de ser nulo. Sem versão de texto, ele vem da captura do evento `COLETA`.

| Campo | Conteúdo |
|---|---|
| `fonte_id`, `url`, `capturado_em`, `sha256_bytes` | como na 1.0 |
| `fonte_nome` | descrição da fonte na tabela `fonte`, linha mais recente |
| `sitio` | domínio do endereço, por exemplo `portal.stf.jus.br` |
| `url_pagina` | página que uma pessoa pode abrir: `campos_fonte.url_pagina`, senão `url_lista`, senão `pagina` da ficha da fonte, senão `null` |
| `capturado_em_brasilia` | data e hora em `DD/MM/AAAA HH:MM:SS`, fuso `America/Sao_Paulo` |
| `conferido_em`, `conferido_em_brasilia` | última coleta concluída em que o enunciado foi visto, pela lista `memoria.presentes` em `execucao_evento` |

- `capturado_em` é a data em que **este texto** foi coletado. `conferido_em` é a última vez em que ele foi visto na fonte. O contrato explica a diferença.
- Nos 1.675 registros que vieram do Pangea, `fonte_nome` e `sitio` dizem Pangea. Nunca o tribunal.
- Registro sem fonte, site, endereço ou data de coleta: a exportação é recusada, com a lista dos casos.
- Os TXT de `dados/textos/` continuam só com o texto oficial, sem cabeçalho (regra 1 do `AGENTS`).

### 3. Efeito

Tabela fixa em `efeito.json`, por espécie e família, sem IA:

| Efeito | Entradas |
|---|---|
| `VINCULANTE` | `ADI`, `ADC`, `ADO`, `ADPF`, `SUMULA_VINCULANTE` e `TEMA_RG` do STF; `TEMA_REPETITIVO` do STJ e do TST; `RESP_RELEVANCIA`; todo `IRDR`; todo `IAC` |
| `OBSERVANCIA` | `SUMULA` do STF e do STJ |
| `ORIENTACAO` | todas as outras combinações de `conversao_especie.json`, listadas uma a uma, inclusive `PUIL` do STJ |
| `null` | `CONTROVERSIA` e `SIRDR` do STJ |

**Exceções que deixam o efeito nulo:**

| Caso | `motivo_efeito` |
|---|---|
| Repercussão geral negada (`leitura.repercussao_geral_negada`) | "repercussão geral negada: não fixa tese de mérito; o tribunal de origem nega seguimento a recurso extraordinário sobrestado sobre matéria idêntica (CPC, art. 1.035, § 8º)" |
| Situação `Não cabimento do recurso especial, com fixação de tese negativa` | "relevância negada: não fixa tese de mérito" |
| `CONTROVERSIA` e `SIRDR` | "não fixa tese" |

Espécie sem entrada na tabela é erro, nunca `ORIENTACAO` por omissão.

### 4. Outros campos novos

| Campo | Conteúdo |
|---|---|
| `efeito`, `motivo_efeito` | seção 3 |
| `alcance` | `{"tipo": "NACIONAL"}` para STF, STJ, TST, TSE, STM e TNU; `{"tipo": "TRIBUNAL", "tribunal": "<court_name>"}` para os demais |
| `conta_como_vinculante` | verdadeiro só com as três condições: efeito `VINCULANTE`; `texto_tipo` `TESE` ou `ENUNCIADO`, sem `motivo_sem_tese`; situação `vigente` ou `alterado` |
| `motivo_sem_tese` | de `leitura.py`, ou `null` |
| `itens_cancelados` | lista de `leitura.py`, vazia quando não há |
| `questao` | questão do tema, quando a fonte a traz separada; senão `null` |
| `situacao.rotulo` | frase para mostrar ao usuário |
| `receita_sha256_texto` | `"padronizar_v1"`: os passos de `padronizacao.py`, descritos no contrato |

**De onde vem `questao`:**

- texto do tipo `QUESTAO`: o próprio texto;
- STJ: `questaoSubmetidaAJulgamento`;
- TRF4: rótulo `Controvérsia:`;
- TRF5 e TJDFT: `questao`;
- Pangea: `documento_pangea.questao`;
- nos demais: `null`, sem extrair do texto.

**Valores de `situacao.rotulo`, na ordem de prioridade:**

1. "Repercussão geral negada"
2. "Relevância negada"
3. "Cancelado" ou "Superado"
4. "Sem tese firmada"
5. "Vigente, com item cancelado: I e X", com os itens do registro
6. "Afetado: julgamento pendente" ou "Suspenso: julgamento pendente"
7. "Revisado", "Alterado" ou "Vigente"
8. "Situação não confirmada"

### 5. Arquivo do `pandora_96`

- `binding_thesis_text` só quando não há `motivo_sem_tese` e o efeito não é nulo.
- `precedent_hierarchy` fica de fora na repercussão geral negada, com a perda registrada.
- `source_metadata` recebe:
  - da origem: `fonte_nome`, `sitio`, `url_pagina`, `capturado_em`, `capturado_em_brasilia` e `conferido_em`;
  - do uso: `efeito`, `motivo_efeito`, `alcance`, `conta_como_vinculante`, `motivo_sem_tese`, `itens_cancelados` e `rotulo`.

  O `pandora_96` descarta campo que não conhece, e por isso eles vão aí até ele dizer onde os quer.
- Gravar `NAO_IMPORTAR.txt` em `dados/exportacoes/pandora_96_20261201-201039/`. O texto explica que a pasta traz temas com repercussão geral negada em campo de tese vinculante e indica a exportação nova. **Não apagar a pasta.**

### 6. Entrega semanal

- `exportar canonico --se-mudou` compara com a última entrega e só gera arquivo se o conteúdo mudou.
- A comparação usa `sha256_conteudo`, gravado em `entrega.conteudo_json`. O cálculo **ignora `conferido_em` e `conferido_em_brasilia`**, que mudam a cada coleta.
- Sem mudança: não gera arquivo e imprime "sem mudança desde <arquivo>".
- `dados/exportacoes/ULTIMA.json` é reescrito a cada rodada, com `arquivo`, `sha256_arquivo`, `contrato_versao`, `gerado_em` e `verificado_em`. É por ele que os outros projetos acham o arquivo mais novo.
- `coleta_semanal.sh` chama `exportar canonico --se-mudou` depois de `coletar todas` e antes da cópia de segurança. Falha na exportação aparece no código de saída.
- O arquivo do `pandora_96` continua sob demanda.

### 7. Notas no plano

Acrescentar, sem reescrever o que existe, notas datadas de 25/12/2026:

- **seções 14.3 e 17:** segundo a proposta de 24/12/2026, os briefs 080 a 086 do `pandora_96` foram concluídos em 28/11/2026; a confirmação cabe ao próprio `pandora_96`;
- **seção 19:** o efeito em três valores foi decidido pelo dono em 24/12/2026, ao lado da escala, que não muda;
- **anexo B:** a lista de níveis vinculantes perde a função, substituída por `conta_como_vinculante`.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Testes sem rede e com dados inventados para:
   - registro sem texto com origem completa;
   - conversão de fuso, inclusive perto da meia-noite;
   - registro do Pangea com a fonte certa;
   - cada efeito e cada exceção;
   - espécie sem entrada, que dá erro;
   - as três condições de `conta_como_vinculante`, uma falhando de cada vez;
   - ordem de prioridade do rótulo;
   - `--se-mudou` com mudança, sem mudança e só com `conferido_em` diferente;
   - exemplo do contrato com as mesmas chaves do código.
3. Exportação real, com **zero** registro sem fonte, site, endereço ou data de coleta.
4. Conferência dos números, separando os registros já existentes em 01/12/2026 dos novos:

| Medida, só nos 10.444 registros de 01/12/2026 | Esperado |
|---|---|
| `VINCULANTE` | 3.521 |
| `OBSERVANCIA` | 1.412 |
| `ORIENTACAO` | 4.182 |
| Efeito nulo | 1.329 |
| `conta_como_vinculante` | 2.458 |

   Diferença explicada por mudança publicada depois de 01/12/2026: relatar e seguir. Diferença sem explicação: parar e relatar.
5. Dez registros sorteados, de tribunais diferentes, conferidos à mão contra a captura: texto, fonte, site, data e hora.
6. Segunda execução de `exportar canonico --se-mudou` não gera arquivo.

## Execução

Modo automático (`AGENTS`, seção 7). Este brief autoriza as mudanças de contrato e as notas no plano listadas no escopo. Fechamento: código, depois documentos.

O relatório termina com:

- os comandos de instalação do agendamento semanal, para o dono;
- como definir o destino da cópia de segurança;
- o caminho do arquivo novo, para `trf6`, `pandora_96` e `pet_sint`.

## Recomendação de execução

**Claude Opus.** Contrato lido por vários projetos.
