# Execução do brief 036 — Exportação com origem completa, efeito e entrega semanal

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7).

**Resultado:** o contrato 1.1 está pronto, e as exportações reais foram geradas.

- **Origem:** os 10.484 registros dizem fonte, site, endereço, data e hora de coleta. Nenhum ficou sem.
- **Efeito:** todos os números do brief bateram.
- **Entrega semanal:** a segunda execução de `exportar canonico --se-mudou` não gerou arquivo.
- **Gate:** verde (499 testes).

| Commit | Conteúdo |
|---|---|
| `8482c66` | `efeito.py`, `efeito.json`, exportação 1.1, `--se-mudou`, `coleta_semanal.sh` e testes |

## Arquivo novo para os outros projetos

| Projeto | O que ler |
|---|---|
| `trf6` e `pet_sint` | `dados/exportacoes/ULTIMA.json`, que aponta o arquivo mais novo; hoje, `dados/exportacoes/canonico_20261225-163151.jsonl` |
| `pandora_96` | `dados/exportacoes/pandora_96_20261225-163152/` |

- **Contrato:** `docs/contrato_exportacao_v1_1.md`.
- **Exportação antiga do `pandora_96`** (`pandora_96_20261201-201039/`): recebeu o aviso `NAO_IMPORTAR.txt` e não foi apagada.

## Fase 1 — Proposta

```python
# efeito.py
def efeito_de(especie, court_name, situacao_literal, campos_fonte) -> Efeito
def relevancia_negada(situacao_literal) -> bool
def alcance_de(court_name) -> dict[str, str]
def conta_como_vinculante(efeito, texto_tipo, motivo_sem_tese, situacao_convertida) -> bool
def rotulo_da_situacao(especie, literal, convertida, campos_fonte, motivo_sem_tese, itens) -> str
# exportacao.py
def em_brasilia(momento_utc) -> str | None
def questao_de(court_name, fonte_id, texto, texto_tipo, campos_fonte) -> str | None
def exportar_canonico(conexao, pasta_dados, agora=None, se_mudou=False) -> Resultado
```

## Fase 2 — Crítica

1. **Versões antigas no `pandora_96`.** Pela primeira vez há enunciados com mais de uma versão válida (18, todos do STJ). O código da 1.0 daria à versão antiga o endereço da nova. Agora cada versão leva a origem da sua própria captura, e só a vigente pode contar como vinculante.
2. **Arquivo pela metade.** Outros projetos leem a pasta a qualquer hora. O arquivo é gravado com nome provisório e só depois recebe o nome final.
3. **Arquivo apagado.** Se o arquivo da última entrega não existe mais, `--se-mudou` gera outro, mesmo sem mudança.
4. **Endereço-modelo.** A ficha de algumas fontes guarda endereço com marcador (`sumula.php?nsul=<n>`). Isso não é página que se abra, e `url_pagina` o ignora.

## Fase 5 — Certificação

### Números do efeito

Só nos 10.444 registros que já existiam em 01/12/2026:

| Medida | Esperado | Medido |
|---|---|---|
| `VINCULANTE` | 3.521 | 3.521 |
| `OBSERVANCIA` | 1.412 | 1.412 |
| `ORIENTACAO` | 4.182 | 4.182 |
| Efeito nulo | 1.329 | 1.329 |
| `conta_como_vinculante`, com os textos de 01/12 | 2.458 | 2.458 |
| `conta_como_vinculante`, com os textos de hoje | — | 2.468 |

**As 10 diferenças vêm de publicação nova do STJ.** Os temas repetitivos 1080, 1180, 1322, 1362, 1370, 1412, 1423, 1427, 1431 e 1471 ganharam tese ou mudaram de situação depois de 01/12.

No acervo todo, com os 40 temas novos do STJ:

| Medida | Registros |
|---|---|
| `VINCULANTE` | 3.560 |
| `OBSERVANCIA` | 1.412 |
| `ORIENTACAO` | 4.182 |
| Efeito nulo | 1.330 |
| `conta_como_vinculante` | 2.478 |

### Exportações

| Medida | Canônica | `pandora_96` |
|---|---|---|
| Enunciados | 10.484 | 9.505 (9.523 arquivos) |
| Sem fonte, site, endereço ou data | 0 | 0 |
| Fora da exportação | — | 868 sem `legal_case_type` e 111 sem texto |
| Tese vinculante indevida | — | 0 |

**Compatibilidade com a 1.0**, comparando com o arquivo de 01/12/2026: nenhuma chave sumiu e nenhum valor antigo de `origem` mudou nos textos iguais.

### Dez registros conferidos contra a captura

Sorteio com semente fixa, um por tribunal. Em todos, a impressão digital do arquivo capturado, o endereço e a conversão de hora (refeita com o comando `date` do sistema) conferem.

