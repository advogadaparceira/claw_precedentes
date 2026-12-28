# ESTADO ATUAL — claw_precedentes

**Versão:** 18 · **Data:** 2026-12-27 · **Medido em:** 2026-12-25 e 2026-12-26 (rodada completa); IRDR e boletins em 2026-12-27; súmulas do STF, TRU5 e TJPB em 2026-12-01

## 1. O que o software faz

Coleta temas e súmulas do STJ e súmulas vinculantes, súmulas e teses de repercussão geral do STF, e guarda cada texto e cada mudança de situação com histórico permanente. Vai coletar, guardar com histórico e certificar as súmulas, teses e orientações de todos os tribunais brasileiros, e entregar os dados a qualquer projeto em contrato versionado, no padrão de dados do `pandora_96`.

## 2. O que existe

| Peça | Onde está | Estado | Medição |
|---|---|---|---|
| Plano versão 4 | `docs/plano_claw_precedentes_v4_2026-11-28.md` | aguardando deliberação do comitê | — |
| Briefs 001 a 031 e 035 a 048 | `docs/briefs/` | executados (007 encerrado na fase 1) | 862 testes, GATE VERDE |
| Banco append-only | `src/claw_precedentes/banco/` | pronto | — |
| Contrato do identificador | `docs/contrato_identificador_v1.md` | versão 1.1 | — |
| Memória dos sites (brief 027) | `registro.py`: `conferir_estrutura`, `fechar_memoria` | pronto em todas as fontes | 2 rodadas reais, 0 eventos falsos |
| Comando `situacao` (brief 028) | `src/claw_precedentes/situacao.py` | pronto, só leitura | JSON em `dados/relatorios/` |
| Conclusões da leitura (briefs 035 e 037) | `src/claw_precedentes/leitura.py`; `vocabularios/textos_sem_tese.json` | pronto; calculado na leitura, sem alterar o banco | 488 temas com repercussão geral negada; 50 textos sem tese em vigor; 1 tese superada no texto; 10 enunciados com item cancelado |
| Classificação por IA (briefs 031, 038 e 040 a 042) | `classificacao.py`, `ia/`; `classificar amostra \| acervo [--maximo N] \| revalidar`; `scripts/provar_gemma4.py` | pronto; só no banco, fora da entrega | 100 enunciados: 93% na área, 92% em público/privado; 10.611 de 10.759 classificados, 92 recusados duas vezes; 1.076 textos na fila depois do brief 047 |
| Verificação por boletins e notícias (briefs 046 e 047) | `verificacao/`; `verificar [--so ENUNCIADO] [--noticias]`; `vocabularios/fontes_de_verificacao.json` | boletins do TJBA e do TRT3 **ligados na rodada**, sem IA; notícias e análise pela IA **desligadas** | leitura dos boletins: 99,4% nos dois; notícias: 5 de 12 teses iguais; 174 enunciados confirmados, 2 divergências |
| Planilha de repercussão geral do STF (brief 048) | `fontes/stf_planilha_rg.py`; `coletar stf-planilha-rg`; arquivo posto pelo dono em `dados/entrada/stf/` | pronto, na rodada | 1.511 temas; 10 teses novas; 63 temas com suspensão nacional informada |
| Trânsito em julgado e tese contrariada (brief 048) | `efeito.py`, `leitura.py`, `ligacoes.py`; `ligar-temas`; `superados_pelo_stf.json`, `efeito_concedido.json` | pronto; calculado na leitura | 371 IRDR e IAC de 2º grau contam (eram 514); 7 teses do STJ contrariadas; 324 ligações |
| Relatório de qualidade (brief 041) | `qualidade.py`; comando `qualidade`; `dados/relatorios/qualidade_*.md` | pronto | contagens iguais às do banco |
| Exportação (briefs 029, 036, 037, 039 e 048) | `exportacao.py`, `efeito.py`; `exportar canonico [--se-mudou]`, `exportar pandora-96`; `docs/contrato_exportacao_v1_2.md`; `dados/exportacoes/ULTIMA.json` aponta o arquivo mais novo | pronto, contrato 1.2; a importação pelo pandora_96 depende da confirmação dele sobre os briefs 080 a 086 | 11.982 enunciados na canônica, 2.635 contam como vinculantes; 10.959 TXT para o pandora_96, em teste |
| Cópia de segurança (brief 028) | `src/claw_precedentes/copia.py`; `copia-seguranca`, `restaurar-copia` | pronto; recusa sem `destino_copia` | prova real em pasta temporária: 9.804 arquivos conferidos |
| Rodada completa (briefs 030, 036 e 041) | `scripts/coleta_semanal.sh`; `scripts/agendamento.sh`; `config/launchd/…plist.exemplo` | pronto; rodada à mão pelo dono, sem agendamento | rodada real de 25 a 26/12: 10h41, nenhum passo com falha, 7 fontes puladas ou com falha (a TNU já corrigida) |
| Repositório | `github.com/sidarta1975/claw_precedentes` | `main` igual a `origin/main` | — |

