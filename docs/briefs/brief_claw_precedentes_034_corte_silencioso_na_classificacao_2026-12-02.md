# Brief 034 — Corte silencioso do prompt na classificação pelo Ollama

**Projeto:** `claw_precedentes` · **Data:** 2026-12-02 · **Depende de:** brief 031 (classificação, código no commit `8dc5ec3`)
**Origem:** achado da central `~/github/referencias/propostas/embeddings/achado_corte_2048_tokens_embed_v2_2026-12-01.md` e a resposta deste projeto, `.../respostas/resposta_claw_precedentes_achado_corte_2048_2026-12-02.md`

## Objetivo

Garantir que o modelo de classificação lê o prompt inteiro (texto do enunciado e vocabulários), e que um corte, se acontecer, vire recusa registrada e nunca uma classificação feita sobre texto pela metade.

## Por que

- O porteiro mediu que o Ollama lê só 2.048 tokens no `/api/embed` do bge-m3 e corta o resto sem avisar, porque o limite é o lote físico (`num_batch`), e não a janela (`num_ctx`).
- Este projeto não gera vetores. Mas classifica pelo `/api/generate` com `num_ctx` 8.192, **sem `num_batch` e sem `truncate`** (`src/claw_precedentes/ia/ollama.py`).
- A conferência atual só recusa quando `prompt_eval_count >= 0.98 * num_ctx`. É a mesma conferência pelo limite que o achado mostrou ser cega ao corte.
- Não se sabe se o `/api/generate` corta como o `/api/embed`. O risco é pequeno: só 7 dos 10.351 textos passam de 7 mil bytes. Mas regra 10 do `AGENTS` exige que todo texto seja tratado por inteiro.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_031.md`
3. O achado e a resposta citados acima
4. `~/github/porteiro_local/docs/INTEGRACAO.md`, seções 3 e 6, só para leitura

## Escopo

Alterar:

- `src/claw_precedentes/ia/ollama.py`
- `tests/` do provedor do Ollama

Criar:

- `scripts/medir_corte_generate.py`
- `docs/execucao/execucao_brief_034.md`

Nada fora deste repositório.

## Especificação

1. **Medição primeiro.** O script `scripts/medir_corte_generate.py`:
   - consulta o porteiro (`cabe qwen2.5:7b --porta 11435 --json`) e segue a seção 6 da integração;
   - monta três prompts de tamanhos conhecidos: cerca de 1.500, 3.000 e 6.000 tokens, com texto sintético;
   - chama o `/api/generate` de quatro jeitos, como o achado fez no `/api/embed`:
     1. só `num_ctx`;
     2. `num_ctx` com `num_batch` igual;
     3. `num_ctx` com `"truncate": false`;
     4. os dois juntos;
   - grava, para cada caso, `prompt_eval_count`, se houve erro e a mensagem, em `docs/execucao/medicao_generate_2026-12-02.txt`.
2. **Decisão pela medição, sem parada:**
   - **Se o `/api/generate` cortar sem `num_batch`:** o provedor passa a mandar `num_batch` igual ao `num_ctx`.
   - **Se `"truncate": false` for aceito e der erro em vez de cortar:** o provedor manda sempre. O erro vira a exceção `PromptCortado`, e a classificação fica rejeitada com motivo.
   - **Se nenhum dos dois mudar nada,** porque o `/api/generate` não corta: o provedor não muda as opções, e a medição fica registrada.
3. **Conferência pelo tamanho real, sempre.**
   - **Limite inferior:** `ceil(len(prompt) / D)`, com `D` igual a 6 até a medição mostrar outro valor. `D` é o maior número de caracteres por token observado na medição, arredondado para cima, mais 1.
   - **Recusa:** se `prompt_eval_count` vier abaixo desse limite inferior, o provedor levanta `PromptCortado`. Isso vale mesmo que a contagem esteja longe do `num_ctx`.
   - **Conferência antiga:** fica junto, sem ser removida.
4. **Marca do que gerou cada resultado.** O identificador do provedor passa a incluir `num_batch` e `truncate` quando forem mandados. Isso entra no campo `modelo` da classificação.
5. **As 48 classificações da amostra (`cls_v1`)** ficam como estão, porque o banco é só de acréscimo. O relatório informa quantos dos 50 alvos da amostra tinham prompt acima de 2.048 tokens estimados.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`. Os testes usam respostas falsas do Ollama:
   - corte, quando a contagem vem abaixo do limite inferior;
   - erro com `truncate`;
   - caso normal;
   - identificador com as opções.
2. A medição real está gravada, com a decisão tomada para cada medida.
3. Fechamento: código, depois documentos (brief, relatório, medição, fila, `CONTEXT` e `ESTADO_ATUAL`).

## Execução

Modo automático (`AGENTS`, seção 7). **Na fila como `aguardando: aprovação do dono`.** Roda antes de qualquer nova classificação (retomada do brief 031).

## Recomendação de execução

**Claude Sonnet 5.5.** Mudança pequena, guiada por medição.
