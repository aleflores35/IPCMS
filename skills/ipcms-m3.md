---
name: ipcms-m3
description: IPC-MS Modelo M3 — Cédula Rural / Plano Collor (IPC março/1990 vs BTNF — dois-colunas banco × recálculo)
---

# IPC-MS — Modelo M3: Cédula Rural / Plano Collor

## Base legal

- **Plano Collor (mar/1990):** Governo substituiu o IPC (84,32%) pelo BTNF (41,28%) na correção de contratos rurais
- **STJ Súmula 302:** em contratos rurais, o índice de mar/1990 é o IPC (84,32%), não o BTNF
- **STJ Súmula 93:** capitalização mensal de juros é admitida em cédulas de crédito rural
- O litígio é sobre a diferença acumulada ao longo de toda a operação pela aplicação do índice incorreto

## Parâmetros chave

| Campo | Descrição |
|---|---|
| `indice_correto` | Índice determinado pela decisão (ex: "IPC", "IRP", "INPC") |
| `indice_incorreto` | Índice que o banco aplicou (ex: "BTNF", "OTN") |
| `taxa_juros_determinada` | Taxa de juros remuneratórios fixada na sentença |
| `data_base` | Data de emissão da cédula |
| `operacoes_extrato` | Lista de operações com seus lançamentos (raramente extraída automaticamente) |

## Lógica de cálculo — dois-colunas (calculador_m3.py)

```
Para cada lançamento do extrato bancário:
  COLUNA A (banco):
    aplica índice banco + taxa juros banco sobre saldo banco

  COLUNA B (recálculo):
    CORRECAO → aplica índice_correto sobre saldo_recalc
    JUROS    → aplica taxa_juros_determinada sobre saldo_recalc
    AMORTIZ  → idêntico ao banco
    CAPITAL  → idêntico ao banco

  diferenca_linha = saldo_banco - saldo_recalc
```

**Default taxa de juros:** 12% a.a. (0,9489% a.m.) quando não especificado na decisão

## Planilha Excel (uma aba por operação + aba RESUMO)

**Aba por operação:** `Data | Histórico | Débito/Crédito(Banco) | Saldo(Banco) | % Banco | Débito/Crédito(Recálculo) | Saldo(Recálculo) | % Recálculo | Diferença`

**Aba RESUMO:** `Operação | Saldo Banco | Saldo Recálculo | Diferença | Favorável`

**ATENÇÃO:** Os lançamentos do extrato quase nunca são extraídos automaticamente dos PDFs — o perito precisa digitar manualmente na planilha a partir dos extratos físicos/digitais.

## Template Word

`TEMPLATE_M3_CEDULA_COLLOR.docx`

**Campos manuais** (perito preenche): `{{NUMERO_CEDULA}}`, `{{DATA_CEDULA}}`, `{{DATA_VENCIMENTO}}`, `{{DATA_EXCESSO}}`, `{{INDICE_APLICADO_BANCO}}`, `{{BANCO}}`, `{{CORRECAO_IGPM}}`, `{{DEVOLUCOES}}`, `{{CONCLUSAO_GERAL}}`, `{{CONCLUSAO_INDICE}}`, `{{TEXTO_CONCLUSAO_ESPECIFICO}}`

## Alertas frequentes

- `operacoes_extrato` retorna vazio em 95% dos casos — extratos raramente são digitais no processo
- Quando há múltiplas cédulas, cada uma gera uma aba separada na planilha
- Verificar se a decisão abrange apenas mar/1990 (Collor) ou todo o período de encargos
- Algumas decisões fixam IGP-M como índice correto em vez de IPC — leia a transcrição com atenção
- Capitalização: confirmar se é simples ou mensal (afeta significativamente o resultado)
