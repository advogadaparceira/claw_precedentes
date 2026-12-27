# Brief 048 — Planilha oficial do STF e primeiras decisões de curadoria do dono

**Projeto:** `claw_precedentes` · **Data:** 2026-12-27 · **Depende de:** brief 045
**Ordem:** executar **antes** do brief 047
**Situação na fila:** `aguardando: aprovação do dono`

## Objetivo

1. Usar a planilha de repercussão geral que o STF permite exportar: tese, situação e suspensão nacional de cada tema.
2. Aplicar a regra do dono: IRDR e IAC de TJ, TRF e TRT só vinculam depois do trânsito em julgado.
3. Deixar de contar como vinculante a tese do STJ que o STF contrariou.
4. Corrigir os casos que o dono conferiu na página de curadoria.

## Decisões do dono

| Assunto | Decisão (27/12/2026) |
|---|---|
| IRDR e IAC de segundo grau | "só há força vinculante após o trânsito em julgado ou se houver expressa decisão interlocutória dando a força vinculante ao acórdão" |
| Teses julgadas que não contavam | Reconhecer as frases; contam as que cumprem a regra acima |
| IRDR 7 do TJAM | Teses 1, 2, 3 e 5 válidas; tese 4 excluída |
| TRT9 | Buscar a Tese Jurídica Prevalecente 6 e ligá-la ao IRDR 20 |

## Por que

Medido em 27/12/2026, com `canonico_20261226-235733.jsonl` e a planilha exportada no mesmo dia:

- **A planilha é confiável.** Tem 1.511 temas; o banco tem 1.510 e falta o 1511. Dos 1.317 temas com tese dos dois lados, 1.306 têm texto igual na leitura. Nos outros 11, a diferença é de forma: cinco têm palavras coladas no site do STF (35, 356, 895, 1010 e 1321), e seis vêm cortados perto de 4.000 caracteres na planilha (533, 966, 976, 987, 1031 e 1234).
- **Dez temas sem tese no banco têm a tese na coluna "Decisão julgamento tema"**: 118, 843, 936, 1016, 1218, 1308, 1310, 1324, 1382 e 1451. A coluna "Tese" deles está vazia no próprio STF.
- **O site continua recusando o programa.** A planilha chega pela mão do dono.
- **Sete teses do STJ contam como vinculantes e contrariam o STF:** 110, 117, 369, 634, 652, 982 e 999.
- **154 dos 514** IRDR e IAC de segundo grau contam sem informação de trânsito.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_035.md`, `execucao_brief_045.md` e `execucao_brief_046.md`
3. `src/claw_precedentes/efeito.py`, `leitura.py`, `exportacao.py`, `qualidade.py` e `fontes/stf_temas_sem_tese.py`
4. `docs/contrato_exportacao_v1_1.md`

## Escopo

**Criar:**

- `src/claw_precedentes/fontes/stf_planilha_rg.py`
- `src/claw_precedentes/vocabularios/efeito_concedido.json`, `superados_pelo_stf.json` e a tabela de situação da planilha
- `docs/contrato_exportacao_v1_2.md`
- testes e uma planilha sintética em `tests/fixtures/`
- `docs/execucao/execucao_brief_048.md`

**Alterar:**

- `cli.py`, `config.py`, `efeito.py`, `leitura.py`, `registro.py`, `exportacao.py`, `qualidade.py` e `verificacao/suspeitas.py`, só no que este brief pede
- vocabulários de situação
- `pyproject.toml` e `uv.lock`, se for preciso uma biblioteca para ler `.xlsx`
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

**Documento canônico, autorizado só neste ponto:** plano, seção 5, linha dos dados abertos do STF: a planilha é exportada à mão pelo dono e lida pelo programa.

Se faltar arquivo nesta lista, pode alterá-lo; registre no relatório.

## Fora do escopo

- Baixar a planilha automaticamente ou contornar o bloqueio do STF.
- Alterar o `pandora_96` ou a planilha do dono.
- Aplicar a regra do trânsito a STF, STJ e TST.
- Os demais itens da página de curadoria, ainda sem resposta.
- Agendamento.

## Especificação

### 1. Ler a planilha do STF

**Comando:** `coletar stf-planilha-rg --arquivo <caminho.xlsx>`. Sem `--arquivo`, usa o mais novo de `dados/entrada/stf/`. Na rodada do dono, se não houver arquivo novo, o passo é pulado sem contar como falha.

- O original é guardado como captura, com impressão digital, data e hora. Origem: "STF, planilha de repercussão geral exportada do painel pelo dono". `sitio`: o do painel do STF, confirmado com o dono ou na documentação; se não der para confirmar, "STF, arquivo entregue pelo dono".
- Colunas lidas pelo nome. Coluna obrigatória ausente, tema repetido ou menos temas que na última leitura: não grava nada e avisa.
- `_x000D_` é quebra de linha do Excel, não texto.
- Campo com 3.990 caracteres ou mais é tratado como cortado: nunca substitui texto inteiro nem é gravado como tese.

**Tese, nesta ordem:**

1. coluna "Tese", quando preenchida;
2. coluna "Decisão julgamento tema": o trecho **entre aspas** logo depois de "seguinte tese" ou "Foi fixada a seguinte tese". O código copia letra por letra, da aspa de abertura à de fechamento que antecede "Tudo nos termos", "Redigirá o acórdão", "Plenário" ou o fim. Aspas internas não encerram o trecho. Sem fechamento claro, não grava. Sem IA.

**O que muda no banco:**

- Os 10 temas ganham versão nova, `texto_tipo = TESE`. A questão anterior continua guardada.
- Os Temas 35, 356, 895, 1010 e 1321 ganham versão nova só com as palavras separadas. Condição: sem espaços, os dois textos são idênticos.
- Tese igual à do banco: só atualiza a data de conferência.
- Tese diferente em palavra: vira `DIVERGENCIA`, sem troca automática.
- O Tema 1511 entra como novo.

**Situação:** converter por tabela as colunas "Situação repercussão geral" e "Situação Processo Paradigma".

- "mérito pendente" passa a "Repercussão geral reconhecida, mérito pendente".
- Conta como vinculante com tese e acórdão de mérito publicado ou trânsito em julgado. Esperado: entram 936, 1308 e 1382.
- **Temas 155, 309, 533, 858, 1071 e 1412:** a planilha diz só "Mérito julgado", e o banco os conta. Não tirar agora. Marcar "publicação do acórdão a conferir" e listar no relatório.
- **Tema 63:** a lista de teses do STF e a planilha do STF divergem. Manter como está, com `DIVERGENCIA` e aviso "fontes do STF divergentes".
- **Tema 38:** a planilha e o STF dizem "Cancelado"; corrigir o rótulo.

**Suspensão nacional:** gravar evento `SUSPENSAO` com situação e data, e o fim dela quando houver. Conferência: 22 vigentes, 14 delas em tema com mérito pendente.

### 2. Trânsito em julgado no segundo grau

- IRDR e IAC de TJ, TRF e TRT contam como vinculantes só quando a situação da fonte informa o trânsito, ou quando estiverem em `efeito_concedido.json`, que começa vazio e guarda processo, data, link e trecho da decisão.
- Os demais julgados saem como "Julgado, sem trânsito em julgado", com a tese e com o motivo.
- "Tese firmada e arquivado definitivamente" e frases parecidas **não** são tomadas como trânsito. Listar no relatório com contagem.
- "Transito em Julgado", sem acento, e as frases do TJPB, TRT7, TRT11, TRT12, TRT18, TRT20 e TRT24 passam a ser reconhecidas. A frase tem de tratar do próprio incidente: trânsito de outro processo citado não vale.
- **Esperado:** de 514 para cerca de 367, com 154 saídas e cerca de 7 entradas. Diferença explicada caso a caso.

### 3. Tese do STJ contrariada pelo STF

- O arquivo do STJ traz `numeroRepercussaoGeralSTF`. Usar esse campo para ligar os temas, com evento `LIGACAO`. São 228 ligações em temas que contam hoje; em 101, o STF já julgou o mérito.
- `superados_pelo_stf.json` começa com sete, cada um com o tema do STF e a data: 110 (608), 117 (116), 369 (1016), 634 (118), 652 (941), 982 (1095) e 999 (1102).
- **Antes de aplicar, reler os dois textos inteiros de cada par.** Se a contradição não for clara, tirar da lista e registrar. Nos Temas 110 e 999, registrar também que o STF modulou os efeitos.
- Os confirmados deixam de contar como vinculantes e saem como "Contrariado pelo STF, Tema N". O texto do STJ não muda.
- **Os outros pares** ganham só o aviso "há tema do STF sobre a mesma questão". O Claude Code lê os 101 pares e lista no relatório os que parecem contrários, com os dois trechos. Os Temas 303 e 304 (STF 284 e 285) entram nessa leitura. Nada além dos sete muda sem o dono.

### 4. Casos conferidos pelo dono

- **TJAM, IRDR 7:** marcar o item 4 em `itens_cancelados`, com o motivo publicado pelo tribunal. Situação "Julgado, sem trânsito em julgado".
- **TRT9, IAC 2, e TJRJ, IAC 8:** texto que não é tese; entram na regra de `textos_sem_tese.json`.
- **TRT9, IRDR 20:** segue com o trânsito. Ligar à Tese 6 ("superada") e à Súmula 59 ("Revogada"), que passam a ter essas situações convertidas. Conferir o texto, com um acesso, no endereço enviado pelo dono: `https://www.trt9.jus.br/bancojurisprudencia/api/v1/jurisprudencia/pdf-completo?tribunal=TRT9&listaTipo=DECISOES_IRDR`. Se o `robots.txt` proibir, não acessar e registrar.

