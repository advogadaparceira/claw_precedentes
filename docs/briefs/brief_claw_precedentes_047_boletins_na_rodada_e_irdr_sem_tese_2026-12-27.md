# Brief 047 — Boletins de tribunais na rodada, notícias só para tema já julgado e IRDR sem tese

**Projeto:** `claw_precedentes` · **Data:** 2026-12-27 · **Depende de:** briefs 045 e 046
**Origem:** as perguntas dos relatórios 045 e 046 e a parada do brief 029
**Situação na fila:** `aguardando: aprovação do dono`

## Objetivo

1. Ligar na rodada a verificação pelos boletins de tribunais, depois de medida em separado.
2. Usar as notícias em um papel menor e seguro: procurar a tese de tema que a fonte oficial já diz estar julgado.
3. Gravar, sem trabalho manual do dono, a tese que duas fontes independentes trazem com o mesmo texto.
4. Registrar que os 612 IRDR existem, sem a tese.
5. Encerrar a parada do tipo de ato das controvérsias, dos PUIL e dos SIRDR do STJ.

## Decisões do dono que este brief executa

| Pergunta | Resposta |
|---|---|
| Ligar só os boletins? | Boletins sim, se passarem na medição. As notícias não ficam desligadas por inteiro: entram só no papel da seção 2 |
| 612 IRDR | Número, situação e questão, sem a tese, com marca, sem contar como vinculante |
| Tipo de ato no `pandora_96` | PUIL: `tese`, sem nível. Controvérsia e SIRDR: só na exportação canônica |
| Análise do acervo pela IA (três perguntas) | Desligada. Deu 2 avisos em 60 textos, 1 certo, a 48 segundos por texto |

## Por que as notícias não saem por inteiro

- Dos 11 temas com tese encontrada, **três só apareceram no Conjur**: 1218, 1324 e 1451. Só com boletins, continuariam sem pista.
- O erro mais grave da leitura foi tomar uma questão pendente por tese. Ele não cabe quando a **fonte oficial** já registra o tema como julgado.
- A medição do brief 046 continua valendo: a leitura ficou em 93,8%, abaixo dos 95%. Por isso a notícia **não** confirma, **não** aponta erro e **não** grava tese sozinha.

## Leitura obrigatória

1. `AGENTS_claw_precedentes.md`, seções 4, 5 e 7
2. `docs/execucao/execucao_brief_045.md`, seção 2, e `execucao_brief_046.md`
3. `src/claw_precedentes/verificacao/` e `fontes/pangea_bnp_tribunais.py`
4. `docs/execucao/execucao_brief_029.md`, parte da parada

## Escopo

**Criar:** `docs/execucao/execucao_brief_047.md` e exemplos sintéticos em `tests/fixtures/`

**Alterar:**

- `src/claw_precedentes/verificacao/`, `fontes/pangea_bnp_tribunais.py`, `exportacao.py`, `qualidade.py`, `registro.py`, `cli.py` e `coleta/http.py`, só no que este brief pede
- vocabulários de fontes de verificação, de espécie e de situação
- `scripts/coleta_semanal.sh`, se o passo precisar mudar
- os testes desses arquivos
- `docs/contrato_exportacao_v1.md`: só para descrever o motivo novo da seção 4 e a origem da seção 3, sem mudar campos
- `docs/fila_briefs.md`, `CONTEXT_claw_precedentes.md` e `ESTADO_ATUAL_claw_precedentes.md`

Se faltar arquivo nesta lista para cumprir a especificação, pode alterá-lo; registre no relatório.

## Fora do escopo

- Nova tentativa de melhorar a leitura geral das notícias.
- Coletar a tese dos IRDR pelo Pangea/BNP.
- Guardar texto integral de notícia. Contornar bloqueio.
- Trocar texto oficial já guardado.
- Alterar o `pandora_96`. Agendamento.

## Especificação

### 1. Boletins

**Medir em separado:** 60 temas de boletins, sorteados, que não serviram para ajustar o leitor, comparados com o texto oficial do banco. Informar duas coisas, sem misturá-las:

1. **o programa leu certo o que está no boletim** (número, tribunal, processo, situação, data e tese): mínimo de 98% dos campos;
2. **o boletim é fiel ao tribunal:** percentual de teses iguais na leitura. É só informação, porque o brief 046 já achou erro de cópia no boletim.

Se o item 1 passar, os boletins entram na rodada, com os resultados `CONFIRMA`, `LACUNA` e `DIVERGE`. Em `DIVERGE`, continua a regra do 046: a página oficial relida prevalece.

**Mais uma fonte de boletim.** Testar acesso e formato, com até 5 acessos em cada, nesta ordem, e parar na primeira que servir:

- TRT3, Boletim de Precedentes, que cita tema, processo e tese e aponta para acórdãos do STF hospedados no próprio TRT3: `https://portal.trt3.jus.br/internet/jurisprudencia/boletim-de-precedentes-trt-mg`
- TJSC, tabelas de repercussão geral por ramo do direito, com processo, situação e tese

A segunda fonte serve para a regra das duas fontes da seção 3. Passa pela mesma medição, com 30 temas.

### 2. Notícias, só para tema já julgado

