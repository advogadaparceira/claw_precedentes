# Brief 041 — Rotina completa pelo software, fora do Claude Code

**Projeto:** `claw_precedentes` · **Data:** 2026-12-25 · **Depende de:** brief 040
**Origem:** decisão do dono em 25/12/2026: o Claude Code desenvolve e testa; manter o banco completo e com qualidade é tarefa do software
**Situação na fila:** `aguardando: aprovação do dono`

## Objetivo

O software coleta, classifica, confere e avisa sozinho, sem Claude. O dono instala com um comando e recebe um aviso no fim de cada rodada.

## Por que

Situação conferida no banco em 25/12/2026, depois da parada:

- 563 de 10.699 textos respondidos: 546 aceitos e 17 rejeitados. O banco está íntegro.
- **Sem a vez na memória, o programa sai** e precisa ser chamado de novo.
- **Rejeitado fica sem classificação para sempre**, porque conta como feito. No ritmo atual, de 3%, seriam cerca de 320 textos. Dos 17, 10 têm trecho que não bate com o texto e 7 têm área fora da lista, como `seguritario` no lugar de `securitario`.
- **Enunciado novo não é classificado:** a coleta semanal não chama a classificação.
- **A execução interrompida ficou sem registro de fim.**
- **Não há relatório de qualidade** feito pelo programa.
- **A coleta semanal ainda não está instalada**, e a instalação exige vários comandos.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_036.md` e `execucao_brief_040.md`
3. `src/claw_precedentes/classificacao.py`, `situacao.py`, `execucao.py` e o comando `classificar` em `cli.py`
4. `scripts/coleta_semanal.sh` e `config/launchd/`

## Escopo

**Criar:**

- `src/claw_precedentes/qualidade.py`
- `scripts/agendamento.sh`
- `tests/test_qualidade.py` e `tests/test_agendamento.py`
- `docs/execucao/execucao_brief_041.md`

**Alterar:**

- `src/claw_precedentes/classificacao.py`, `execucao.py`, `config.py` e `cli.py`
- `scripts/coleta_semanal.sh`
- `config/config_exemplo.toml` e `config/launchd/com.claw_precedentes.coleta.plist.exemplo`
- os testes dos módulos acima
- `AGENTS_claw_precedentes.md`: só a regra da seção 7 deste brief
- `docs/plano_claw_precedentes_v4_2026-11-28.md`: só a descrição da rodada periódica
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- **Classificar o acervo pelo Claude Code.**
- Instalar o agendamento. Quem instala é o dono.
- Entregar a classificação a outro projeto.
- Mudar o prompt `cls_v2`, o modelo ou a tabela de público/privado.
- Alterar ou apagar linha do banco.

## Especificação

### 1. Repetição automática

- `classificar acervo`, sem a vez na memória, espera e tenta de novo sozinho.
- Configuração, em `[classificacao]`: `espera_min = 10` e `limite_horas = 8`. Passado o limite, sai com o código 3 e diz quantos faltam.
- Vale também quando o porteiro pede a vez de volta no meio da rodada.
- `amostra` continua sem repetição.
- Opção nova `--maximo N`: responde no máximo N textos. Serve para teste pontual.

### 2. Segunda tentativa para os rejeitados

- Depois da fila principal, cada rejeitado do `cls_v2` ganha **uma** segunda tentativa, com `prompt_versao` igual a `cls_v2_r2`.
- O prompt é o `cls_v2` com uma frase no fim, que diz o motivo da recusa e repete a regra que falhou: copiar o trecho letra por letra ou usar só as áreas da lista.
- A validação é a mesma. O programa não corrige a resposta nem aproxima a palavra da lista.
- Quem falhar de novo fica como "sem classificação" e aparece no relatório. Não há terceira tentativa.
- O freio dos 15% continua olhando só o `cls_v2`.

### 3. Interrupção

Ctrl+C ou encerramento do programa grava o fim da execução como interrompida, com as contagens, e devolve a vez ao porteiro. O texto em curso não é gravado pela metade.

A execução antiga que ficou sem fim não é alterada. O relatório a mostra como interrompida.

### 4. Relatório de qualidade

Comando novo: `qualidade`. Só lê o banco, não usa IA, e grava `dados/relatorios/qualidade_<data>.json` e `.md`. O `.md` cabe em uma tela e traz:

**Completude**

- enunciados por tribunal e espécie, e a diferença desde o relatório anterior;
- fontes que falharam ou foram puladas na última rodada, e há quantas semanas;
- fontes sem coleta há mais de 14 dias;
- registros sem origem completa (fonte, site, data e hora);
- textos ainda sem classificação: na fila e recusados duas vezes.

**Qualidade da classificação**

- contagem por área e por tribunal;
- percentual de rejeitados, por motivo;
- **casos suspeitos:** até 20, em que a área é rara naquele tribunal. Conta como rara a que aparece em menos de 1% dos classificados do tribunal, com pelo menos 200 classificados. Exemplo: `trabalho` em súmula do STJ. É só aviso: nada é alterado.

Primeira linha do arquivo: `TUDO CERTO` ou `ATENÇÃO: N pontos`, com os pontos logo abaixo.

### 5. Rodada semanal

`scripts/coleta_semanal.sh` passa a fazer, nesta ordem:

1. coletar todas as fontes;
2. gerar o arquivo dos outros projetos, se houve mudança;
3. fazer a cópia de segurança, se o destino estiver definido;
4. classificar o que ainda não foi classificado;
5. gerar o relatório de qualidade.

- A classificação vem depois da entrega e da cópia, para nunca atrasá-las.
- A falha em um passo não impede os seguintes. O código de saída final mostra que houve falha.
- Se o Ollama estiver fechado, a classificação é pulada, com aviso no relatório. O script nunca abre o Ollama.
- O script roda sob `caffeinate -i`, para o Mac não dormir no meio.
- No fim, uma notificação do macOS mostra a primeira linha do relatório de qualidade.
- Uma trava impede duas rodadas ao mesmo tempo.

Na primeira semana, isso termina o acervo que falta. Nas seguintes, classifica só os novos.

### 6. Instalação com um comando

`scripts/agendamento.sh`, com quatro opções:

| Comando | O que faz |
|---|---|
| `./scripts/agendamento.sh instalar` | cria a pasta de log, monta o arquivo do agendamento, liga e mostra a data da próxima rodada |
| `./scripts/agendamento.sh estado` | diz se está ligado, quando rodou e como terminou |
| `./scripts/agendamento.sh rodar-agora` | inicia uma rodada completa fora do Claude Code |
| `./scripts/agendamento.sh remover` | desliga e retira o agendamento |

- `instalar` pode ser repetido sem duplicar nada.
- Se `destino_copia` não estiver definido, `instalar` avisa e continua.
- Os testes usam pasta temporária e um `launchctl` falso.

### 7. Regra no `AGENTS`, seção 7

Acrescentar:

> O Claude Code desenvolve e testa. Tarefa rotineira (coletar, classificar, exportar, copiar e conferir o banco) roda pelo software, fora do Claude Code. Execução real pelo Claude Code é só teste pontual, com o limite escrito no brief. Se um brief mandar o contrário, parar e avisar antes de começar.

As coletas reais que certificam uma fonte nova continuam permitidas: são teste.

## Testes reais permitidos neste brief

- `classificar acervo --maximo 20`, uma vez, e de novo com `--maximo 5`, para provar que continua de onde parou.
- Interromper uma dessas rodadas, para provar a seção 3.
- `qualidade`, uma vez.

Nada além disso. A rodada semanal inteira é feita pelo dono, com `rodar-agora`.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Testes com respostas falsas para: espera e retomada sem a vez; limite de horas; segunda tentativa que resolve e que não resolve; interrupção; Ollama fechado; falha em cada passo da rodada; trava de rodada dupla.
3. Os testes reais ficaram nos limites acima, e a execução interrompida tem registro de fim.
4. `qualidade` roda no banco real, e as contagens batem com consulta direta ao banco.
5. `exportar canonico --se-mudou` responde "sem mudança".
6. Nenhuma linha antiga do banco mudou.
7. O relatório do brief termina com os comandos do dono em linguagem simples: instalar, rodar agora e ver o estado.

## Execução

Modo automático (`AGENTS`, seção 7), depois da aprovação do dono. Fechamento: código, depois documentos. Na fila, o 040 passa a `feito (software); o acervo é terminado pela rodada semanal`.

## Recomendação de execução

**Claude Sonnet.** Desenvolvimento comum, com comportamento definido.