| Registro | Fonte | Coletado em (Brasília) | Texto |
|---|---|---|---|
| `TRT05:SUMULA:53` | Pangea | 01/12/2026 16:17:17 | confere |
| `TJCE:SUMULA:1` | portal.tjce.jus.br | 01/12/2026 16:04:20 | confere |
| `TNU:TEMA_REPETITIVO:354` | www.cjf.jus.br | 01/12/2026 02:34:45 | confere |
| `TJPB:IRDR:5` | www.tjpb.jus.br | 01/12/2026 16:25:14 | confere |
| `TRF5:IRDR:8086886720224050000` | arquivos.trf5.jus.br | 01/12/2026 15:36:14 | confere, sem o cabeçalho de página |
| `TRU2:SUMULA:2` | www.trf2.jus.br | 01/12/2026 15:42:02 | confere |
| `TRU6:TESE:16` | portal.trf6.jus.br | 01/12/2026 15:46:25 | confere |
| `TRT02:TESE:22` | Pangea | 01/12/2026 04:20:54 | confere |
| `TRT19:SUMULA:2` | Pangea | 01/12/2026 16:36:46 | confere |
| `TRU5:TESE:86191820224058100` | jef.trf5.jus.br | 01/12/2026 15:46:22 | confere |

No registro do TRF5, o cabeçalho "LEVANTAMENTO DO QUANTITATIVO DE IRDRs" cai no meio do item no PDF. A regra aprovada `trf5_v1` o retira.

**Não testado de ponta a ponta:** o `coleta_semanal.sh` inteiro, que leva cerca de uma hora. A sintaxe e a ordem dos comandos foram conferidas, e `exportar canonico --se-mudou` rodou sozinho no banco real.

## Observações para o dono

1. **Três registros contam como vinculantes e não deveriam:** `TRT08:IRDR:11`, `TJDFT:IRDR:5` e `TRT03:IRDR:10` (só o item 2). A pergunta está no relatório do brief 035.
2. **`url_pagina` é `null` em 5.958 registros:** STJ (temas e súmulas), STF (súmulas e temas sem tese), Pangea, TJSP (PDFs) e TJRJ. A ficha dessas fontes não tem o campo `pagina`. O endereço da coleta está em `url`.
3. **`questao` fica `null` em fontes que a trazem separada**, porque o brief fecha a lista: TNU (402 temas), TJRJ, TJAM e TJPR. Incluí-las é simples, se o dono quiser.
4. **`TRT12:SUMULA:59`, `TRT12:SUMULA:108` e `TRT17:SUMULA:21`** saem com o rótulo "Vigente, com item cancelado", pela ordem do brief, embora o Pangea não informe a situação delas.
5. **`STJ:TEMA_REPETITIVO:1403`** tem tese publicada, mas o STJ mudou a situação para "Relevância reconhecida". Sai como "Afetado: julgamento pendente" e não conta como vinculante.

## Como instalar a coleta semanal (dono)

A partir de agora, a coleta semanal também gera o arquivo novo quando há mudança. O agendamento ainda não está instalado neste computador. Os comandos rodam no Terminal, dentro da pasta do projeto.

**1. Criar a pasta de log e o agendamento a partir do modelo.**

```
mkdir -p dados/logs
sed -e "s|__PROJETO__|$(pwd)|g" -e "s|__UV_DIR__|$(dirname "$(command -v uv)")|g" config/launchd/com.claw_precedentes.coleta.plist.exemplo > ~/Library/LaunchAgents/com.claw_precedentes.coleta.plist
```

**2. Ligar.** A coleta passa a rodar todo domingo às 3h.

```
launchctl load ~/Library/LaunchAgents/com.claw_precedentes.coleta.plist
```

**3. Testar agora (opcional).** Leva cerca de uma hora. O andamento fica em `dados/logs/coleta_semanal.log`.

```
launchctl start com.claw_precedentes.coleta
```

**Para desligar:**

```
launchctl unload ~/Library/LaunchAgents/com.claw_precedentes.coleta.plist
```

## Como definir o destino da cópia de segurança (dono)

Em `config/config.toml`, acrescente a linha abaixo com a pasta escolhida, de preferência em outro disco. Ela precisa ficar **antes** da linha `[intervalo_por_dominio."www.tst.jus.br"]`; depois dela, a chave seria lida como parte daquele bloco e ignorada.

```
destino_copia = "/Volumes/NOME_DO_DISCO/copias_claw_precedentes"
```

Depois, teste:

```
uv run python -m claw_precedentes.cli copia-seguranca
```

## Decisões tomadas sem o dono

1. **Versão antiga nunca conta como vinculante** no arquivo do `pandora_96`, e leva a origem da sua própria captura.
2. **Gravação com nome provisório** e geração de novo se o arquivo da última entrega sumiu.
3. **`ULTIMA.json` traz só o nome do arquivo**, que está na mesma pasta. Assim não depende de caminho da máquina.
4. **`--se-mudou` com `pandora-96` é recusado**, porque esse arquivo continua sob demanda.
5. **Contagens por efeito** foram acrescentadas ao registro de `entrega`.
