# Fila de briefs

Ordem alterada pelo dono em 2026-12-01: 027, 028 e 030 antes de retomar o 018. Processada pelo Claude Code em modo automático (`AGENTS`, seção 7). Comando do dono: `Processe a fila de briefs.`

| Ordem | Brief | Assunto | Situação |
|---|---|---|---|
| 1 | 013 | Onda 1: TNU | feito (questões de ordem coletadas na retomada) |
| 2 | 014 | Onda 1: TJSP | feito (Turma de Uniformização coletada na retomada; 16 versões marcadas REVISAO_HUMANA) |
| 3 | 015 | Onda 2: TRF3, TRF4 e TRF1 | feito (TRF4 coletado; TRF3 e TRF1 sem coleta automática) |
| 4 | 016 | Onda 3: TRT2, TRT15, TRT1, TRT3 e TRT4 | feito (TRT4 e súmulas do TRT15 por página oficial; TRT1, TRT2, TRT3, teses do TRT15 e IRDR/IAC pelo Pangea) |
| 5 | 017 | Onda 4: TJRJ, TJMG, TJRS e TJPR | feito (TJRJ IRDR/IAC; TJMG súmulas; TJRS IRDR/IAC; TJPR IRDR por regra própria; pendentes: súmulas do TJRJ, do TJPR e do TJRS, IRDR/IAC do TJMG) |
| 6 | 027 | Memória dos sites: desaparecimento e mudança de página | feito (3 rodadas reais sem evento falso; código de 027, 028 e 030 em ab79da9) |
| 7 | 028 | Comando de situação e cópia de segurança | feito (prova real em pasta temporária); restauração no destino definitivo aguardando: destino_copia definido pelo dono |
| 8 | 030 | Execução periódica | feito (rodada real 1h04min, 0 falhas); instalação do LaunchAgent é do dono |
| 9 | 018 | Onda 5: TRF6, TRF5, TRF2 e TRUs | feito, com parada: TRF2 IRDR/IAC (PDF com campos fora de ordem — regra por posição, só a tabela sem texto, ou esperar o Pangea/BNP?); coletados TRF6 IRDR/IAC, TRF5 IRDR/IAC, súmulas do TRF2 e da TRU2, teses da TRU5 e da TRU6 |
| 10 | 019 | Onda 6: TJs de médio porte | feito, com parada: PDF em tabela (TJSC IRDR/IAC, TJES); coletados TJSC, TJBA, TJDFT, TJCE e TJMS; TJGO, TJPE e súmulas da TJMA bloqueados; TJMT, TJPA, TJBA IRDR/IAC, TJMA IRDR e TJCE IRDR como pendência técnica |
| 11 | 020 | Onda 7: TRTs de médio porte | feito (854 enunciados de 8 TRTs, quase todos pelo Pangea; teses do TRT6 pela página oficial; súmulas do TRT6 aguardando o Pangea) |
| 12 | 021 | Onda 8: TJs de pequeno porte | feito (IRDR da TJPB e da TJAM; TJRN, TJSE e TJAP bloqueados por robots.txt; demais como pendência técnica) |
| 13 | 022 | Onda 8: TRTs de pequeno porte | feito (309 enunciados de 8 TRTs pelo Pangea; TRT13 e TRT22 bloqueados por robots.txt; TRT16 como pendência técnica) |
| 14 | 023 | Onda 9: TREs e TJMs | feito (9 súmulas do TJMMG; 27 TREs e TJMSP bloqueados por robots.txt; TJMRS como pendência técnica) |
| 15 | 024 | STF: temas sem tese | feito (163 temas pela página de cada tema; LIGACAO com os saltos) |
| 16 | 025 | STF: controle concentrado | feito: SEM_COLETA_AUTOMATICA (sem lista oficial fora de /processos; cobertura pelo Pangea/BNP) |
| 17 | 029 | Exportação canônica e para o pandora_96 | feito, com parada: legal_case_type de CONTROVERSIA, PUIL e SIRDR do STJ (868 fora da exportação para o pandora_96) |
| 18 | 031 | Classificação por IA offline | parado: concordância de 62% (área) e 54% (público/privado) na amostra de 50, abaixo de 80%; acervo não classificado |
| 19 | 035 | Correção da situação dos precedentes: repercussão geral negada, textos que não são tese, temas do STJ sem tipo e itens cancelados | feito (488 temas negados, 46 textos sem tese, 40 temas do STJ sem tipo coletados, 9 enunciados com item cancelado); os três registros fora das regras foram resolvidos no 037 |
| 20 | 036 | Exportação com origem completa, efeito e entrega semanal | feito (contrato 1.1; 10.484 enunciados com origem completa, 2.478 contam como vinculantes); instalação do agendamento e destino da cópia são do dono |
| 21 | 037 | Registros que ainda contam como vinculantes sem dever | feito (7 registros corrigidos; 2.472 contam como vinculantes) |
| 22 | 038 | Troca do modelo local para o gemma4, fila de memória e nova medição da classificação | parado: o cliente do porteiro, copiado sem editar, traz caminho absoluto da máquina, que o `AGENTS` proíbe; abrir exceção no teste de guarda só para esse arquivo? |
| — | 026 | Nova tentativa única: TST e TSE | feito, com parada: ponto final diferente no Tema 272 entre as duas páginas do TST; 327 enunciados do TST coletados; TSE continua bloqueado (403) |
| — | 032 | Pangea/BNP do CNJ | aguardando: credencial de leitura do CNJ |
| — | 033 | Sinais de terceiros | aguardando: decisão do dono sobre as fontes |
| — | 034 | Corte silencioso do prompt na classificação pelo Ollama | substituído pelo 038 |

## Paradas em aberto

- **038, cópia do cliente do porteiro:** (a) exceção no teste de guarda só para esse arquivo, conferida pelo sha256; (b) corrigir o caminho na origem, no `porteiro_local`. Detalhes em `docs/execucao/execucao_brief_038.md`.
- **026, Tema 272 do TST:** as duas páginas oficiais só diferem no ponto final; manter o texto da Tabela Completa? E os repetitivos do TST entram na rodada semanal? Detalhes em `docs/execucao/execucao_brief_026.md`.
- **031, concordância da IA abaixo de 80%:** (a) ajustar o prompt e repetir a amostra; (b) comparar modelos pelo brief 079 do pandora_96; (c) esperar o conjunto de referência do advogado. Detalhes em `docs/execucao/execucao_brief_031.md`.
- **029, tipo de ato de CONTROVERSIA, PUIL e SIRDR do STJ:** o pandora_96 exige legal_case_type de lista fechada; (a) `tese` sem nível; (b) outro valor da lista; (c) só na exportação canônica. Detalhes em `docs/execucao/execucao_brief_029.md`.
- **019, PDF em tabela de várias colunas (TJSC IRDR/IAC; TJES súmulas, IRDR e IAC; vale também para o TRF2 do 018):** o `pypdf` entrega as colunas em sequência, sem fronteira. Opções: (a) regra de extração por posição; (b) só número, processo e situação, sem texto; (c) esperar o Pangea/BNP. Detalhes em `docs/execucao/execucao_brief_019.md`.
- **018, IRDR e IAC do TRF2:** os PDFs de controle (uma página cada) saem do `pypdf` com os campos de temas diferentes fora de ordem. Opções: (a) aprovar regra de extração por posição; (b) coletar só a tabela de IRDR suscitados, sem texto; (c) esperar o Pangea/BNP (brief 032). Detalhes em `docs/execucao/execucao_brief_018.md`.
