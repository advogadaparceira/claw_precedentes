# Execução do brief 042 — STF por fonte reserva, temas da TNU e áreas recusadas

Data: 2026-12-26. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Resultado:** a TNU voltou a ser coletada, e 84 textos recusados pela classificação foram aproveitados. **O STF continua sem fonte que o acompanhe:** o Pangea cobre pouco demais e, pela regra do brief, não foi usado.

Código no commit `6efcc06`; gate verde, 595 testes.

## 1. STF no Pangea

| Espécie | No banco | No Pangea | Cobertura | Textos iguais, entre os comuns | Última atualização | Decisão |
|---|---|---|---|---|---|---|
| Súmula vinculante (`SV`) | 63 | 11 | 17% | 8 de 11 (73%) | 23/02/2023 | não usar |
| Súmula (`SUM`) | 736 | 0 | 0% | — | — | não usar |
| Repercussão geral (`RG`) | 1.455 | 453 (451 comuns) | 31% | 287 de 451 (64%) | 03/12/2026 | não usar |

- O brief pede 95% nas duas medidas. Nenhuma espécie chega perto.
- Entre os temas diferentes, há casos em que o Pangea traz a ementa ou o resultado do julgamento no lugar da tese, ou a tese vazia.
- O Pangea tem dois temas que o banco não tem: 1486 e 1495. Não foram gravados.
- Como nada é usado, não foram escritas a regra de convivência (seção 1 do brief), a frase "acompanhado pelo Pangea" e a lista "a conferir" (seção 5). Seria código sem uso. As quatro fontes do STF continuam como ponto de atenção no relatório de qualidade.
- Os dados do STF no banco são de 01/12/2026. O site do STF não foi acessado.

## 2. Página guardada quando a leitura falha

Quando a fonte levanta `FonteInvalida`, a última resposta vai para `dados/capturas/_falhas/<fonte>/`, com uma ficha `.ficha.json` (endereço, data, código e motivo). O ponto único é `cliente_da_fonte`, em `coleta/captura.py`, usado pelos quatro comandos de coleta. O relatório de qualidade mostra o caminho.

## 3. Temas da TNU

- **O que mudou:** o CJF trocou o sistema do site. O endereço é o mesmo, sem desafio e sem depender de JavaScript. Cada tema era uma tabela e agora é um cartão; a paginação também mudou.
- **Leitura nova:** 402 temas em 11 páginas. A página declara o total (402), e a coleta para sem gravar se o total lido for outro.
- **Comparação antes de gravar**, sobre uma cópia do banco: 1 texto diferente em 402 (0,2%; o limite era 2%). É mudança real, no Tema 130.
- **Erro evitado:** a página nova escreve "Ainda não há tese firmada." onde antes deixava vazio. Sem tratamento, 20 temas sairiam com essa frase no lugar da questão.

Gravado no banco:

| Tema | Mudança |
|---|---|
| 130 | texto com "(VIDE TEMA 375/TNU)"; situação "Julgado - Superado pelo Tema 375/TNU" |
| 306 | "Em Revisão - Tema de Relevância 1492/STJ" |
| 389 | "Sobrestado - Tema 1497/STF" |
| 400 | "Sobrestado - Tema 1502/STF" |
| 236 | só um espaço a menos na situação |

## 4. Área secundária fora da lista

- Vale a primeira área; as secundárias fora da lista vão para `areas_descartadas`.
- Comando novo: `classificar revalidar`, que não chama a IA.
- **Recusados: de 176 para 92.** Foram aproveitadas 84 respostas: 70 da segunda tentativa e 14 da primeira.
- Mais descartadas: `seguritario` e `rural` (18 cada), `saude` e `educacional` (10 cada).
- Classificados: 10.611 de 10.704. Um texto está na fila, o do Tema 130 da TNU, que mudou.

## Aceite

| # | Item | Resultado |
|---|---|---|
| 1 | Gate | verde, 595 testes |
| 2 | Tabela do STF no Pangea e decisão | sim, seção 1 |
| 3 | Texto ou situação do STF já guardado | nenhum trocado |
| 4 | TNU | voltou a ser coletada |
| 5 | Recusados | 92 (previsão: cerca de 90) |
| 6 | Linhas antigas do banco | intactas, por impressão digital de todas as tabelas |
| 7 | Arquivo dos outros projetos | `canonico_20261226-142038.jsonl`: mudaram só os 402 temas da TNU (397 só na origem, 5 na situação e, destes, 1 no texto) |

## Pergunta ao dono

**O Tema 130 da TNU sai como `vigente`, embora a página diga "Superado pelo Tema 375/TNU".** A tabela de situação lê o começo do texto, "Julgado". Ele já saía como `vigente` antes e não conta como vinculante. O mesmo ocorre com o Tema 87, "Julgado (Revisado pelo Tema 128)". O brief só autoriza mudar o vocabulário para o Pangea, e por isso não mexi. Recomendação: autorizar `superado` e `revisado` para esses dois casos.

## Decisões tomadas sem o dono

1. **Diferença só de espaço não vira versão nova na TNU.** O site novo juntou parágrafos em 46 temas. Fica o texto guardado, que tem os parágrafos. Gravar 46 versões não teria volta, porque o banco só recebe acréscimos; deixar de gravar tem.
2. **A medição do Pangea usou as funções do módulo, e não o comando.** O `coletar-pangea` só aceita as espécies dos TRTs. Foi uma pesquisa por espécie, sem gravar. As espécies do STF não foram liberadas no comando, para que ninguém as colete por engano.
3. **As duas coletas completas da TNU:** a primeira sobre uma cópia do banco, para comparar antes de gravar; a segunda no banco verdadeiro. A prova de que repetir não grava nada foi feita na cópia, com as páginas já baixadas.
4. **A revalidação só mexe em textos recusados nas duas tentativas** e guarda o número do evento de origem.

## Pendências

- STF: falta fonte. O caminho conhecido é o Pangea/BNP do CNJ (brief 032), que aguarda credencial de leitura.
- TRU da 5ª Região e IRDR do TJPB: fora do escopo; a próxima rodada tenta de novo.
