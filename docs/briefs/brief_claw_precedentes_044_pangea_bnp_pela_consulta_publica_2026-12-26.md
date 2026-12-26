# Brief 044 — STF e lacunas pela consulta pública do Pangea/BNP

**Projeto:** `claw_precedentes` · **Data:** 2026-12-26 · **Depende de:** briefs 042 e 043
**Origem:** pergunta do dono sobre o Pangea/BNP do CNJ e conferência no navegador em 26/12/2026
**Situação na fila:** `aguardando: aprovação do dono`. Roda depois do 043.

## Objetivo

1. Medir a consulta pública do Pangea/BNP, sem credencial.
2. Se ela for boa, usá-la para o STF enquanto o site do STF recusar o robô.
3. Contar o que ela tem dos tribunais que hoje estão sem coleta.

## Dois sistemas que não são o mesmo

| Sistema | Endereço | Acesso |
|---|---|---|
| Pangea do TRT4 | `pangea.trt4.jus.br` | público; já usado para os TRTs; cobre pouco do STF (brief 042) |
| **Pangea/BNP do CNJ, consulta pública** | `pangeabnp.pdpj.jus.br` | **público, sem login; nunca testado neste projeto** |
| API do BNP | `bnp-sempj.cloud.pje.jus.br` | exige credencial, pedida por tribunal. **Não usar** |

## O que já foi visto

No navegador, em 26/12/2026, sem login e sem desafio anti-robô:

| STF | Banco | Pangea/BNP, busca padrão |
|---|---|---|
| Súmulas vinculantes | 63 | 62 |
| Súmulas | 736 | 726 |
| Temas de repercussão geral | 1.455 | 1.488 |

- Com ADI, ADC, ADO e ADPF, são 7.518 resultados do STF.
- Há um filtro de precedentes cancelados. A diferença nas súmulas pode vir dele; conferir.
- Nas súmulas, o texto vem no campo "Questão", e "Tese" traz "não informado".
- O Tema 1 tinha atualização de 17/12/2026. As súmulas vistas, de 22/05/2025.
- O TSE aparece desativado na lista de tribunais.
- `robots.txt` devolve a própria página do site, sem regras.
- Na página "Sobre" não foi achado termo que proíba nem que autorize coleta automática.

## Decisão do dono que este brief executa

O plano (etapa 2) só permite a consulta pública para **teste de viabilidade**, e deixa a carga para o canal com credencial. A credencial é voltada a tribunais. A aprovação deste brief autoriza:

- usar a consulta pública também na rotina, em ritmo baixo, se o teste passar;
- parar de usá-la se o CNJ proibir ou se o site passar a bloquear.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/plano_claw_precedentes_v4_2026-11-28.md`, etapa 2
3. `docs/execucao/execucao_brief_042.md` e o relatório do 043
4. `src/claw_precedentes/fontes/pangea.py` e `coleta/http.py`

## Escopo

**Criar:**

- `src/claw_precedentes/fontes/pangea_bnp.py`
- `tests/fontes/test_pangea_bnp.py` e exemplos sintéticos em `tests/fixtures/`
- `docs/execucao/execucao_brief_044.md`

**Alterar:**

- `src/claw_precedentes/cli.py`, `qualidade.py` e `exportacao.py` (só a origem da fonte nova)
- vocabulários de situação, só para literais desta fonte
- `docs/plano_claw_precedentes_v4_2026-11-28.md`: só a etapa 2, com a decisão acima
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- A API do BNP, qualquer credencial ou token, e a área restrita da PDPJ.
- Contornar bloqueio, desafio ou limite do site.
- Gravar precedentes de outros tribunais. A seção 3 só conta.
- Controle concentrado (ADI, ADC, ADO e ADPF): fica para outro brief.
- Trocar texto oficial já guardado.
- Agendamento.

## Especificação

### 1. Regras de acesso

- Achar o endereço de busca que a própria página usa e registrá-lo no relatório. Uma fonte de terceiros indica `POST /api/v1/precedentes`; confirmar na página.
- Se a chamada pedir token, sessão ou cabeçalho secreto: parar e relatar.
- Robô identificado, como nas outras fontes. Intervalo de 10 a 15 segundos.
- Páginas de 100 itens, ou o maior tamanho que a própria tela oferece.
- **Teto do teste: 120 acessos.** Resposta 401, 403, 429 ou desafio encerra na hora, sem nova tentativa.

### 2. STF

**Medir**, com os cancelados incluídos, para `SV`, `SUM` e `RG`:

- quantos há em cada lado e quais faltam;
- quantos textos são iguais, sem diferença de espaços, usando o campo certo de cada espécie;
- quantas situações coincidem depois da conversão;
- a data de atualização mais nova e a mais antiga.

**Usar** a espécie se tiver pelo menos 95% dos enunciados do banco e 95% dos textos em comum iguais. Se faltar pouco, listar os tipos de diferença: aspas, acentuação antiga e erro de digitação não são o mesmo que texto trocado. Abaixo dos 95%, não usar e perguntar ao dono, com exemplos.

**Convivência com o site do STF:**

| Situação | O que o programa faz |
|---|---|
| Enunciado que o banco não tem | grava, com origem Pangea/BNP |
| Texto diferente do oficial guardado | não troca; grava `DIVERGENCIA` |
| Situação diferente da oficial guardada | não troca; grava `DIVERGENCIA` e põe em "a conferir" no relatório de qualidade |
| O site do STF volta a responder | valem o texto e a situação oficiais |

- Situação literal desconhecida não é convertida, e o enunciado não conta como vinculante.
- Repercussão geral negada segue a regra do brief 035.
- `fonte_nome` e `sitio` dizem Pangea/BNP, nunca STF.

**Na rodada:** a fonte entra depois das fontes oficiais do STF. Se elas responderam, faz só a conferência das datas de atualização; se falharam, lê tudo.

### 3. Mapa das lacunas

Uma consulta por tribunal e espécie, só para ler o total, sem baixar as páginas:

- TJGO, TJPE, TJMA, TJPB, TJRN, TJSE, TJAP, TJSC, TJES, TJMT, TJPA, TJCE e TJBA;
- TRF1, TRF2 e TRF3;
- TRT13, TRT16 e TRT22;
- STM e TNU, para conferência.

O relatório traz uma tabela com o total no Pangea/BNP, o total no banco e a recomendação para cada um. As consultas contam no teto de 120 acessos. Se o teto não bastar, seguir a ordem acima e dizer onde parou.

### 4. Relatório de qualidade

As fontes do STF cobertas aparecem como "STF: site oficial sem acesso desde <data>; acompanhado pelo Pangea/BNP". Continua sendo ponto de atenção até o site oficial voltar.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. O relatório responde, um a um, aos cinco requisitos do plano (etapa 2, item 3).
3. Tabela do STF e decisão para cada espécie.
4. Se usado: a segunda leitura das mesmas respostas guardadas não grava nada novo.
5. Nenhum texto ou situação oficial foi trocado, e nenhuma linha antiga do banco mudou.
6. Total de acessos informado, dentro do teto.
7. `exportar canonico --se-mudou` e `qualidade` rodados uma vez, com cada mudança em `conta_como_vinculante` explicada.
8. Mapa das lacunas no relatório.

## Execução

Modo automático (`AGENTS`, seção 7), depois da aprovação do dono. Fechamento: código, depois documentos. Na fila, o 032 passa a `substituído pelo 044` se o teste passar.

## Recomendação de execução

**Claude Opus.** Fonte nacional nova, com comparação de textos jurídicos.
