# Execução do brief 040 — Classificação do acervo com o gemma4, fora da entrega

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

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