### 5. Entrega

Contrato 1.2, só com campos novos, sem mudar os existentes:

- `suspensao_nacional`: situação e data;
- `prevalece`: identificador do tema do STF que contraria o enunciado, ou nulo;
- `temas_relacionados`: temas do STF ou STJ ligados pela fonte;
- `motivo_nao_vinculante`: frase curta, quando houver tese e ela não contar.

O exemplo do contrato e os testes acompanham. Verificar se `trf6` e `pet_sint` leem o arquivo por versão exata; se lerem, registrar como aviso ao dono, sem alterar os projetos.

### 6. Reflexo no brief 047

A regra das duas fontes passa a valer só para os Temas 266, 950, 1348 e 1507. Atualizar a linha dele na fila com essa observação.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, com testes de: tese na coluna própria, tese dentro da decisão, aspas internas, texto cortado, `_x000D_`, coluna ausente, tema a menos, palavra colada, trânsito com e sem acento, trânsito de outro processo, tema contrariado pelo STF e item excluído.
2. Os 10 temas saem com tese. O 1016 termina em "situações consolidadas".
3. Tabela do total de vinculantes, hoje 2.782: entradas e saídas por motivo, com os identificadores.
4. Os sete pares do STJ e do STF, com os dois trechos lado a lado e a conclusão.
5. Lista dos demais pares que parecem contrários, para o dono.
6. Nenhuma linha antiga do banco mudou. Segunda leitura da mesma planilha não grava nada novo.
7. `exportar canonico --se-mudou` e `qualidade` rodados uma vez, no fim.

## Execução

Modo automático (`AGENTS`, seção 7), em 5 fases, depois da aprovação do dono. O dono coloca a planilha em `dados/entrada/stf/` antes; sem ela, as seções 2 a 4 são executadas, e a seção 1 fica aguardando o arquivo.

## Recomendação de execução

**Claude Opus.** As seções 2 e 3 decidem o que conta como vinculante.
