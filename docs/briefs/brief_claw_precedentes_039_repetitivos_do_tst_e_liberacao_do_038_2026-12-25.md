# Brief 039 — Repetitivos do TST na entrega e liberação do brief 038

**Projeto:** `claw_precedentes` · **Data:** 2026-12-25 · **Depende de:** brief 026
**Origem:** as quatro perguntas dos relatórios dos briefs 026 e 038
**Situação na fila:** `aguardando: aprovação do dono`. Roda **antes** do 038.

## Objetivo

1. Impedir que tese do TST sem acórdão publicado saia como vinculante, e corrigir dois rótulos errados.
2. Incluir os repetitivos do TST na coleta semanal e gerar os arquivos para os outros projetos.
3. Abrir a exceção que o brief 038 precisa.

## Decisões do dono que este brief executa

A aprovação deste brief vale como resposta às quatro perguntas:

| Pergunta | Resposta |
|---|---|
| Exceção para a cópia do cliente do porteiro | Sim, só para a cópia exata |
| Gerar a exportação com os repetitivos do TST | Sim, depois da correção das seções 1 e 2 |
| Repetitivos do TST na coleta semanal | Sim |
| Tema 272 | Manter o texto da Tabela Completa |

## Por que corrigir antes de exportar

Conferido no banco em 25/12/2026:

| Tema | O que a fonte informa | Como sairia hoje | Como deve sair |
|---|---|---|---|
| 112, 321 e 322 | tese julgada, "aguardando a publicação do acórdão" | vinculante, "Vigente" | não conta como vinculante até a publicação |
| 36 | tese julgada em 19/11/2026, "aguardando a publicação do acórdão", fora da lista de vinculantes | "Afetado: julgamento pendente" | não conta; rótulo certo |
| 13 | "Transitado em Julgado"; o texto termina com "(Tese superada)" | "Afetado: julgamento pendente" | "Superado" |

- A CLT (art. 896-C, § 11) e o CPC (art. 1.040) ligam os efeitos do repetitivo à publicação do acórdão. O ponto é discutido, e por isso vale a opção mais segura para petição.
- O próprio Tema 112 traz requisitos que só valem para normas coletivas "celebradas após a publicação deste acórdão".
- É o mesmo critério já usado na Súmula Vinculante 30 (brief 037).

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 5 e 7
2. `docs/execucao/execucao_brief_026.md`, `execucao_brief_037.md` e `execucao_brief_038.md`
3. `src/claw_precedentes/fontes/tst_repetitivos.py`, `efeito.py`, `leitura.py` e `exportacao.py`

## Escopo

**Criar:** `docs/execucao/execucao_brief_039.md`

**Alterar:**

- `src/claw_precedentes/fontes/tst_repetitivos.py`
- `src/claw_precedentes/efeito.py`, `leitura.py` e `exportacao.py`
- `src/claw_precedentes/vocabularios/conversao_situacao.json` e `textos_sem_tese.json`
- `src/claw_precedentes/cli.py`: só `ORDEM_TODAS` e `FORA_DE_TODAS`
- `tests/test_guarda.py` e os testes dos módulos acima
- `AGENTS_claw_precedentes.md`: só as duas frases da seção 5 deste brief
- `docs/contrato_exportacao_v1_1.md`: só o rótulo novo
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- Troca do modelo de IA (brief 038).
- Alterar ou apagar linha do banco.
- Campo novo no contrato. A versão continua `1.1`.

## Especificação

### 1. Tese julgada sem acórdão publicado

Em `tst_repetitivos.py`, para os recursos repetitivos, a situação literal passa a separar os casos em que "Último Movimento" contém `aguardando a publicação do acórdão`, com espaços juntados e sem diferença de maiúsculas:

| Está na lista de vinculantes? | Situação literal nova | Tipo de texto |
|---|---|---|
| Sim | `Precedente vinculante (lista oficial do TST), aguardando a publicação do acórdão` | `TESE` |
| Não | `Tema julgado (tabela completa do TST), aguardando a publicação do acórdão` | `QUESTAO` |

