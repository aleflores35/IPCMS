---
name: ipcms-m5
description: IPC-MS Modelo M5 — Securitização de Dívida Rural PESA/RECOOP (Lei 9.138/95 — comparação cobrado vs. devido pelo programa)
---

# IPC-MS — Modelo M5: Securitização PESA/RECOOP

## Base legal

- **Lei 9.138/95** — PESA (Programa de Securitização de Dívidas de Produtores Rurais)
- **Resolução BACEN 2.471/98** — normas operacionais do PESA
- **MP 2.196-3/2001** — RECOOP (recuperação de cooperativas agropecuárias)
- **Lei 11.322/06** — renegociação adicional de dívidas securitizadas
- **Art. 5º Lei 9.138/95:** juros máximos de 3% a.a. sobre parcelas securitizadas
- **Índices admitidos:** IGP-M, IPCA, INPC, TR, IPC-DI

## O que é securitização aqui

A dívida rural foi renegociada com a União/BNDES sob condições especiais (desconto, prazo longo, juros baixos). O banco agente administra as parcelas. O litígio surge quando o banco:
1. Aplica índice de correção não admitido pelo programa
2. Cobra juros acima de 3% a.a. sobre a parcela securitizada
3. Mistura parcelas securitizadas com parcelas ainda no banco (tratamentos diferentes)

## Parâmetros chave

| Campo | Descrição |
|---|---|
| `programa_securitizacao` | "PESA" ou "RECOOP" |
| `numero_contrato_pesa` | Número do contrato de securitização |
| `banco_agente` | Banco administrador |
| `valor_securitizado` | Saldo renegociado (R$) |
| `data_securitizacao` | Data da securitização |
| `data_primeira_parcela` | Início das parcelas |
| `num_parcelas_pesa` | Número de parcelas (máx. 240 = 20 anos) |
| `indice_pesa` | Índice correto do programa (ex: IGP-M) |
| `indice_aplicado` | Índice que o banco usou |
| `taxa_juros_banco` | Taxa que o banco cobrou |

## Lógica de cálculo (calculador_m5.py)

**Modo manual** — gera estrutura de 3 ANEXOS para preenchimento:

```
ANEXO 01 (banco): para cada parcela
  indice_banco | fator_banco | juros | amortização | seguro/IOF | TOTAL COBRADO

ANEXO 02 (PESA): para cada parcela
  indice_pesa | fator_correcao | saldo_anterior | correção | juros 3%aa | PARCELA DEVIDA

ANEXO 03 (diferença):
  TOTAL COBRADO - PARCELA DEVIDA = DIFERENÇA por parcela + acumulado
```

## Planilha Excel

3 abas: `ANEXO 01 - BANCO | ANEXO 02 - PESA | ANEXO 03 - DIFERENÇA` + aba `AVISOS`

## Template Word

`TEMPLATE_M5_SECURITIZACAO.docx`

## Alertas críticos

- **Distinção fundamental:** parcelas pagas diretamente à União vs. parcelas ainda geridas pelo banco têm contabilização diferente
- Se o programa for PESA, verificar se houve renegociação adicional pela Lei 11.322/06 (novo prazo)
- O período de apuração pode ser de décadas — planilha potencialmente grande
- Extratos do PESA/RECOOP são fornecidos pelo BNDES/Tesouro, não pelo banco
- Taxa 3% a.a. é o máximo — mas pode ser menor se contrato previr
- Verificar se o litígio é sobre o banco agente cobrar a mais OU sobre o valor renegociado em si (são causas diferentes)
