---
name: ipcms-m2
description: IPC-MS Modelo M2 — PASEP (apuração de diferença de rendimentos em conta PASEP/PIS)
---

# IPC-MS — Modelo M2: PASEP

## Base legal

- **Lei 7.998/90** e **LC 26/75** — regulam o PASEP (Programa de Formação do Patrimônio do Servidor Público)
- **Rendimento mínimo garantido:** 3% a.a. + correção monetária (LC 26/75, art. 4º)
- **IPC-DI (FGV):** índice correto para atualização nos períodos em que o banco aplicou BTNF, OTN ou outros índices inferiores
- **RLA (Rendimento Líquido Adicional):** diferença entre o rendimento apurado e o mínimo garantido, quando positivo

## Parâmetros chave

| Campo | Descrição |
|---|---|
| `pasep_numero_conta` | Número da conta PASEP (ex: 1.010.583.668-8) |
| `pasep_titular` | Nome do titular da conta |
| `pasep_banco_administrador` | Banco gestor (ex: Banco do Brasil) |
| `pasep_data_inicial` | Início do período de apuração |
| `pasep_data_final` | Fim do período de apuração |
| `pasep_indices_devidos` | Índice determinado pela decisão (ex: IPC-DI FGV) |
| `juros_remuneratorios` | Taxa de juros moratórios pós-citação (ex: 6% a.a.) |

## Lógica de cálculo (calculador_m2.py)

**Modo manual** — o calculador gera a estrutura de competências (uma linha por mês) para o perito preencher com os valores reais dos extratos:

```
Para cada competência mês/ano:
  REND_BANCO       = rendimento creditado pelo banco (do extrato)
  REND_DEVIDO      = SALDO_ANTERIOR × (fator_indice_correto - 1)
  DIFERENCA        = REND_BANCO - REND_DEVIDO  (negativo = prejudicou o titular)
  JUROS_3PCT       = SALDO_ANTERIOR × (0,03/12)  (mínimo LC 26/75)
  RLA              = max(0, REND_BANCO - JUROS_3PCT)
  SALDO_CORRETO    = SALDO_ANTERIOR + REND_DEVIDO + JUROS_3PCT + RLA
```

## Planilha Excel (aba PASEP)

Colunas: `COMPETENCIA | SALDO ANTERIOR | REND. BANCO | REND. DEVIDO | DIFERENCA | JUROS 3% | RLA | SALDO CORRETO | OBS`

- Uma linha por competência (mês/ano) desde `pasep_data_inicial` até `pasep_data_final`
- Células das colunas 2-8 em branco para preenchimento manual com dados do extrato
- Coluna JUROS 3% pré-calculada: `SALDO_ANTERIOR × (3%/12)`

## Template Word

`TEMPLATE_M2_PASEP.docx`

**Campos automáticos:** `{{NUMERO_CONTA_PASEP}}`, `{{TITULAR_PASEP}}`, `{{BANCO_ADMINISTRADOR}}`, `{{DATA_INICIAL}}`, `{{DATA_FINAL}}`, `{{N_COMPETENCIAS}}`

**Campos manuais** (perito preenche após análise da planilha): `{{SALDO_INICIAL}}`, `{{DIFERENCA_TOTAL}}`, `{{RLA}}`

## Alertas frequentes

- Processo PASEP pode aparecer como "exigir contas" na ação — mas o modelo correto é sempre M2 quando há conta PASEP
- Período de apuração pode ser muito longo (30-40 anos) → planilha com centenas de linhas, normal
- Verificar se a decisão cobre apenas parte do período ou todo o período da conta
- Extratos PASEP históricos raramente são digitalizados — perito solicita diretamente ao banco
- IPC-DI FGV vs IPC-r: confirmar qual índice a decisão especifica
