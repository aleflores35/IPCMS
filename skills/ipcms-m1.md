---
name: ipcms-m1
description: IPC-MS Modelo M1 — Poupança / Plano Verão 1989 (cálculo de diferença de correção monetária em conta caderneta)
---

# IPC-MS — Modelo M1: Poupança / Plano Verão

## Base legal

- **Plano Verão (jan/1989):** Governo congelou a correção da poupança em 22,35% (OTN) quando o IPC real de fevereiro/1989 foi de 42,72%
- **Fundamento:** STJ Súmula 176 — o índice de correção de fev/1989 é o IPC (42,72%), não a OTN
- **Competência:** Cálculo mensal da diferença entre o que o banco creditou e o que deveria ter creditado

## Parâmetros chave

| Campo | Descrição |
|---|---|
| `data_base` | Data de referência do saldo (normalmente jan/1989 ou data do extrato) |
| `SALDO_BASE` | Saldo da conta na data base (perito insere do extrato) |
| `indice_correto` | IPC — 42,72% em fev/1989 (default quando não especificado na sentença) |
| `pct_banco` | Percentual que o banco efetivamente creditou |
| `data_citacao` | Termo inicial dos juros moratórios (1% a.m.) |

## Lógica de cálculo (calculador_m1.py)

```
diferenca_base = SALDO_BASE × (IPC_correto - pct_banco)
total_corrigido = diferenca_base × fator_INPC_acumulado(data_base → data_calculo)
juros_mora = total_corrigido × 1% a.m. × meses_desde_citacao
total_final = total_corrigido + juros_mora
```

## Planilha Excel (ANEXO 01)

Colunas: `Data | Saldo Anterior | INPC (%) | Correção (R$) | Juros Rem. (R$) | Saldo Atualizado (R$)`

- Uma linha por mês desde a data base até a data do cálculo
- INPC de cada mês: tabela em `indices_historicos.py`
- Juros remuneratórios: 0,5% a.m. sobre saldo (salvo decisão diferente)

## Template Word

`TEMPLATE_M1_POUPANCA.docx`

**Campos automáticos:** `{{NUMERO_PROCESSO}}`, `{{REQUERENTE_NOME}}`, `{{SALDO_BASE}}`, `{{DATA_BASE}}`, `{{PCT_BANCO}}`, `{{PCT_CORRETO}}`, `{{DIFERENCA_BASE}}`, `{{TOTAL_CORRIGIDO}}`, `{{TOTAL_JUROS_MORA}}`, `{{TOTAL_FINAL}}`

## Alertas frequentes

- `SALDO_BASE` raramente está nos PDFs — perito precisa informar do extrato bancário original
- Se a sentença não especifica o índice, usar IPC 42,72% como default com aviso
- Verificar se a decisão inclui apenas fev/1989 ou período maior (jan/1989 a mar/1990)
- Verificar se há correção pelo INPC pós-Plano Verão ou apenas a diferença pontual
