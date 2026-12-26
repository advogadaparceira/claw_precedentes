# Brief 042 — STF por fonte reserva, temas da TNU e áreas recusadas

**Projeto:** `claw_precedentes` · **Data:** 2026-12-26 · **Depende de:** brief 041
**Origem:** primeira rodada completa, de 25/12/2026 22:32 a 26/12/2026 09:13
**Situação na fila:** `aguardando: aprovação do dono`

## Objetivo

1. Acompanhar o STF por uma segunda fonte pública enquanto o site dele recusar o robô.
2. Voltar a coletar os temas da TNU.
3. Aproveitar respostas da IA que tinham a área principal certa e foram recusadas por uma área secundária fora da lista.

## Por que

Conferido no log, no banco e no relatório da rodada:

- **STF, 4 fontes:** `robots.txt` respondeu 403 em 25/12. Em 01/12 respondia. Os dados do STF são de 01/12.
- **Já existe fonte reserva no projeto.** O Pangea do TRT4 é usado para os TRTs, e `docs/execucao/execucao_retomada_paradas_2026-12-01.md` registra que ele tem o STF. Falta medir quanto do STF ele cobre.
- **TNU:** a página abriu com código 200, mas sem nenhuma `table.auto-table`. A resposta não foi guardada, e por isso não dá para saber o que mudou.
- **Classificação:** 176 textos recusados duas vezes. Em 99, a área está fora da lista, quase sempre na segunda ou terceira posição: `["administrativo", "saude"]`, `["trabalho", "seguritario"]`, `["tributario", "rural"]`.

## Decisões do dono já tomadas

- **Sem agendamento.** O dono não quer horário automático agora. Não instalar, e não pedir a instalação em relatórios nem nos documentos de estado.
- O Claude Code desenvolve e testa. A rodada completa é do dono.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_041.md`
3. `docs/execucao/execucao_retomada_paradas_2026-12-01.md`, parte do Pangea
4. `src/claw_precedentes/fontes/tnu_temas.py`, o módulo do Pangea em `fontes/` e os módulos do STF
5. `src/claw_precedentes/classificacao.py` e `qualidade.py`

## Escopo

**Criar:** `docs/execucao/execucao_brief_042.md`

**Alterar:**

- o módulo do Pangea e `tnu_temas.py`, em `src/claw_precedentes/fontes/`
- `src/claw_precedentes/classificacao.py`, `qualidade.py`, `coleta/captura.py` e `cli.py`
- os vocabulários de conversão de situação, só para literais do Pangea sobre o STF
- os testes desses módulos
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- Contornar o bloqueio do STF ou do TJPB: outro identificador, navegador, cookie ou endereço escondido.
- Alterar ou apagar linha do banco.
- Trocar o texto oficial já guardado por texto do Pangea.
- Mudar a lista de áreas, o prompt ou o modelo.
- Teses da TRU da 5ª Região e IRDR do TJPB: a próxima rodada tenta de novo.

## Especificação

### 1. STF pelo Pangea

**Primeiro, medir.** Com `coletar-pangea --inspecionar`, só leitura:

- descobrir os códigos de órgão e de espécie do STF para súmula vinculante, súmula e repercussão geral;
- comparar com o banco: quantos o Pangea tem, quais faltam em cada lado, quantos textos são iguais sem diferença de espaços, e a data da última atualização;
- pôr a tabela no relatório.

**Usar** cada espécie só se o Pangea tiver pelo menos 95% dos enunciados do STF que estão no banco e pelo menos 95% dos textos em comum forem iguais. Abaixo disso, não usar essa espécie, relatar os números e seguir com o resto do brief.

**Regra de convivência:**

| Situação | O que o programa faz |
|---|---|
| Enunciado que o banco não tem | grava, com origem Pangea |
| Texto diferente do oficial guardado | não troca; grava `DIVERGENCIA` |
| Situação diferente da oficial guardada | não troca; grava `DIVERGENCIA` e põe em "a conferir" no relatório de qualidade |
| O site do STF volta a responder | o texto e a situação oficiais prevalecem |

- O Pangea do STF roda em toda rodada, depois das fontes oficiais do STF.
- Situação literal desconhecida não é convertida. O enunciado fica sem contar como vinculante.
- A origem sai como Pangea em `fonte_nome` e `sitio`, nunca como STF.

### 2. Página guardada quando a leitura falha

Quando uma fonte abre, mas o programa não reconhece a estrutura (`FonteInvalida`), a última resposta é gravada em `dados/capturas/_falhas/<fonte>/`, com endereço, data e hora. O relatório de qualidade mostra o caminho. Vale para todas as fontes, num ponto só do código.

### 3. Temas da TNU

1. Abrir a página da coleção **uma vez** e guardá-la.
2. Se for uma falha passageira e as tabelas estiverem lá, só relatar.
3. Se a estrutura mudou, ajustar a leitura à página nova. Os temas já guardados precisam sair com o mesmo texto, sem diferença de espaços. Se mais de 2% saírem diferentes, parar e relatar.
4. Se a coleção foi para outro endereço oficial, usar esse endereço, desde que o `robots.txt` permita.
5. Se a página nova depender de JavaScript ou de desafio anti-robô, não insistir: relatar.

### 4. Área secundária fora da lista

- Se a **primeira** área da resposta estiver na lista, a resposta é aceita. As áreas secundárias fora da lista são descartadas.
- O registro guarda as palavras descartadas em `areas_descartadas`.
- Se a primeira área estiver fora da lista, a resposta continua recusada.
- As outras validações não mudam. A regra do trecho literal continua igual.
- **Reaproveitar sem chamar a IA:** as respostas já recusadas só por esse motivo são revalidadas a partir do evento guardado. As que passarem entram em `classificacao` como linhas novas, com a marca `revalidada`. Preferir a segunda resposta; se ela não passar, tentar a primeira.

O acerto medido no brief 040 olha só a primeira área, e por isso continua valendo.

### 5. Relatório de qualidade

- Fontes do STF cobertas pelo Pangea aparecem como "STF: site oficial sem acesso desde <data>; acompanhado pelo Pangea".
- Continua sendo ponto de atenção enquanto o site oficial não responder.
- Acrescentar a lista "a conferir" da seção 1.

## Testes reais permitidos

- `coletar-pangea --inspecionar`, uma vez por espécie do STF.
- Coleta do STF pelo Pangea, duas vezes: a segunda não pode gravar nada novo.
- Página da TNU: uma abertura para o diagnóstico; se a leitura for ajustada, duas coletas completas.
- Revalidação das respostas guardadas, uma vez.
- `exportar canonico --se-mudou` e `qualidade`, uma vez cada, no fim.

Nenhuma chamada à IA. Nenhum acesso ao site do STF.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. O relatório traz a tabela de cobertura do STF no Pangea e a decisão para cada espécie.
3. Nenhum texto ou situação do STF já guardado foi trocado.
4. A TNU voltou a ser coletada, ou o relatório diz exatamente o que impede.
5. Os recusados caem de 176 para cerca de 90: em consulta ao banco, 87 têm a primeira área válida, e as outras validações ainda podem barrar alguns. O número exato vai no relatório.
6. Nenhuma linha antiga do banco mudou.
7. O arquivo novo dos outros projetos só tem as mudanças vindas das seções 1 e 3.

## Execução

Modo automático (`AGENTS`, seção 7), depois da aprovação do dono. Se uma seção parar, as outras seguem. Fechamento: código, depois documentos.

## Recomendação de execução

**Claude Opus.** A comparação do STF e a página nova da TNU exigem julgamento.
