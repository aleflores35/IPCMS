---
name: ipcms-m8
description: IPC-MS Modelo M8 — Ação de Exigir Contas / Prestação de Contas (categorização e totalização de lançamentos bancários questionados)
---

# IPC-MS — Modelo M8: Exigir Contas / Prestação de Contas

## Base legal

- **CPC art. 550-553** — ação de exigir contas (procedimento especial)
- **Fase 1:** tribunal determina que o réu preste contas
- **Fase 2 (perícia):** perito analisa as contas apresentadas e apura saldo favorável ou desfavorável
- Não é revisão de contrato — é auditoria dos lançamentos para verificar se o saldo apresentado pelo banco está correto

## Atenção: M8 vs. M2

```
Processo com "exigir contas" + conta PASEP → M2 (não M8)
Processo com "exigir contas" + conta corrente/CC/empréstimo → M8
```

O classificador verifica PASEP antes de "exigir contas" para evitar erro.

## O que o perito analisa no M8

1. **Legitimidade dos lançamentos:** cada débito tem fundamento contratual?
2. **Correção dos valores:** tarifas, encargos, IOF dentro dos limites?
3. **Lançamentos duplicados:** mesmo débito lançado mais de uma vez?
4. **Encargos indevidos:** cobranças sem autorização contratual expressa
5. **Saldo final:** o saldo apresentado pelo banco confere com os lançamentos?

## Categorias de lançamentos (calculador_m8.py)

| Categoria | Descrição |
|---|---|
| CHEQUE | Cheques compensados, retiradas |
| EMPRESTIMO | Liberações, financiamentos, parcelas |
| TARIFA | Tarifas bancárias, serviços |
| IOF | Imposto sobre operações financeiras |
| SEGURO | Seguros vinculados |
| DEBITO | Outros débitos |
| CREDITO | Créditos, depósitos |
| OUTROS | Lançamentos não classificados |

## Lógica de cálculo (calculador_m8.py)

```
Para cada lançamento no extrato:
  categoria = classificar_lancamento(histórico)
  subtotal por categoria

Resultado:
  ANEXO 01: cheques e retiradas
  ANEXO 02: empréstimos e financiamentos
  ANEXO 03: tarifas e encargos
  ANEXO 04: outros lançamentos questionados
  RESUMO:   totais por categoria + saldo final
```

## Planilha Excel (uma aba por categoria + RESUMO)

**Cada aba:** `Data | Histórico | Documento | Débito (R$) | Crédito (R$)`
**RESUMO:** `Categoria | Qtd | Total Débitos | Total Créditos`

**ATENÇÃO:** Os lançamentos quase nunca são extraídos automaticamente — o perito digita a partir dos extratos físicos/digitais juntados ao processo.

## Template Word

`TEMPLATE_M8_EXIGIR_CONTAS.docx`

**Seções:** Período Analisado → Categorizações dos Lançamentos → Conclusão

## Alertas frequentes

- A "segunda fase" da ação de exigir contas é quando a perícia ocorre — verificar se o processo está nessa fase
- Lançamentos de IOF e seguros são frequentemente questionados: verificar se há autorização prévia
- Tarifas: comparar com tabela de tarifas vigente à época (BACEN divulga)
- Verificar se o extrato apresentado pelo banco está completo (sem lacunas de período)
- M8 raramente tem cálculo de juros — o foco é na apuração do saldo correto das contas
