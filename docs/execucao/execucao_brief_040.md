# Execução do brief 040 — Classificação do acervo com o gemma4, fora da entrega

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Situação:** seções 1 a 3 prontas, e a prova passou. A classificação do acervo foi interrompida pelo dono (seção 4).

Código no commit `2ecd6b2`; gate verde, 549 testes.

## 1. Entrega sem as respostas da IA

- O arquivo canônico não leva mais eventos `CLASSIFICACAO`. Os outros tipos continuam. O contrato segue `1.1`.
- Arquivo novo: `canonico_20261225-213050.jsonl`, com 10.811 registros e 2.696 vinculantes. `ULTIMA.json` já aponta para ele.
- **Ele não é idêntico ao das 20:52, e não poderia ser.** Aquele já levava os 50 eventos `CLASSIFICACAO` do qwen, de 01/12. Saíram esses 50, e nada mais mudou em nenhum registro.

## 2. Público/privado por tabela

- `area_publico_privado.json` tem os 46 códigos: 16 públicos e 30 privados, pela lista do brief 031.
- Prompt `cls_v2`: igual ao `cls_v1`, sem a pergunta e sem o campo `legal_category_1`.
- O registro traz `"legal_category_1_origem": "tabela"`.

## 3. Prova

| Medida | 50 novos | 50 antigos | 100 somados | Mínimo |
|---|---|---|---|---|
| Área | **92%** (46) | 94% (47) | **93%** (93) | 80% |
| Público/privado | **92%** (46) | 92% (46) | **92%** (92) | 80% |
| Rejeitadas | 1 | 0 | 1 | — |

**Ordem dos fatos:** gabarito enviado às 18:29:28 (commit `2c40c29`). A primeira resposta do `cls_v2` veio depois do commit do código, das 18:31:06.

Com 100 enunciados, 92% é compatível com um acerto real entre cerca de 85% e 96%. O gabarito é do Claude, e nenhum advogado o conferiu.

### Erros

| Enunciado | Modelo | Gabarito | Erro |
|---|---|---|---|
| `TRT12:SUMULA:76` (novo) | trabalho | processo_trabalhista | só público/privado |
| `TRT04:SUMULA:107` (novo) | trabalho | processo_trabalhista | só público/privado |
| `TJSP:SUMULA:161` (novo) | civil_parte_geral | imobiliario | área |
| `TJRJ:IRDR:45` (novo) | previdenciario | tributario | área |
| `TST:OJ:SDI1:398` (novo) | trabalho | previdenciario | as duas |
| `STJ:TEMA_REPETITIVO:310` (novo) | rejeitada: "prescrição", fora da lista | civil_parte_geral | as duas |
| `STJ:SUMULA:275` | trabalho | administrativo | as duas |
| `STJ:TEMA_REPETITIVO:1174` | trabalho | tributario | as duas |
| `STF:TEMA_RG:98` | tributario | constitucional | área |
| `STF:SUMULA:443` | civil_parte_geral | administrativo | só público/privado |
| `TST:OJ:SDC:5` | trabalho | processo_trabalhista | só público/privado |

**Erro mais comum:** o modelo responde `trabalho` onde o assunto é processo do trabalho, contribuição previdenciária, tributo ou administração.

## Gabarito dos 50 enunciados novos

**Escrito e enviado ao repositório antes de qualquer resposta do modelo para eles.** Quem escreveu foi o Claude, lendo cada texto inteiro. Nenhum advogado conferiu.

**Escolha dos enunciados:** os 50 primeiros na ordem do sha256 do `external_id`, sem os 50 da amostra de 01/12. A ordem é a do acervo de hoje. Por isso entra o `TST:TEMA_REPETITIVO:34`, coletado depois daquela amostra.

**Regra**, a mesma do brief 031:

1. Cada enunciado tem um conjunto de áreas aceitáveis, pelo assunto do verbete. A primeira é a principal.
2. A área está certa quando a **primeira** área do modelo está no conjunto.
3. Público/privado está certo quando coincide com o da área principal, pela lista de áreas públicas do brief 031.
4. Rejeitada conta como erro nas duas medidas.

