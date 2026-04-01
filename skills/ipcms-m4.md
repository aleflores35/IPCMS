---
name: ipcms-m4
description: IPC-MS Modelo M4 — Cédula Rural / Revisão Contratual (mesma lógica dois-colunas do M3 sem o evento Collor)
---

# IPC-MS — Modelo M4: Cédula Rural / Revisão Contratual

## Base legal

- Revisão geral de encargos de cédulas de crédito rural sem o evento específico do Plano Collor
- **Lei 4.829/65** e **Decreto-lei 167/67** — regulam o crédito rural
- **Resolução BACEN 2.682/99** — parâmetros de inadimplência
- Geralmente envolve substituição da taxa de juros contratada por taxa menor fixada na decisão

## Diferença em relação ao M3

| M3 | M4 |
|---|---|
| Evento específico: Collor mar/1990 (IPC vs BTNF) | Revisão geral de encargos sem evento pontual |
| Índice fixo: IPC 84,32% | Índice variável: o que a decisão determinar (INPC, IGP-M, etc.) |
| STJ Súmula 302 | Fundamentação varia por caso |

**Mesma lógica de cálculo** — `calcular_m4()` chama `calcular_m3()` com parâmetros diferentes.

## Parâmetros chave

| Campo | Descrição |
|---|---|
| `indice_correto` | Índice de correção determinado (ex: "INPC", "IGP-M", "IRP") |
| `taxa_juros_determinada` | Taxa de juros fixada pela decisão |
| `data_base` | Data de emissão da cédula |
| `capitalizacao` | "mensal" ou "simples" |
| `operacoes_extrato` | Lançamentos (raramente extraídos automaticamente) |

## Lógica de cálculo (calculador_m3.py → calcular_m4)

Idêntica ao M3: dois-colunas (banco × recálculo) com o índice e taxa determinados pela decisão.

```
COLUNA A: banco aplicou taxa_contratual + indice_banco
COLUNA B: recálculo com taxa_juros_determinada + indice_correto
diferenca = saldo_banco - saldo_recalc
```

## Planilha Excel

Mesma estrutura do M3:
- Aba RESUMO com totalizações por operação
- Uma aba por operação com lançamentos detalhados

## Template Word

`TEMPLATE_M4_CEDULA_REVISAO.docx`

## Alertas frequentes

- O classificador usa M4 como fallback para cédulas rurais sem Collor e sem securitização
- Atenção ao tipo de capitalização: STJ admite capitalização mensal em cédulas rurais (Súmula 93), mas a decisão pode limitar a simples
- Se a decisão não especifica índice, consultar a fundamentação da sentença para inferir
- Verificar se a revisão é de todo o contrato ou apenas de determinado período