### Acervo coletado (coletas reais de 2026-11-30 a 2026-12-25)

| Tribunal | Espécie | Fonte | Enunciados | Saltos | Nível |
|---|---|---|---|---|---|
| STJ | temas (repetitivo, relevância, IAC, controvérsia, SIRDR, PUIL) | dados abertos, `Temas.csv` | 2.403 (40 com tipo não informado pelo STJ) | — | coletado |
| STJ | súmulas | PDF oficial de enunciados | 676 | 0 | coletado |
| STJ | súmulas | página oficial | — | — | `SEM_COLETA_AUTOMATICA` (Cloudflare) |
| STF | súmulas vinculantes | página oficial | 63 | 0 | coletado |
| STF | súmulas | página oficial | 736 | 0 | coletado |
| STF | temas de repercussão geral com tese | JSON da página de teses | 1.292 | 163 (temas sem tese) | coletado |
| TST | súmulas | Livro de Súmulas, OJs e PNs (RTF oficial, 26/09/2025) | 463 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | OJs (Pleno 13, SBDI-1 421, SBDI-1T 79, SBDI-2 158, SDC 38) | idem | 709 (67 canceladas sem texto) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | precedentes normativos | idem | 120 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TST | IRR (322), IAC (3) e IRDR (2) | páginas do NUGEPAC | 327 (1 sem texto) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TSE | súmulas | página oficial e PDF em `www.tse.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` (`robots.txt` responde 403, Akamai; relido em 2026-12-25) |
| STM | súmulas | página oficial (`www.stm.jus.br/processos/sumulas`) | 18 (6 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` (selo "Expirado"; conferir com Pangea/BNP) |
| STM | temas repetitivos, IRDR, IAC | — | — | — | não encontrados em fonte permitida (`jurisprudencia.stm.jus.br` proíbe tudo) |
| TNU | súmulas | lista e página de cada súmula (CJF) | 89 (11 canceladas, 4 alteradas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TNU | temas representativos | coleção oficial do CJF | 402 (382 com tese) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | súmulas | PDF oficial (16/09/2025) | 165 (4 revogadas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | IRDR | lista e páginas do NUGEPNAC | 64 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | IAC | lista e páginas do NUGEPNAC | 6 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | súmulas | página oficial | 136 (5 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | IRDR | lista oficial | 38 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF4 | IAC | lista oficial | 13 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF3 | todos | `www.trf3.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (tempo esgotado) |
| TRF1 | todos | `www.trf1.jus.br` | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt proíbe) |
| TRT4 | súmulas | página oficial | 142 (35 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT4 | teses jurídicas prevalecentes | página oficial | 9 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT1 | súmulas, teses, IRDR, IAC | Pangea do TRT4 (portal com robots.txt 403) | 69, 13, 37, 3 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT2 | súmulas, teses, IRDR, IAC | Pangea do TRT4 | 80, 25, 46, 10 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT15 | súmulas | PDF oficial (versão compilada 15/06/2026) | 146 (25 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT3 | súmulas, teses, IRDR, IAC | Pangea do TRT4 | 73, 23, 52, 1 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT4 | IRDR, IAC | Pangea do TRT4 | 42, 4 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRT15 | teses, IRDR, IAC | Pangea do TRT4 | 10, 27, 1 | 2 | `CERTIFICADO_COM_RESSALVAS` |
| TNU | questões de ordem (`ENUNCIADO:QO`) | lista oficial | 59 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJSP | súmulas da Turma de Uniformização (`ENUNCIADO:TURMAUNIF`) | PDF oficial | 10 (3 revogadas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJMG | súmulas | PDF oficial (nov/2026) | 93 (10 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | IRDR | página de temas admitidos | 38 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | IAC | página de temas admitidos | 6 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRS | súmulas | PDF em /static/ | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt) |
| TJRJ | IRDR, IAC | API do Portal do Conhecimento | 56, 10 | 3 | `CERTIFICADO_COM_RESSALVAS` |
| TJPR | IRDR | página de IRDR admitidos (regra tjpr_v1) | 61 (8 sem texto) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF6 | IRDR | tabela do NUGEPNAC (identificador: número do processo) | 2 | — | `CERTIFICADO_COM_RESSALVAS` |
| TRF6 | IAC | tabela do NUGEPNAC (numeração oficial) | 5 | 1 | `CERTIFICADO_COM_RESSALVAS` |
| TRF5 | IRDR | PDF de levantamento (regra trf5_v1; número do processo) | 33 | — | `CERTIFICADO_COM_RESSALVAS` |
| TRF5 | IAC | PDF de levantamento (regra trf5_v1) | 3 (1 sem texto) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRF2 | súmulas | página oficial | 62 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRU2 | súmulas | página do TRF2 | 65 (4 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRU5 | teses | página do JEF/TRF5 (número do processo) | 156 | — | `CERTIFICADO_COM_RESSALVAS` |
| TRU6 | teses | página de teses e representativos do TRF6 | 19 (1 suspensa) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TRU1, TRU3, TRU4 | súmulas e teses | sites do TRF1, TRF3 e TRF4 | — | — | `SEM_COLETA_AUTOMATICA` em 2026-12-01 (robots.txt, sem resposta, robots.txt) |
| TRT09, TRT05, TRT12, TRT06, TRT18, TRT10, TRT07, TRT08 | súmulas, teses, IRDR, IAC | Pangea do TRT4 (teses do TRT6 pela página oficial) | 851 + 3 | 10 | `CERTIFICADO_COM_RESSALVAS` |
| TJPB, TJAM | IRDR | páginas do NUGEP | 19, 11 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJRN, TJSE, TJAP | todos | site próprio | — | — | `SEM_COLETA_AUTOMATICA` (robots.txt); IAC pelo Pangea/BNP |
| TRT11, TRT14, TRT17, TRT19, TRT20, TRT21, TRT23, TRT24 | súmulas, teses, IRDR, IAC | Pangea do TRT4 | 309 | 11 | `CERTIFICADO_COM_RESSALVAS` |
| TRT13, TRT22 | todos | site próprio | — | — | `SEM_COLETA_AUTOMATICA` (robots.txt); IAC pelo Pangea/BNP |
| TJMMG | súmulas | página oficial (regra tjmmg_v1) | 9 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TREs (27), TJMSP | — | — | — | — | `SEM_COLETA_AUTOMATICA` (robots.txt) |
| STF | temas de repercussão geral sem tese | página de cada tema | 163 (QUESTAO) | ligados aos saltos | `CERTIFICADO_COM_RESSALVAS` |
| STF | temas de repercussão geral 1456 a 1510 | consulta pública do Pangea/BNP, do CNJ (brief 044) | 55 (12 com tese); mais 13 teses de temas que o banco só tinha com a questão (brief 045) | — | `CERTIFICADO_COM_RESSALVAS` |
| STF | ADI, ADC, ADO, ADPF | — | — | — | `SEM_COLETA_AUTOMATICA` (sem lista oficial; Pangea/BNP) |
| TJSC | súmulas | tabela da página oficial | 68 (7 revogadas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJBA | súmulas | página do NUGEPNAC | 17 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJDFT | súmulas, IRDR, IAC | páginas oficiais (regra tjdft_v1) | 29, 22, 1 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJCE | súmulas | PDF oficial comentado (regra tjce_v1) | 72 (7 canceladas) | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJMS | súmulas, IRDR, IAC | páginas oficiais | 4, 21, 1 | 0 | `CERTIFICADO_COM_RESSALVAS` |
| TJES, TRF1, TJBA, TJGO, TJSC, TRF3, TJAP, TRT22, TRT13, TJSE, TJMT, TJPA, TJMA, TJCE, TJPE, TJRN, TRF2, TRT16, STM | IRDR, **sem a tese** | consulta pública do Pangea/BNP (brief 047) | 609 (502 com a questão; nenhum conta como vinculante) | — | `CERTIFICADO_COM_RESSALVAS` |
| TJGO, TJPE, TJES, TJPA, TRF3 | súmulas | consulta pública do Pangea/BNP (brief 045) | 83, 168, 23, 32, 42 (11 sem texto) | 32 | `CERTIFICADO_COM_RESSALVAS` |
| TJGO, TJPE, TJMA, TJRN, TJSE, TJAP, TJSC, TJES, TJPA, TJCE, TJBA, TRF1, TRF2, TRF3, TRT13, TRT22 | IAC | consulta pública do Pangea/BNP (brief 045) | 153 (79 contam como vinculantes) | — | `CERTIFICADO_COM_RESSALVAS` |
| TJGO, TJPE, TJMA (súmulas) | — | — | — | — | `SEM_COLETA_AUTOMATICA` (anti-robô, robots.txt, Turnstile) |
| TJMT, TJPA, TJBA (IRDR/IAC), TJMA (IRDR), TJCE (IRDR) | — | — | — | — | pendência técnica do brief 019 (API GraphQL, portal JS, formulário, texto fora do HTML, imagem) |

Em todas as fontes, a segunda coleta gravou 0 enunciados, 0 versões, 0 eventos e 0 saltos.

## 3. Em andamento

Fila de briefs em `docs/fila_briefs.md` (briefs 013 a 033), processada em modo automático pelo Claude Code (`AGENTS`, seção 7) com o padrão `docs/briefs/padrao_coleta_por_tribunal_2026-12-01.md` e o roteiro `docs/roteiro_tribunais_2026-12-01.md`.

## 4. Parado

| O quê | Motivo |
|---|---|
| Importação no `pandora_96` | depende da confirmação, pelo próprio `pandora_96`, de que os briefs 080 a 086 foram concluídos, e do preenchimento do identificador externo nos 2.896 documentos da planilha do dono |

## 5. Decisões em vigor

- IRDR e IAC de 2º grau só vinculam com trânsito em julgado ou decisão expressa que dê força vinculante ao acórdão (2026-12-27).
- Tese do STJ contrariada pelo STF não conta como vinculante; a lista é aprovada pelo dono (2026-12-27).
- A planilha do STF é exportada à mão pelo dono; o programa só a lê (2026-12-27).
- Notícia serve para conferir e nunca vira texto de enunciado. Tese copiada entra por documento oficial com tribunal, processo, relator e data (2026-12-26) ou por duas fontes independentes com o mesmo texto, ao menos uma boletim ou página de tribunal, em tema que o tribunal já registra como julgado (2026-12-27).
- IRDR do Pangea/BNP entra só com número, situação e questão, sem a tese (2026-12-27).
- PUIL do STJ é tese sem nível; controvérsia e SIRDR ficam só na exportação canônica (2026-12-27).
- STF: no máximo 200 acessos por rodada; súmulas e temas sem tese em rodízio de 40; `--completo` só à mão (2026-12-26).
- Pangea/BNP: só entra a espécie com 95% ou mais de textos iguais aos oficiais (2026-12-26).
- Consulta pública do Pangea/BNP liberada para a rotina, em ritmo baixo; para de ser usada se o CNJ proibir ou se o site bloquear (2026-12-26).
- Sem agendamento automático: a rodada completa é feita à mão pelo dono (2026-12-26).
- Efeito em três valores (`VINCULANTE`, `OBSERVANCIA`, `ORIENTACAO`), ao lado da escala de níveis, que não muda (2026-12-24).
- Tese julgada do TST sem acórdão publicado não conta como vinculante (2026-12-25).
- Tema com repercussão geral negada não sai como `vigente` nem com efeito (2026-12-25).
- Arquivo novo após a coleta semanal, só quando houver mudança; os antigos ficam (2026-12-25).
- Banco próprio, só de acréscimo, independente de consumidor (2026-11-28).
- Padrão de dados e de classificação do `pandora_96` (2026-11-28).
- Identificador estável `TRIBUNAL:ESPECIE[:ORGAO]:NUMERO`, órgão em segmento próprio (2026-11-29).
- Nenhum `INSERT OR REPLACE` no código de gravação (2026-11-29).
- Modelo local igual ao do `pandora_96` (hoje `gemma4:12b-mlx`), na porta 11434, com a vez pedida ao `porteiro` (2026-12-25).

## 6. Regras próprias do projeto

- Ver `AGENTS_claw_precedentes.md`, seção 4.

## 7. Pendências

- Decisões do dono listadas no anexo B do plano (2026-11-28).
- Destino da cópia de segurança (2026-11-28): definir `destino_copia` em `config/config.toml`; o teste real de restauração no destino aguarda isso (2026-12-01).
- STF: `portal.stf.jus.br` recusa o acesso desde 2026-12-25 (`robots.txt` responde 403); a repercussão geral é acompanhada pelo Pangea/BNP; súmulas e súmulas vinculantes são de 2026-12-01 e não têm fonte reserva (2026-12-26).
- STF: tema 63 com fontes do próprio STF divergentes, mantido; temas 155, 309, 533, 858, 1071 e 1412 com a publicação do acórdão a conferir (2026-12-27); a leitura da página de andamento, onde ficam as teses recentes, ainda não foi provada com a página real (o site responde 403); a Súmula 131 do site repete o texto da 130 (2026-12-26).
- Oito repetitivos do STJ que também parecem contrariados pelo STF (4, 18, 303, 304, 313, 340, 491 e 492): aguardam o dono (brief 048, 2026-12-27).
- `pet_sint` só olha `situacao.convertida`; precisa usar `conta_como_vinculante` (brief 048, 2026-12-27).
- Temas 266, 950, 1348 e 1507 do STF: julgados e sem tese; nenhum tem duas fontes com o mesmo texto. A rodada continua procurando; não é tarefa do dono (brief 047, 2026-12-27).
- Temas 266, 950 e 1507 saem com o rótulo "Vigente" e só com a questão; corrigir o rótulo num próximo brief (2026-12-27).
- `TRT03:IRDR:47`: o Pangea do TRT4 diz 2024 e o boletim do TRT3 diz 2026; provável erro de ano no Pangea (2026-12-27).
- 145 textos do Pangea/BNP com problema, não usados (107 deles de IRDR); a lista sai no relatório de qualidade (2026-12-27).
- Fora do Pangea/BNP coletado: 82 súmulas e 17 IAC do TJPR e 8 IAC do TJMG (2026-12-26).
- Tabela de situação do STJ e lista de valores de `tipoPrecedente`: preencher depois da primeira coleta real (2026-11-29).
- Súmulas do STJ: sem fonte automática; caminhos sem contornar o bloqueio são pedido ao STJ ou Pangea/BNP (2026-11-30).
- Repetitivos do TST: "Último Movimento" novo em IAC ou IRDR vira quebra até a tabela ser ampliada (2026-12-25).
- Súmulas do TRT6 aguardando o Pangea; conferência das súmulas dos TRTs 8, 9, 12 e 18 com as páginas oficiais (brief 020, 2026-12-01).
- Pendências do brief 022: TRT16 (súmulas em PDF; IRDR/IAC no precedentesWeb); súmulas 1 e 2 do TRT11 com número inválido no Pangea (2026-12-01).
- Pendências técnicas do brief 021: TJAL, TJPI, TJRO, TJTO, TJRR, TJAC; TJAM IAC e súmulas (2026-12-01).
- Pendências técnicas do brief 019: TJMT (GraphQL), TJPA (portal JS), TJBA IRDR/IAC (formulário), TJMA IRDR (texto fora do HTML), TJCE IRDR (imagem) (2026-12-01).
- Representativos de controvérsia da TRU6 e enunciados das Turmas Recursais da 6ª Região: fora do escopo do brief 018 (2026-12-01).
- Questão dos temas da TNU, TJRJ, TJAM e TJPR: a fonte a traz separada, mas está fora da lista do brief 036 (2026-12-25).
- Classificação do acervo: 10.611 de 10.759. Entregá-la a outro projeto depende do conjunto de referência conferido por advogado (2026-12-25).
- Súmulas do STM: conferir as 18 com o Pangea/BNP (2026-12-01).
- Súmulas do TSE: cobertas pelo Pangea/BNP até haver fonte oficial permitida (2026-11-30).
- Escolha definitiva entre os dois `Temas.csv` do STJ: hoje usa o mais recente; confirmar com `--inspecionar` (2026-11-29).

## 8. O que adotou das referências comuns

| Referência | Adotou? | Como ou por que não |
|---|---|---|
| Princípios e texto integral | sim | `AGENTS`, seções 3 e 4 |
| Documentos canônicos com nome do projeto | sim | `AGENTS_`, `CONTEXT_`, `ESTADO_ATUAL_` e `CLAUDE.md` de uma linha |
| Documentos commitados | sim | conflito com o `AGENTS_TEMPLATE` levado ao mantenedor |
| Código copiado do `jurimetria_comum` | sim | brief 002 |
| `porteiro` | sim | briefs de classificação |