| # | Enunciado | `versao_id` | Áreas aceitáveis | Público/privado |
|---|---|---|---|---|
| 1 | `TST:TEMA_REPETITIVO:34` | 10443 | trabalho / responsabilidade_civil | privado |
| 2 | `STJ:TEMA_REPETITIVO:379` | 1269 | processo_civil | publico |
| 3 | `STJ:TEMA_REPETITIVO:1239` | 2129 | tributario | publico |
| 4 | `TJMG:SUMULA:85` | 7699 | crianca_adolescente / familia | privado |
| 5 | `STF:SUMULA:102` | 4496 | tributario | publico |
| 6 | `STF:SUMULA:74` | 4468 | tributario / constitucional | publico |
| 7 | `STF:SUMULA:276` | 4670 | processo_civil / tributario | publico |
| 8 | `TRT08:SUMULA:37` | 9763 | trabalho | privado |
| 9 | `STJ:TEMA_REPETITIVO:227` | 1117 | tributario / financeiro | publico |
| 10 | `STJ:SUMULA:507` | 2533 | previdenciario | publico |
| 11 | `TRT12:SUMULA:76` | 9338 | processo_trabalhista / trabalho / administrativo | publico |
| 12 | `STF:TEMA_RG:567` | 3996 | administrativo / constitucional | publico |
| 13 | `STJ:CONTROVERSIA:747` | 747 | penal / processo_penal | publico |
| 14 | `STJ:TEMA_REPETITIVO:527` | 1417 | processo_civil / tributario / administrativo | publico |
| 15 | `TJSP:SUMULA:161` | 7021 | imobiliario / contratos / consumidor / responsabilidade_civil / obrigacoes | privado |
| 16 | `TRT15:SUMULA:77` | 7503 | trabalho | privado |
| 17 | `STF:SUMULA:427` | 4821 | processo_civil | publico |
| 18 | `STJ:TEMA_REPETITIVO:437` | 1327 | processo_civil | publico |
| 19 | `TJRJ:IRDR:45` | 8263 | tributario / idoso / processo_civil | publico |
| 20 | `TST:OJ:SDI2:107` | 6148 | processo_trabalhista / processo_civil | publico |
| 21 | `TST:OJ:SDI1T:24` | 5988 | trabalho / previdenciario | privado |
| 22 | `TRT04:SUMULA:107` | 7405 | processo_trabalhista / trabalho / processo_civil | publico |
| 23 | `TST:OJ:SDC:35` | 6232 | sindical / trabalho | privado |
| 24 | `TST:OJ:SDI1:398` | 5942 | previdenciario / tributario | publico |
| 25 | `TRT08:IAC:3` | 9826 | processo_trabalhista / processo_civil | publico |
| 26 | `STF:TEMA_RG:347` | 4252 | administrativo / constitucional | publico |
| 27 | `TST:SUMULA:391` | 5521 | trabalho / constitucional | privado |
| 28 | `TJSP:IAC:5` | 7098 | previdenciario / administrativo / constitucional | publico |
| 29 | `TRT03:SUMULA:7` | 7997 | previdenciario / trabalho | publico |
| 30 | `TJSC:SUMULA:67` | 8752 | consumidor / obrigacoes / responsabilidade_civil / civil_parte_geral | privado |
| 31 | `STJ:TEMA_REPETITIVO:310` | 1200 | civil_parte_geral / obrigacoes / contratos | privado |
| 32 | `TST:TEMA_REPETITIVO:221` | 10630 | trabalho / sindical | privado |
| 33 | `STF:TEMA_RG:1124` | 10241 | tributario / constitucional | publico |
| 34 | `STJ:CONTROVERSIA:609` | 609 | previdenciario | publico |
| 35 | `TRT17:SUMULA:26` | 9966 | trabalho / empresarial | privado |
| 36 | `STF:TEMA_RG:257` | 3792 | administrativo / constitucional | publico |
| 37 | `STF:TEMA_RG:466` | 3988 | previdenciario / contratos | publico |
| 38 | `STF:TEMA_RG:891` | 3606 | tributario / constitucional | publico |
| 39 | `TRF2:SUMULA:31` | 8481 | processo_civil / tributario | publico |
| 40 | `STJ:TEMA_REPETITIVO:435` | 1325 | tributario | publico |
| 41 | `STF:TEMA_RG:300` | 3836 | tributario / constitucional | publico |
| 42 | `TNU:SUMULA:38` | 6813 | previdenciario | publico |
| 43 | `TJPB:IRDR:6` | 9852 | administrativo / processo_civil | publico |
| 44 | `TST:SUMULA:389` | 5519 | trabalho / processo_trabalhista | privado |
| 45 | `STJ:SUMULA:131` | 2909 | administrativo / processo_civil | publico |
| 46 | `TST:SUMULA:435` | 5565 | processo_trabalhista / processo_civil | publico |
| 47 | `TST:TEMA_REPETITIVO:47` | 10456 | trabalho | privado |
| 48 | `STF:SUMULA:53` | 4447 | militar / administrativo | publico |
| 49 | `STJ:CONTROVERSIA:430` | 430 | tributario | publico |
| 50 | `STF:TEMA_RG:798` | 4115 | processo_civil / constitucional | publico |

## 4. Acervo

**Interrompido por ordem do dono em 25/12/2026.** O Claude Code desenvolve e testa o software; tarefa rotineira é feita pelo software aprovado, fora do Claude Code.

- **Parou em:** 563 de 10.699 respondidos (546 aceitos e 17 rejeitados), já com os 100 da prova. Faltam 10.136.
- **Banco:** íntegro, e nenhuma linha antiga mudou. A execução interrompida ficou sem registro de fim, porque o programa foi encerrado no meio.
- **Memória:** a vez foi devolvida ao porteiro.
- **Não feito:** contagens por área e por tribunal, os 20 casos que mais destoam e o aceite 4 (exportação "sem mudança" depois do acervo).
- **Para continuar, fora do Claude Code:** o comando pula o que já foi respondido. Sem a vez na memória, sai com o código 3; a repetição automática não existe no software.

```
caffeinate -i uv run python -m claw_precedentes.cli classificar acervo
```

## Decisões tomadas sem o dono

1. **O freio está no código.** Com mais de 15% de rejeitadas nas primeiras 500 respostas do modelo com este prompt, `classificar acervo` para com o código 4 e não volta a andar sozinho. As 100 da prova entram nessa conta, porque fazem parte do acervo.
2. **O arquivo canônico das 21:14 ficou**, porque está registrado na tabela `entrega`.
3. **Os pares dos 50 novos** estão em `dados/relatorios/amostra_prova_brief_040.json`, fora do git, no formato que `--do-relatorio` lê.
