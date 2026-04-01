---
name: ipcms-m6b
description: IPC-MS Modelo M6b — Contrato Bancário / Mora Descaracterizada (banco cobrou juros abusivos na inadimplência que descaracterizam a mora)
---

# IPC-MS — Modelo M6b: Contrato Bancário / Mora Descaracterizada

## Base legal

- **STJ Súmula 380:** a simples propositura da ação de revisão de contrato não inibe a caracterização da mora do devedor
- **STJ Súmula 379:** nos contratos bancários não regidos pelo CDC, não incide limitação de juros
- **Mora descaracterizada:** ocorre quando o credor (banco) cobra encargos abusivos durante a inadimplência — isso descaracteriza a mora do devedor, tornando indevida a cobrança de encargos moratórios
- Jurisprudência: cobrança de comissão de permanência cumulada com outros encargos (multa + juros mora) descaracteriza a mora

## Quando M6b (vs. M6a e M6c)

```
mora_descaracterizada = true  →  M6b  (prioridade máxima em contratos bancários)
acordao com parâmetros substitutivos → M6c
sem essas condições → M6a
```

## Parâmetros chave

| Campo | Descrição |
|---|---|
| `mora_descaracterizada` | `true` — campo que aciona M6b |
| `comissao_permanencia` | Taxa de comissão de permanência cobrada |
| `juros_moratorios` | Taxa de juros moratórios cobrada |
| `multa_contratual` | Percentual de multa |
| `juros_remuneratorios` | Taxa de juros normais (período normal) |
| `numero_contrato` | Número do contrato |
| `saldo_devedor` | Saldo na data de referência |
| `data_saldo` | Data de referência do saldo |

## Lógica de cálculo (calculador_m6.py → calcular_m6)

Recalcula as parcelas substituindo os encargos do período de inadimplência:

```
Para cada parcela:
  BANCO:     pmt_banco = Price(PV, taxa_banco, n) + mora_banco (juros mora + multa + comissão perm.)
  CORRETO:   pmt_det   = Price(PV, taxa_determinada, n) + mora_det (apenas 1% a.m. simples)
  diferenca  = pmt_banco - pmt_det
  acumulado  += diferenca
```

**Tabela Price:** `PMT = PV × [i(1+i)^n] / [(1+i)^n - 1]`

## Planilha Excel (ANEXO 01)

Colunas: `Nº | Parcela Contratual | Vencimento | Data Pgto | Dias Atraso | Parcela Recalculada | Mora | Valor Devido | Valor Pago | Diferença | Saldo Banco | Saldo Determinado`

## Template Word

`TEMPLATE_M6b_CONTRATO_MORA.docx`

## Alertas frequentes

- A descaracterização da mora beneficia o devedor: se a mora está descaracterizada, os encargos moratórios (multa + juros mora) são indevidos durante o período de inadimplência
- Verificar se a decisão afasta apenas a comissão de permanência ou todos os encargos do período de mora
- Cumulação de comissão de permanência + multa + juros mora = descaracterização (STJ pacificado)
- Cumulação de comissão de permanência isolada (sem multa + juros mora) = admitida
- Verificar se o contrato tem TARIFA de inadimplência além da comissão — tratamento diferente