- Só entra na busca o enunciado que a **fonte oficial** já registra como julgado, com acórdão publicado ou transitado, e que está **sem tese** no banco.
- A página precisa citar o número do tema ou da súmula **e** o processo do banco. Faltando um dos dois, `NÃO SERVE`. O banco não tem o processo dos temas do STJ: para eles, exigir tribunal e número e marcar "processo não conferido".
- O único resultado possível é "tese localizada em notícia", com a tese entre aspas e o link.
- **Medir:** numa cópia do banco, apagar a tese de 20 temas julgados que tenham notícia nas listas. Das teses localizadas, 95% devem ser iguais, na leitura, à oficial apagada, ou parte dela marcada como incompleta. Se não passar, as notícias ficam desligadas, e os boletins seguem.

### 3. Tese confirmada por duas fontes

Hoje o boletim sozinho não basta, porque não traz o relator. A regra passa a ser:

**Gravar a tese** (`texto_tipo = TESE`) quando todas as condições forem verdadeiras:

1. a fonte oficial do tribunal já registra o tema como julgado;
2. duas fontes independentes trazem a tese com o **mesmo texto na leitura**, e ao menos uma é boletim ou página de tribunal;
3. número, tribunal e processo batem entre elas e com o banco;
4. nenhuma outra fonte lida traz texto diferente.

**Como gravar:**

- origem com as duas fontes, por extenso: "Tese do STF, transcrita no Informativo NUGEPNAC do TJBA e no Conjur". `sitio` é o do boletim;
- o texto gravado é o do boletim, letra por letra, conferido no PDF;
- conta como vinculante só se a situação oficial for de acórdão de mérito publicado ou trânsito em julgado. "Mérito julgado" sem acórdão publicado segue sem contar;
- quando o tribunal ou o Pangea/BNP trouxer a tese, vale o texto dele, e a diferença vira `DIVERGENCIA`.

**Acórdão completo** do tribunal, achado em qualquer site, continua valendo sozinho, nas condições do brief 046.

**Aplicar aos 13 temas:** 118, 266, 843, 936, 950, 1016, 1218, 1308, 1324, 1348, 1382, 1451 e 1507. O 1016 tem textos diferentes no boletim e no Conjur: não é gravado enquanto a diferença não for resolvida por documento oficial. Não supor qual dos dois está certo.

Aplicar também aos Temas 1493 e 1494 do STF e 1243 do STJ, com tese em boletim.

### 4. IRDR sem tese

- Coletar os 612 IRDR do mapa do brief 045, usando as respostas já guardadas sempre que contiverem a espécie.
- Gravar número, situação e questão, com origem Pangea/BNP.
- **A tese não é gravada**, nem em campo auxiliar que saia na exportação. `motivo_sem_tese`: "Tese não coletada: o texto do Pangea/BNP não é confiável para IRDR. Consultar o tribunal."
- A questão leva a marca "a conferir com o tribunal": só 87% eram iguais na medição.
- Nenhum conta como vinculante, qualquer que seja a situação.
- O rótulo da situação não pode sugerir que o banco tem a tese. Se a situação for de julgado, a exportação mostra a situação e o motivo juntos.
- Questão com caracteres estragados, cortada ou repetida em números diferentes fica sem texto.
- Se um tribunal passar a ter fonte oficial de IRDR, ela prevalece.
- Eles não entram na lista de suspeitas da seção 2, para não ocupar a rodada inteira. Aparecem no relatório de qualidade em uma linha, por tribunal.

### 5. Tipo de ato das espécies do STJ

- **PUIL:** `legal_case_type = tese`, sem nível, como as teses de TRT e TRU. Hoje são 27.
- **Controvérsia e SIRDR:** ficam fora da exportação para o `pandora_96`. Controvérsia é candidata a tema, e SIRDR é pedido de suspensão: nenhuma das duas é tese. Continuam na canônica, com a situação.
- Registrar no manifesto quantas ficaram fora e por quê. Encerrar a parada na fila.

### 6. Na rodada do dono

- O passo "verificação" liga só o que passou na medição.
- Tetos: 40 acessos por site e 30 minutos de IA.
- O relatório de qualidade mostra, em até cinco linhas: confirmados, teses gravadas por duas fontes, teses localizadas em uma só fonte (com link), divergências e IRDR sem tese.
- Tese localizada em uma só fonte fica na lista até outra fonte confirmar. **Não é tarefa do dono.**

**Teto de acessos deste brief:** 150 no total e 60 por site.

## Aceite

1. `./verificar.sh` imprime `GATE VERDE`, com testes de: duas fontes iguais, duas fontes diferentes, uma fonte só, processo divergente, tema ainda não julgado, IRDR julgado sem tese e PUIL na exportação do `pandora_96`.
2. As medições das seções 1 e 2, com exemplos de erro, e o que ficou ligado.
3. Os 16 temas da seção 3, um a um: gravado e por quais fontes, ou por que não.
4. Total de IRDR por tribunal, comparado com o mapa de 612. Nenhum com tese e nenhum vinculante.
5. Cada mudança no total de vinculantes, hoje 2.782, explicada tema a tema.
6. Nenhuma linha antiga do banco mudou. Nenhum texto oficial foi trocado.
7. Segunda execução, numa cópia, não grava nada novo.
8. `exportar canonico --se-mudou` e `qualidade` rodados uma vez, no fim. A exportação para o `pandora_96` é testada em pasta temporária.
9. Nenhuma pergunta repetida: as paradas 029, 045 e 046 saem da fila.

## Execução

Modo automático (`AGENTS`, seção 7), em 5 fases, depois da aprovação do dono. As seções 4 e 5 não dependem das medições e podem fechar primeiro. Se uma medição não passar, a parte dela fica desligada, e o resto segue.

## Recomendação de execução

**Claude Opus.** A regra das duas fontes decide o que passa a contar como vinculante.
