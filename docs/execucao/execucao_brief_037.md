# Execução do brief 037 — Registros que ainda contam como vinculantes sem dever

Data: 2026-12-25. Modo automático (`AGENTS`, seção 7), com aprovação do dono na mesma data.

**Resultado:** os sete registros foram corrigidos, e nenhum outro mudou.

| Aceite | Esperado | Medido |
|---|---|---|
| Gate | verde | verde (519 testes) |
| `conta_como_vinculante` | de 2.478 para 2.472 | 2.472; saem os seis da tabela do brief |
| Item 2 do `TRT03:IRDR:10` | em `itens_cancelados`, ainda no texto | sim |
| Enunciados com item cancelado | de 9 para 10 | 10 |
| Registros diferentes do arquivo anterior | só os sete | só os sete, nas duas exportações |
| Registros que não podiam mudar | 6 | iguais, e continuam vinculantes |
| Linhas antigas do banco | intactas | intactas em todas as tabelas; só entraram 2 linhas em `entrega` |

| Commit | Conteúdo |
|---|---|
| `b0d4918` | `leitura.py`, `efeito.py`, `exportacao.py`, `textos_sem_tese.json` 1.1 e testes |

## Arquivos novos

| Projeto | O que ler |
|---|---|
| `trf6` e `pet_sint` | `dados/exportacoes/ULTIMA.json`; hoje, `canonico_20261225-170103.jsonl` |
| `pandora_96` | `dados/exportacoes/pandora_96_20261225-170104/` |

A segunda execução de `exportar canonico --se-mudou` não gerou arquivo.

## Os sete registros

| Registro | Conta como vinculante | Rótulo novo |
|---|---|---|
| `TRT08:IRDR:11` | não | Sem tese firmada |
| `TJDFT:IRDR:5` | não | Sem tese firmada |
| `STF:SUMULA_VINCULANTE:30` | não | Pendente de publicação |
| `TRT03:IRDR:19` | não | Sem tese firmada |
| `STJ:TEMA_REPETITIVO:1080` | não | Sem tese firmada |
| `TJDFT:IRDR:11` | não | Superado |
| `TRT03:IRDR:10` | sim | Vigente, com item cancelado: 2 |

## Fase 1 — Proposta

```python
# leitura.py
def rotulo_sem_tese(external_id, sha256_texto) -> str | None
def marca_de_superado(external_id, sha256_texto) -> str | None
# efeito.py: parâmetros novos
def relevancia_negada(situacoes_literais) -> bool
def efeito_de(..., situacoes_anteriores=()) -> Efeito
def rotulo_da_situacao(..., situacoes_anteriores=(), rotulo_sem_tese=None) -> str
```

## Fase 2 — Crítica

1. **Número que não é item.** Em "cancelado o item 2, 5/3/2024", a data podia entrar na lista de itens. A regra recusa número seguido de barra, ponto ou hífen com outro número, número com mais de dois algarismos em cada parte e "5 de março".
2. **Subitem.** `3.1.` no começo da linha é o item 3.1, e não o item 3.

## Fase 5 — Certificação

- **Comparação antes de gravar:** as linhas novas foram comparadas em memória com `canonico_20261225-163151.jsonl` antes do fechamento, e de novo depois, com o arquivo gerado.
- **Tema 1476 do STJ:** a mudança para "Trânsito em Julgado" ainda não aconteceu. Foi testada com dados inventados, e a relevância continua negada.

## Observações para o dono

1. **Quem ler só a situação ainda erra.** `STF:SUMULA_VINCULANTE:30`, `TRT08:IRDR:11`, `TJDFT:IRDR:5`, `TRT03:IRDR:19` e `STJ:TEMA_REPETITIVO:1080` seguem com `situacao.convertida = "vigente"` (e `precedent_status: vigente` no `pandora_96`), porque é o que a fonte informa. O campo certo é `conta_como_vinculante`.
2. **`STJ:TEMA_REPETITIVO:1080`** sai como "Sem tese firmada", pelo rótulo geral. O motivo exato está em `motivo_sem_tese`: a revisão foi julgada, e a tese nova ainda não foi publicada.
3. **Volta automática.** Quando a fonte publicar outro texto para os quatro registros presos à impressão digital, eles saem da tabela. No tema 1080, basta o aviso sair do fim do texto.

## Decisões tomadas sem o dono

1. **O rótulo "Pendente de publicação" fica na tabela**, ao lado do registro, e não no código.
2. **`situacao.data` não muda** no registro superado: continua a data em que a situação foi lida na fonte.
3. **Aviso da pasta de 01/12/2026:** o `NAO_IMPORTAR.txt` dela apontava para a pasta que este brief aposentou. Passou a apontar para a nova.