- As duas são convertidas para `afetado`, em `conversao_situacao.json`. Assim, `conta_como_vinculante` fica falso sem regra especial.
- O rótulo das duas é "Julgado: aguardando a publicação do acórdão". Entra no contrato, na lista de rótulos, antes de "Afetado: julgamento pendente".
- Quando o acórdão for publicado, a situação literal muda, e a coleta grava `MUDANCA_SITUACAO`. O tema passa a contar sozinho. Exige teste.
- **Não confundir** com o Tema 39, "Acórdão Publicado (aguardando o julgamento do processo representativo)", que continua vinculante, nem com o Tema 25, que aguarda acórdão do STF.

### 2. Tema 13

- Incluir `TST:TEMA_REPETITIVO:13` em `superados`, com seu `sha256_texto` e a marca literal `(Tese superada)`.
- A regra de `superados` passa a valer também para `texto_tipo = QUESTAO`.
- Não criar busca automática da palavra "superada". O Tema 11, por exemplo, não pode ser afetado.

### 3. Coleta semanal

- `tst-repetitivos` entra em `ORDEM_TODAS`, depois de `tst-precedentes-normativos`, e sai de `FORA_DE_TODAS`.
- Continuam valendo o `robots.txt` e o intervalo de 10 a 15 segundos. Se o portal bloquear de novo, a fonte é pulada naquela semana, sem nova tentativa nem outro caminho, e as demais seguem.
- "Último Movimento" desconhecido em IAC ou IRDR registra a quebra só naquela linha. Os repetitivos continuam sendo gravados. Exige teste.

### 4. Coleta e arquivos

1. Rodar `coletar tst-repetitivos` uma vez. São esperadas quatro mudanças de situação: temas 36, 112, 321 e 322. Outra mudança só é aceita se a página tiver mudado; relatar.
2. Rodar `exportar canonico --se-mudou`, que atualiza o `ULTIMA.json`.
3. Rodar `exportar pandora-96`.
4. Gravar `NAO_IMPORTAR.txt` em `pandora_96_20261225-170104/`, apontando a pasta nova. Não apagar a antiga.

### 5. Exceção do teste de guarda e regra do ponto final

**`tests/test_guarda.py`:** aceitar caminho de máquina só em `src/claw_precedentes/ia/porteiro_cliente.py`, e só enquanto o sha256 do arquivo for igual ao registrado em `VERSOES_COPIADAS.toml`.

- Cópia editada, sem registro ou em outra pasta continua reprovada.
- A busca por segredo continua valendo para esse arquivo.
- O teste usa pasta temporária. O arquivo do porteiro só é copiado no brief 038.

**`AGENTS`, seção 5, na linha do caminho absoluto, acrescentar:** "Única exceção: a cópia exata de `porteiro_cliente.py`, conferida pelo sha256 registrado em `VERSOES_COPIADAS.toml`."

**`AGENTS`, seção 7.1, item 2:** "salvo diferença só de espaços" passa a "salvo diferença só de espaços ou do ponto final". O texto guardado continua o da fonte principal, e o outro fica registrado. Isso resolve o Tema 272 e evita nova parada pelo mesmo motivo.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Se as páginas do TST não mudaram desde o brief 026:
   - `conta_como_vinculante` vai de 2.472 para **2.696**, em 10.811 enunciados;
   - os 224 novos são 223 temas repetitivos e o IAC 2.
3. Os temas 112, 321, 322 e 36 saem com `conta_como_vinculante` falso e o rótulo novo. O tema 13 sai como "Superado".
4. Os temas 11, 25, 32 e 39 não são afetados.
5. Comparação com `canonico_20261225-170103.jsonl`: nenhum dos 10.484 registros antigos muda. Qualquer diferença: parar e relatar.
6. Nenhuma linha antiga do banco mudou.
7. O teste de guarda aceita a cópia exata e reprova a cópia com um caractere a mais.

## Execução

Modo automático (`AGENTS`, seção 7), depois da aprovação do dono. Fechamento: código, depois documentos. Na fila:

- 026: `feito`, sem pergunta em aberto;
- 038: volta a `pendente` e roda em seguida, sem mudança no brief. A lista de "Alterar" dele não precisa incluir `tests/test_guarda.py` nem o `AGENTS`, que já estarão prontos.

## Recomendação de execução

**Claude Sonnet.** Mudança pequena, com resultado esperado conhecido.
