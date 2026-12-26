# Brief 043 — STF com poucos acessos e duas situações da TNU

**Projeto:** `claw_precedentes` · **Data:** 2026-12-26 · **Depende de:** brief 042
**Origem:** relatório do brief 042 e contagem de acessos no log
**Situação na fila:** `aguardando: aprovação do dono`

## Objetivo

1. Reduzir muito os acessos ao site do STF em cada rodada, sem perder tese nova nem mudança importante.
2. Corrigir a situação dos temas 87 e 130 da TNU.

## Por que

**STF.** Contagem no `claw_precedentes.log`:

| Dia | Acessos ao STF | Resultado |
|---|---|---|
| 30/11/2026 | cerca de 1.630 | respondeu |
| 01/12/2026 | cerca de 2.750 | respondeu |
| 25/12/2026 | 4, só ao `robots.txt` | 403 nos quatro |

- O volume pode ter causado o bloqueio. Não há prova disso, mas ler tudo a cada rodada é excesso de qualquer modo.
- Mais de 80% dos acessos foram páginas das 736 súmulas comuns. O STF não edita súmula comum desde 2003.
- As teses de repercussão geral, que são o que mais muda, vêm em 4 acessos.

**TNU.** "Julgado - Superado pelo Tema 375/TNU" e "Julgado (Revisado pelo Tema 128)" saem como `vigente`, porque a conversão lê o começo do texto. Nenhum dos dois conta como vinculante.

## Decisões do dono que este brief executa

A aprovação vale como autorização para mudar a tabela de situações nos dois casos da TNU.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4 e 7
2. `docs/execucao/execucao_brief_042.md`
3. Os cinco módulos `stf_*.py` em `src/claw_precedentes/fontes/`
4. A memória dos sites: desaparecimento e reaparecimento (brief 027)

## Escopo

**Criar:** `docs/execucao/execucao_brief_043.md`

**Alterar:**

- os módulos `stf_*.py` em `src/claw_precedentes/fontes/`
- `src/claw_precedentes/qualidade.py`
- `src/claw_precedentes/vocabularios/conversao_situacao.json`
- `config/config_exemplo.toml`
- os testes desses módulos
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

## Fora do escopo

- Contornar o bloqueio: outro identificador, navegador, cookie, outro endereço de rede ou nova tentativa seguida.
- Alterar ou apagar linha do banco.
- Usar o Pangea do TRT4 para o STF.
- Agendamento.

## Especificação

### 1. O que ler do STF em cada rodada

| Fonte | Em cada rodada | Acessos |
|---|---|---|
| Teses de repercussão geral | tudo, como hoje | cerca de 4 |
| Súmulas vinculantes | a lista e todas as páginas | cerca de 65 |
| Súmulas comuns | a lista, as que o banco não tem e um grupo de 40 em rodízio | cerca de 41 |
| Temas sem tese | os saltos novos e um grupo de 40 em rodízio | cerca de 40 |

- **Rodízio:** entram primeiro os lidos há mais tempo, com o número como desempate. A data sai do que o banco já guarda; não criar tabela.
- **Teto por rodada:** 200 acessos ao domínio do STF, somando as quatro fontes. Ao chegar nele, a fonte termina com o que leu e registra o ponto.
- **Ordem:** repercussão geral, súmulas vinculantes, temas sem tese e súmulas comuns.
- **Intervalo:** de 10 a 15 segundos no domínio `portal.stf.jus.br`, como padrão no código. Um intervalo maior na configuração prevalece. Não depender de mudança no `config.toml` do dono.
- **`robots.txt`:** uma leitura por rodada vale para as quatro fontes. Se for negada, as quatro são puladas com esse único acesso.
- **Leitura completa:** opção `--completo`, só para uso manual do dono. A rodada nunca a usa.

### 2. Leitura parcial não é desaparecimento

- Enunciado que não foi lido nesta rodada, por causa do rodízio, não gera evento de desaparecimento.
- Desaparecimento continua valendo só quando o enunciado some da **lista** oficial.
- O relatório de qualidade informa, para as fontes em rodízio, a data da leitura mais antiga. Vira ponto de atenção se passar de 180 dias.

### 3. TNU

- `Julgado - Superado pelo Tema 375/TNU` passa a `superado`.
- `Julgado (Revisado pelo Tema 128)` passa a `revisado`.
- Usar o literal inteiro, antes da regra do começo do texto. Não criar busca automática das palavras.
- Um teste garante que "Julgado - Tese reafirmada no Tema 1007/STJ" e os demais "Julgado…" continuam como estão.
- A mudança entra pelo mecanismo que já existe para conversão alterada, com evento `MUDANCA_SITUACAO`. O literal não muda.

## Teste real permitido

- **Uma** tentativa de `coletar stf-repercussao-geral`.
  - **403 no `robots.txt`:** parar ali. Não tentar as outras fontes nem repetir. Registrar a hora.
  - **Respondeu:** rodar as quatro fontes uma vez, com os limites da seção 1.
- `exportar canonico --se-mudou` e `qualidade`, uma vez cada, no fim.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`.
2. Com respostas falsas: a rodada do STF fica abaixo de 200 acessos; o rodízio cobre todas as súmulas comuns em até 19 rodadas; `robots.txt` negado gera um só acesso; leitura parcial não gera desaparecimento.
3. Os temas 87 e 130 da TNU saem como `revisado` e `superado`. Nenhum outro registro da TNU muda.
4. O total de vinculantes só muda se o STF tiver respondido, e o relatório explica cada diferença.
5. Nenhuma linha antiga do banco mudou.

## Execução

Modo automático (`AGENTS`, seção 7), depois da aprovação do dono. Fechamento: código, depois documentos.

## Recomendação de execução

**Claude Sonnet.** Mudança localizada, com limites definidos.
