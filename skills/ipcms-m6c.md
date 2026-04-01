---
name: ipcms-m6c
description: IPC-MS Modelo M6c — Contrato Bancário / Revisão com Parâmetros Judiciais Substitutivos (acórdão fixou taxa/índice diferente do contrato)
---

# IPC-MS — Modelo M6c: Contrato Bancário / Revisão com Parâmetros Judiciais

## Base legal

- O acórdão (ou decisão) substituiu os parâmetros contratuais por parâmetros judiciais:
  - Taxa de juros diferente (ex: banco cobrou 8% a.m., decisão fixa taxa média BACEN ou 12% a.a.)
  - Índice de correção diferente (ex: banco usou IGP-M, decisão fixa INPC)
  - Capitalização diferente (ex: banco usava mensal, decisão fixa simples)
- **Diferença do M6a:** M6a apenas audita; M6c recalcula com os novos parâmetros

## Quando M6c (vs. M6a e M6b)

```
acordao_modifica_sentenca = true
  + parâmetros substitutivos presentes na decisão
    (taxa média, IGP-M, 1% a.m., 12% a.a., capitalização anual...)
→ M6c
```

## Parâmetros chave

| Campo | Descrição |
|---|---|
| `acordao_modifica_sentenca` | `true` — acórdão alterou os parâmetros |
| `taxa_juros_determinada` | Taxa fixada pela decisão (ex: "12% a.a.") |
| `indice_correto` | Índice de correção fixado (ex: "INPC", "IGP-M") |
| `capitalizacao` | Capitalização permitida: "mensal" ou "simples" ou "anual" |
| `juros_moratorios` | Taxa de mora fixada (default: 1% a.m.) |
| `valor_financiado` | Valor original do empréstimo |
| `num_parcelas` | Número de parcelas |
| `data_inicio_contrato` | Data da 1ª parcela |
| `pagamentos` | Lista de pagamentos realizados (raramente disponível) |

## Lógica de cálculo (calculador_m6.py → calcular_m6 com modelo="M6c")

Idêntica ao M6b mas com parâmetros substitutivos em vez de descaracterização:

```
pmt_banco = Price(PV, taxa_contratual, n)
pmt_det   = Price(PV, taxa_determinada, n)

Para cada parcela:
  parcela_devida_banco = pmt_banco + mora_banco
  parcela_devida_det   = pmt_det   + mora_det
  diferenca = parcela_devida_banco - parcela_devida_det
```

## Planilha Excel (ANEXO 01)

Mesma estrutura do M6b: tabela de evolução parcela a parcela com duas colunas (banco × determinado) e diferença acumulada.

## Template Word

`TEMPLATE_M6c_CONTRATO_REVISAO.docx`

## Alertas frequentes

- Ler a decisão com atenção: às vezes o acórdão "fixa taxa média" mas não especifica qual série BACEN → consultar fundamentação
- Distinguir parâmetros do período NORMAL vs. INADIMPLÊNCIA — podem ser diferentes
- Se a decisão fixa capitalização "anual" em vez de mensal, a taxa mensal equivalente muda: `(1 + taxa_aa)^(1/12) - 1`
- Verificar se o recálculo parte do valor original do contrato ou do saldo devedor em determinada data
- Pagamentos realizados: se não estiverem nos autos, o perito precisa solicitar extrato completo ao banco
