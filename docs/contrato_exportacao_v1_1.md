# Contrato de exportação canônica — versão 1.1

**Data:** 2026-12-25 · **Brief:** 036 · **Código:** `src/claw_precedentes/exportacao.py`, `efeito.py` e `leitura.py`

**Compatibilidade:** todos os campos da versão 1.0 continuam, com o mesmo nome e o mesmo sentido. Quem lê a 1.0 lê a 1.1. A única diferença é que `origem` deixa de ser `null` nos enunciados sem texto.

## Como achar o arquivo mais novo

Leia `dados/exportacoes/ULTIMA.json`. Ele é reescrito a cada exportação canônica e a cada verificação semanal.

| Campo | Conteúdo |
|---|---|
| `arquivo` | nome do arquivo, na mesma pasta do `ULTIMA.json` |
| `sha256_arquivo` | impressão digital do arquivo inteiro |
| `contrato_versao` | versão do contrato do arquivo |
| `gerado_em` | quando o arquivo foi gerado (UTC) |
| `verificado_em` | última vez em que se conferiu se havia mudança (UTC) |

## Formato

- **Arquivo:** JSON Lines, um enunciado por linha, em UTF-8 e em ordem de `external_id`.
- **Comando:** `exportar canonico`. Com `--se-mudou`, só gera arquivo se o conteúdo mudou desde a última entrega.
- **Saída:** `dados/exportacoes/canonico_<AAAAMMDD-HHMMSS>.jsonl`. Os arquivos antigos ficam.
- **Registro:** cada arquivo gera uma linha na tabela `entrega`, com contagens, perdas, `sha256_arquivo` e `sha256_conteudo`.
- **O que conta como mudança:** qualquer campo, menos `conferido_em` e `conferido_em_brasilia`, que mudam a cada coleta. Por isso, num arquivo que não foi gerado de novo, essas duas datas são as do dia em que ele nasceu; a verificação mais recente está em `ULTIMA.json`.

## Campos da versão 1.0

| Campo | Conteúdo |
|---|---|
| `contrato_versao` | `"1.1"` |
| `external_id` | identificador estável (`docs/contrato_identificador_v1.md`) |
| `court_name`, `especie`, `orgao`, `numero` | partes do identificador |
| `document_title` | título montado sem IA |
| `texto`, `texto_tipo`, `sha256_texto` | texto vigente, idêntico ao TXT guardado; `null` quando a fonte mostra o enunciado sem texto |
| `versoes` | histórico de versões de texto válidas, da mais antiga à vigente |
| `situacao` | `literal`, `convertida`, `data` e, na 1.1, `rotulo` |
| `campos_fonte` | campos literais da fonte na versão vigente |
| `origem` | ver a seção seguinte |
| `nivel_certificacao` | nível de certificação |
| `pandora` | `legal_case_type`, `precedent_hierarchy` e `motivo` |
| `perdas` | lista de `{campo, motivo}` para o que não tem valor |
| `eventos` | todos os eventos do enunciado, menos os `CLASSIFICACAO`, que são internos |

## Origem completa

Nunca é `null`. Sem versão de texto, vem da captura do evento `COLETA`.

| Campo | Desde | Conteúdo |
|---|---|---|
| `fonte_id`, `url`, `capturado_em`, `sha256_bytes` | 1.0 | captura de onde o texto saiu |
| `fonte_nome` | 1.1 | descrição da fonte |
| `sitio` | 1.1 | domínio do endereço, por exemplo `portal.stf.jus.br` |
| `url_pagina` | 1.1 | página que uma pessoa pode abrir, ou `null` quando a fonte não a informa em separado |
| `capturado_em_brasilia` | 1.1 | `DD/MM/AAAA HH:MM:SS`, fuso `America/Sao_Paulo` |
| `conferido_em`, `conferido_em_brasilia` | 1.1 | última coleta concluída em que o enunciado foi visto |

- **`capturado_em` e `conferido_em` são coisas diferentes.** `capturado_em` é quando **este texto** foi coletado, e só muda se o texto mudar. `conferido_em` é a última vez em que o enunciado foi visto na fonte.
- **Registro que veio do Pangea** diz Pangea em `fonte_nome` e `sitio`, nunca o tribunal.
- **Registro sem fonte, site, endereço ou data de coleta** recusa a exportação inteira, com a lista dos casos.

## Efeito e uso

| Campo | Conteúdo |
|---|---|
| `efeito` | `VINCULANTE`, `OBSERVANCIA`, `ORIENTACAO` ou `null` |
| `motivo_efeito` | por que o efeito é `null`; senão `null` |
| `alcance` | `{"tipo": "NACIONAL"}` (STF, STJ, TST, TSE, STM e TNU) ou `{"tipo": "TRIBUNAL", "tribunal": "<court_name>"}` |
| `conta_como_vinculante` | ver abaixo |
| `motivo_sem_tese` | por que um texto não é tese ou enunciado em vigor ("incidente não admitido"); senão `null` |
| `itens_cancelados` | lista de `{item, alinea, no_texto_vigente, marca}`; vazia quando não há |
| `questao` | questão do tema, quando a fonte a traz separada; senão `null` |
| `receita_sha256_texto` | `"padronizar_v1"` |

