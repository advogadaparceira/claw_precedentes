# Execução do brief 041 — Rotina completa pelo software, fora do Claude Code

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Resultado:** o software coleta, exporta, copia, classifica, confere e avisa sozinho. Falta o dono instalar o agendamento (fim deste relatório).

Código no commit `d6aa50c`; gate verde, 584 testes.

## O que foi feito

| Parte | Como ficou |
|---|---|
| Repetição automática | sem a vez, `classificar acervo` espera 10 minutos e tenta de novo, até somar 8 horas de espera; depois sai com o código 3 |
| Segunda tentativa | cada rejeitada do `cls_v2` ganha uma, e só uma, como `cls_v2_r2`, depois da fila principal |
| Interrupção | Ctrl+C ou encerramento grava o fim como interrompida, com as contagens, e devolve a vez |
| Relatório | comando `qualidade`: `.md` de uma tela (41 linhas hoje) e `.json` completo |
| Rodada semanal | coleta, exportação, cópia, classificação e relatório, com trava, `caffeinate` e aviso do macOS |
| Instalação | `scripts/agendamento.sh` com `instalar`, `estado`, `rodar-agora` e `remover` |

## Testes reais, nos limites do brief

| Teste | Resultado |
|---|---|
| `classificar acervo --maximo 20`, encerrado no meio | 8 respondidos; código 130; fim gravado; vez devolvida |
| `classificar acervo --maximo 5` | continuou de 571; 4 aceitos e 1 rejeitado; nenhum texto repetido |
| `qualidade` | menos de 1 segundo; contagens iguais às da consulta direta |

Os textos respondidos foram 13 no total.

## Aceite

| # | Item | Resultado |
|---|---|---|
| 1 | Gate | verde |
| 2 | Testes com respostas falsas | todos os casos do brief; os dois scripts são executados de verdade, com programas falsos em volta |
| 3 | Limites e registro de fim | sim |
| 4 | `qualidade` igual ao banco | sim: 10.811 enunciados, 576 respostas, 558 classificados, 18 rejeitados |
| 5 | Exportação | "sem mudança" |
| 6 | Linhas antigas do banco | intactas |
| 7 | Comandos do dono | no fim |

## O que não foi testado

- **O agendamento no macOS de verdade.** Os testes usam um `launchctl` falso. A primeira prova real é o `instalar` seguido do `rodar-agora`, pelo dono.
- **O aviso na tela.** O macOS pode pedir permissão, ou não mostrar, na primeira vez. O resultado também aparece em `estado`.
- **A segunda tentativa com o modelo real.** Ela só começa quando a fila principal acaba.

## Situação do banco hoje, pelo relatório novo

`ATENÇÃO: 3 pontos`:

- 116 das 119 fontes estão sem coleta há mais de 14 dias;
- 10.141 textos estão sem classificação;
- há 15 casos suspeitos de área, todos do STF.

Pela lista, os casos suspeitos são assuntos raros naquele tribunal, e não erros evidentes: `bancario`, `ambiental`, `securitario`. A regra do 1% ficará mais útil com o acervo completo.

## Decisões tomadas sem o dono

1. **As 8 horas contam só o tempo de espera**, e não o de trabalho. Com o limite sobre o total, o acervo poderia ser cortado no meio com a memória livre.
2. **A interrupção é gravada como `ERRO`**, com o texto "interrompida". O banco só aceita quatro fases, e criar outra exigiria migração.
3. **Recusado duas vezes e caso suspeito só viram ponto de atenção quando são novos.** São permanentes: contados toda semana, o relatório nunca diria `TUDO CERTO`. As listas aparecem sempre.
4. **Passo que falhou na rodada também vira ponto**, pela opção `--passo-com-falha`. Sem isso, o aviso poderia dizer `TUDO CERTO` depois de uma cópia que falhou.
5. **Ollama fechado não conta como falha da rodada** (código 5). Aparece como ponto no relatório.
6. **A segunda tentativa vale só para o acervo.** A amostra mede o acerto da primeira.
7. **O comando `situacao` saiu do script semanal.** O relatório de qualidade o substitui ali; o comando continua existindo.
8. **`--maximo` conta as duas tentativas.**

## Comandos do dono

**1. Instalar.** Uma vez só. Liga a rodada de todo domingo às 3h e mostra a data da próxima:

```
cd ~/github/claw_precedentes && ./scripts/agendamento.sh instalar
```

**2. Rodar agora.** Coleta tudo e termina de classificar o acervo. Só a classificação leva de 4 a 11 horas, conforme o uso da memória por outros projetos. Pode fechar o Terminal; deixe o Mac na tomada, com a tampa aberta e o Ollama ligado:

```
cd ~/github/claw_precedentes && ./scripts/agendamento.sh rodar-agora
```

**3. Ver como está.** Diz se está ligado, quando rodou e como terminou:

```
cd ~/github/claw_precedentes && ./scripts/agendamento.sh estado
```

**Para desligar tudo:**

```
cd ~/github/claw_precedentes && ./scripts/agendamento.sh remover
```

**Cópia de segurança:** fica pulada até `destino_copia` ser definido em `config/config.toml`. A linha deve ficar antes da primeira linha que começa com `[`:

```
destino_copia = "/Volumes/NOME_DO_DISCO/copias_claw_precedentes"
```
