# Proposta de evolução do claw_precedentes: agente local de coleta

**Data:** 05/12/2026
**Natureza:** proposta para aprovação do dono. Nada foi alterado no software.
**Em uma frase:** o claw passa a ter um agente de IA local (no Ollama do Mac, sem Claude) que conhece o histórico de cada site, percebe as novidades, decide o que é relevante e manda coletar. O código continua copiando o texto oficial, letra por letra.

---

## 1. Onde estamos

| Dado | Valor |
|---|---|
| Enunciados no banco | 10.444 |
| Fontes cadastradas | 120 (118 com captura) |
| Capturas de páginas guardadas | 5.767 |
| Regras de coleta fixas, uma por site | cerca de 60 arquivos em `fontes/` |
| Coletas que quebraram | 68 eventos de quebra |
| Mudanças de situação detectadas | 1.974 |
| Divergências entre o Pangea e a página oficial | 104 (101 no TRT15) |
| Uso de IA hoje | só a classificação por área, parada em 48 enunciados |

**Como funciona hoje:**
1. O robô baixa a página do tribunal.
2. Uma regra fixa, escrita pelo Claude Code para aquele site, extrai os enunciados.
3. O banco guarda tudo e registra o que mudou.

**O problema:** cada site tem uma regra própria. Quando o tribunal muda a página, a regra quebra e só o Claude Code conserta. Sites irregulares (PDF em colunas, listas fora de padrão) ficam parados esperando uma regra nova. Ninguém, no uso do dia a dia, olha a novidade e decide se ela importa.

---

## 2. O que muda

O software ganha três camadas. Só a do meio usa IA.

| Camada | Quem faz | O que faz | Quando roda |
|---|---|---|---|
| **1. Vigia** | código, sem IA | baixa a página, respeita `robots.txt` e intervalos, compara com o histórico e diz "nada mudou" ou "algo mudou" | toda coleta periódica |
| **2. Agente** | modelo local no Ollama | olha o histórico do site e a novidade, decide o que é relevante e onde está | só quando a vigia aponta mudança, novidade ou quebra |
| **3. Conferência** | código, sem IA | copia o texto apontado pelo agente e confere que ele está, literalmente, na página oficial; grava no banco | depois de cada decisão do agente |

Assim a IA trabalha pouco (só quando há novidade), o Mac não fica ocupado à toa, e o texto jurídico nunca é escrito pela IA.

### 2.1 Diário do site (o histórico que o agente lê)

Um registro por site, montado a partir do que o banco já guarda:
- os endereços que o site usa e quais funcionam;
- como a página estava na última coleta boa (estrutura e trechos de referência);
- a lista de enunciados já vistos ali, com número, situação e data;
- as decisões anteriores do agente e se a conferência aceitou ou recusou cada uma;
- o ritmo do site (com que frequência publica novidade);
- as regras de acesso (o que o `robots.txt` permite).

O diário é gravado só por acréscimo, como o resto do banco.

### 2.2 O que o agente decide

O agente escolhe entre respostas fechadas, nunca texto livre:

| Situação que o agente reconhece | O que o software faz em seguida |
|---|---|
| Nada relevante (mudou só menu, data ou propaganda) | registra e encerra |
| Enunciado novo | o agente aponta onde ele está; o código copia e confere |
| Mudança de situação (cancelado, alterado, superado) | o agente aponta a marca na página; a situação passa pela tabela de conversão que já existe |
| Página mudou de estrutura | o agente aponta onde a lista está agora; a conferência testa contra os enunciados já conhecidos |
| Documento novo (PDF de súmulas, resolução) | o agente diz se é relevante e aponta o arquivo |
| Não sei | o site fica marcado "precisa de conserto" e nada é gravado |

"Apontar" quer dizer indicar o início e o fim do trecho na página. O agente não reescreve, não resume e não corrige o texto.

### 2.3 Pangea primeiro, tribunal depois

Para os tribunais que estão no Pangea:
1. O Pangea mostra rápido o que existe.
2. O agente confere cada item contra a página oficial, que prevalece.
3. Quando os dois divergem, o agente classifica a divergência entre opções fechadas: só formatação, texto diferente, versão diferente ou item ausente. Os 101 casos do TRT15 são o primeiro alvo.

Para os tribunais fora do Pangea, o agente trabalha direto na página oficial.

### 2.4 Sites bloqueados

