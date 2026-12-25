# Execução do brief 038 — Troca do modelo local para o gemma4

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Resultado:** o `gemma4:12b-mlx` passou na etapa A: **86% na área e 82% em público/privado**, contra o mínimo de 80%. A etapa B não foi necessária. O acervo não foi classificado: falta a decisão do dono.

**Um item do aceite não foi atendido:** a exportação mudou (ver "Pergunta ao dono").

Código no commit `dc645c5`. A primeira tentativa, no mesmo dia, parou porque a cópia exata do cliente do porteiro reprovava no teste de guarda. O brief 039 abriu a exceção.

## Medição

Mesmos 50 enunciados, mesmo prompt (`cls_v1`) e mesmo gabarito do brief 031. Só o modelo mudou.

| Medida | qwen2.5:7b | gemma4:12b-mlx (etapa A) | Etapa B |
|---|---|---|---|
| Área, sobre os 50 | 60% (30) | **86% (43)** | não rodou |
| Público/privado, sobre os 50 | 52% (26) | **82% (41)** | não rodou |
| Área, sobre as respondidas | 62% | 91% | — |
| Público/privado, sobre as respondidas | 54% | 87% | — |
| Rejeitadas | 2 | 3 | — |
| Tempo por enunciado (mediana) | 4,4 s | 1,4 s | — |

### Erros do gemma4

| Erro | Enunciados |
|---|---|
| Área: usou `trabalho` no lugar de administrativo, tributário e processo do trabalho | `STJ:SUMULA:275`, `STJ:TEMA_REPETITIVO:1174`, `TRT08:SUMULA:31` |
| Área: usou `tributario` no lugar de constitucional ou financeiro | `STF:TEMA_RG:98` |
| Só público/privado | `TRT18:SUMULA:8`, `STJ:SUMULA:464`, `TST:PRECEDENTE_NORMATIVO:39`, `TRT08:IRDR:21` |
| Rejeitada: o trecho citado não está no texto | `TST:OJ:SDI1:326`, `TST:OJ:SDI1:286` |
| Rejeitada: respondeu "público", com acento, fora do vocabulário | `TST:SUMULA:153` |

### Até onde o número vale

- **A margem é larga.** Com 50 enunciados, 82% é compatível com um acerto real entre cerca de 69% e 90%; e 86%, entre cerca de 74% e 93%.
- **O gabarito foi escrito pelo Claude** no brief 031, antes de ver as respostas. Nenhum advogado o conferiu.
- **Rejeitadas:** 3 em 50. No acervo, seriam cerca de 640 enunciados sem classificação.

## Tempo estimado do acervo

**Cerca de 4 horas** para 10.699 textos, a 1,4 s cada, com a memória livre. Se outro projeto pedir a vez, o programa a devolve entre um item e outro e continua depois. Nenhum texto passa de 11.094 caracteres, e a leitura inteira foi provada até 24.301.

## Pergunta ao dono

**A exportação deve levar o histórico da classificação por IA?**

- O aceite 7 esperava "sem mudança" em `exportar canonico --se-mudou`. Foi gerado `canonico_20261225-211425.jsonl`, e `ULTIMA.json` já aponta para ele.
- **Motivo:** o campo `eventos` do contrato 1.1 traz todos os eventos do enunciado, inclusive os `CLASSIFICACAO`. Isso já acontecia com os 50 do qwen desde 01/12. Agora são 100.
- **Efeito hoje:** nenhum outro campo mudou, em nenhum dos 10.811 registros. A exportação do `pandora_96` não traz esses eventos.
- **Efeito se o acervo for classificado:** `trf6` e `pet_sint` receberiam a classificação dentro de `eventos`, sem ela ter sido liberada para entrega.

Opções:

- **(a) Tirar os eventos `CLASSIFICACAO` da exportação (recomendada).** Um brief curto altera `exportacao.py` e o contrato. Deve vir antes de classificar o acervo.
- **(b) Deixar como está.** O contrato já promete todos os eventos, e quem lê precisa ignorá-los.

`exportacao.py` está fora do escopo deste brief, e por isso não foi alterado.

## Aceite

| # | Item | Resultado |
|---|---|---|
| 1 | Gate | verde, 545 testes |
| 2 | Testes com respostas falsas | todos os casos do brief |
| 3 | `qwen` ou `11435` em `src/`, `scripts/` e `config/` | nenhuma ocorrência |
| 4 | Prova real nos três tamanhos | aprovada |
| 5 | Mesmos 50 pares de 01/12 | sim, por `--do-relatorio` |
| 6 | Linhas antigas do banco | intactas em todas as tabelas; as 48 do qwen continuam |
| 7 | Exportação "sem mudança" | **não**: 50 eventos novos em `eventos` |
| 8 | `porteiro fila` sem este projeto ao fim | sim |

### Prova real (`scripts/provar_gemma4.py`)

| Caracteres | Tokens lidos | Caracteres por token | Códigos |
|---|---|---|---|
| 6.246 | 1.564 | 3,99 | certos |
| 12.235 | 3.053 | 4,01 | certos |
| 24.301 | 6.188 | 3,93 | certos |
| 24.301, repetido | 6.188 | 3,93 | certos |

O maior número foi 4,01, abaixo de 5: o divisor 6 fica. A repetição mostra que a contagem não cai quando o Ollama reaproveita o texto anterior.

Rodar a amostra uma segunda vez não chamou o modelo: 50 já feitos, 0 faltando.

## Para o porteiro_local

Este projeto saiu da porta 11435 e usa só a **11434**, com o `gemma4:12b-mlx`, pelo `porteiro_cliente.py` 0.4.0. O mapa de portas do `INTEGRACAO.md` ainda o lista na 11435, e a mudança é feita lá. O `CLAUDE.md` global do dono tem a mesma lista.

## Decisões tomadas sem o dono

1. **O arquivo `canonico_20261225-211425.jsonl` ficou.** Ele é válido e está registrado na tabela `entrega`.
2. **"Público" com acento continua rejeitado.** Aceitar a variante depois de ver o resultado mudaria a medição.
3. **A constante do divisor se chama `DIVISOR_DE_LEITURA`.** O nome com "token" seguido de sinal de igual reprovava na busca por segredo do teste de guarda.
4. **`classificar` perdeu a opção `--lote`.** A vez agora é por rodada, com devolução entre um item e outro.