**Quem for citar precedente vinculante deve usar `conta_como_vinculante`, não `efeito`.** `efeito` diz a força da espécie. `conta_como_vinculante` só é verdadeiro com as três condições:

1. `efeito` é `VINCULANTE`;
2. `texto_tipo` é `TESE` ou `ENUNCIADO`, sem `motivo_sem_tese`;
3. `situacao.convertida` é `vigente` ou `alterado`.

**Item cancelado que ainda está no texto:** com `no_texto_vigente` verdadeiro, o trecho cancelado continua em `texto`. Não o copie.

### Tabela do efeito (`vocabularios/efeito.json`)

| Efeito | Espécies |
|---|---|
| `VINCULANTE` | `ADI`, `ADC`, `ADO`, `ADPF`, `SUMULA_VINCULANTE` e `TEMA_RG` do STF; `TEMA_REPETITIVO` do STJ e do TST; `RESP_RELEVANCIA`; todo `IRDR`; todo `IAC` |
| `OBSERVANCIA` | `SUMULA` do STF e do STJ |
| `ORIENTACAO` | as demais combinações de `conversao_especie.json`, listadas uma a uma |
| `null` | `CONTROVERSIA` e `SIRDR` do STJ; repercussão geral negada; relevância negada |

Espécie sem entrada na tabela é erro, nunca `ORIENTACAO` por omissão.

### De onde vem `questao`

| Origem | Campo da fonte |
|---|---|
| texto do tipo `QUESTAO` | o próprio texto |
| STJ | `questaoSubmetidaAJulgamento` |
| TRF4 | rótulo `Controvérsia:` |
| TRF5 e TJDFT | `questao` |
| Pangea | `documento_pangea.questao` |
| demais | `null`; nunca é extraída do texto |

### Valores de `situacao.rotulo`

Frase para mostrar ao usuário. Vale a primeira que se aplica:

1. "Repercussão geral negada"
2. "Relevância negada"
3. "Cancelado" ou "Superado"
4. "Sem tese firmada", ou "Pendente de publicação" na súmula vinculante ainda não publicada
5. "Vigente, com item cancelado: I e X", com os itens do registro
6. "Julgado: aguardando a publicação do acórdão", nos repetitivos do TST; a tese não conta como vinculante até a publicação
7. "Afetado: julgamento pendente" ou "Suspenso: julgamento pendente"
8. "Revisado", "Alterado" ou "Vigente"
9. "Situação não confirmada"

### Receita `padronizar_v1`

`sha256_texto` é o SHA-256, em UTF-8, do texto depois destes passos (`src/claw_precedentes/padronizacao.py`), nesta ordem:

1. retirar o BOM do começo;
2. normalizar em Unicode NFC;
3. trocar `\r\n` e `\r` por `\n`;
4. retirar os caracteres de controle `U+0000` a `U+0008`, `U+000B`, `U+000C` e `U+000E` a `U+001F`;
5. cortar os espaços das pontas (`strip` do Python).

O campo `texto` traz o texto original, sem esses passos.

### Tese que a fonte declara superada no próprio texto

Quando o texto publicado traz a declaração (por exemplo, "(Tese superada pela decisão…)"), `situacao.convertida` sai como `superado` e o rótulo como "Superado", mesmo que a fonte informe outra situação. `situacao.literal` e `situacao.data` não mudam. Os casos são conferidos um a um, na parte `superados` de `vocabularios/textos_sem_tese.json`, e valem só para aquele texto.

### Relevância negada

Vale se o STJ a informou em qualquer situação já registrada do enunciado, mesmo que depois a situação passe a "Trânsito em Julgado".

## Regras

1. **Versões com erro de extração** (evento `REVISAO_HUMANA`, "erro de extração corrigido") ficam fora de `texto` e de `versoes`. O evento continua no manifesto.
2. **Nada é deduzido.** Situação, tipo de ato, nível e efeito vêm só das tabelas fixas.
3. **Os TXT de `dados/textos/`** têm só o texto oficial, sem cabeçalho.
4. **Exemplo:** `tests/fixtures/exportacao/exemplo_canonico.json`, com dados inventados. Um teste garante que o código e o exemplo têm as mesmas chaves.

## Exportação para o `pandora_96`

Comando `exportar pandora-96`, sob demanda. Formato igual ao da versão 1.0 (um TXT por versão de texto, com cabeçalho YAML), com estas mudanças:

- **`binding_thesis_text`** só vai quando o texto é tese (sem `motivo_sem_tese`) e o efeito não é `null`.
- **`precedent_hierarchy`** fica de fora na repercussão geral negada, com a perda registrada.
- **`source_metadata`** recebe também:
  - da origem: `fonte_nome`, `sitio`, `url_pagina`, `capturado_em`, `capturado_em_brasilia` e `conferido_em`;
  - do uso: `efeito`, `motivo_efeito`, `alcance`, `conta_como_vinculante`, `motivo_sem_tese`, `itens_cancelados` e `rotulo`.
- **Versão anterior de um texto** (`versao_vigente` falso) leva a origem da sua própria captura e nunca conta como vinculante. `conferido_em` e `rotulo` ficam `null`, porque a fonte já não mostra aquele texto.