Não muda nada. O bloqueio vale para qualquer acesso automático, com ou sem IA. Para esses tribunais, os caminhos são o Banco Nacional de Precedentes do CNJ (falta a credencial de leitura) e o pedido de autorização ao tribunal.

---

## 3. Qual modelo

O agente roda no Ollama do Mac, com o porteiro consultado antes de cada lote.

O candidato é o **qwen3.5:9b** (7,7 GB, rápido), que está no teste do comitê de IA offline. O Qwen 4 (24,5 GB) entra se o teste mostrar que vale ocupar a memória inteira. Enquanto o teste não sai, o piloto (etapa 2) pode rodar com o modelo atual (qwen2.5:7b) só para medir.

O Claude continua só na construção: escreve o código, conserta o que o agente marcar como "precisa de conserto" e escreve os testes.

---

## 4. Etapas

| Etapa | O que entrega | Usa IA? | Grava dados novos? |
|---|---|---|---|
| **1. Diário do site** | O histórico de cada site, montado com o que o banco já tem | Não | Só o diário |
| **2. Piloto em modo sombra** | O agente analisa 5 tribunais já coletados por regra fixa, sem gravar nada. O resultado dele é comparado com o que está no banco | Sim | Não |
| **3. Pendências técnicas** | O agente aponta os enunciados nos sites irregulares (súmulas do TJRJ, do TJPR e do TJRS, IRDR/IAC do TJMG, TJMT, TJPA, TRT16); a conferência literal decide o que entra | Sim | Sim, só o que passar na conferência |
| **4. Pangea × oficial** | O agente classifica as 104 divergências e confere os TRTs que vieram só do Pangea | Sim | Sim, como eventos |
| **5. Coleta periódica com agente** | Quando uma regra fixa quebra, o agente assume em vez de parar; depois, avaliar se as regras fixas continuam necessárias | Sim | Sim |

**Critério para passar da etapa 2 para a 3** (fixado antes de rodar):
- o agente encontra pelo menos 95% dos enunciados que a regra fixa encontrou;
- nenhum texto que ele apontou falha na conferência literal sem ser recusado;
- nenhum enunciado inventado (que não existe na página).

Se o agente não atingir isso, ele fica só como alarme ("esta página mudou, precisa de conserto"), e a extração continua por regra fixa.

**Tribunais do piloto (sugestão):** STF (HTML estável), TJSP (PDF), TRF4 (HTML), TRT15 (PDF e Pangea) e TJMG. Cobrem HTML, PDF e Pangea.

---

## 5. Regras que não mudam

- O texto das decisões nunca é escrito nem alterado por IA; o código copia e confere.
- O banco continua só de acréscimo.
- Bloqueios de acesso são respeitados.
- Nenhum dado sai do Mac.
- O porteiro é consultado antes de cada lote; ele só informa.
- Toda decisão do agente fica registrada com o modelo, a versão e o texto de instrução usados.

---

## 6. Riscos

| Risco | Como a proposta trata |
|---|---|
| O modelo local erra mais que o Claude em página irregular | Respostas fechadas, conferência literal e piloto com meta antes de liberar |
| O agente aponta um trecho errado e parecido | A conferência confere número, situação e texto contra o que já se conhece; na dúvida, recusa |
| O agente ocupa o Mac na hora errada | Só roda quando há novidade, e o porteiro é consultado antes |
| Um modelo novo muda o comportamento | Versão do modelo fixada e registrada; troca só depois do teste do comitê |

---

## 7. O que muda nos documentos do projeto

Esta proposta muda o desenho aprovado (hoje a IA só classifica). Se for aprovada, mudam:
- o plano do projeto (`docs/plano_claw_precedentes_v4_2026-11-28.md`): a IA passa a operar a coleta;
- o `AGENTS_claw_precedentes.md`: regras do agente e da conferência;
- a fila de briefs: um brief por etapa.

Eu escrevo essas mudanças e os briefs depois da sua aprovação.

---

## 8. Decisões do dono

| Decisão | Minha recomendação |
|---|---|
| Aprovar o desenho das três camadas | Sim |
| Começar pela etapa 1 (diário) e etapa 2 (piloto em modo sombra) | Sim; nenhuma das duas grava enunciado novo |
| Rodar o piloto com o modelo atual, antes do teste do comitê | Sim, só para medir; a escolha final do modelo vem do teste |
| Os 5 tribunais do piloto | STF, TJSP, TRF4, TRT15 e TJMG |
| A meta da etapa 2 | 95% encontrados, nenhum inventado, nenhum texto falho aceito |
