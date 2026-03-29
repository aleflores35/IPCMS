# IPC-MS — Documento de Processo Padrão
**Versão:** 1.0
**Data:** 26/03/2026
**Elaborado com base em:** análise de ~20 processos reais (BRUNO, BRUNO-L2019, BRUNO2)

---

## 1. VISÃO GERAL DO PROCESSO

```
ENTRADA                        PROCESSAMENTO                    SAÍDA
──────                         ─────────────                    ─────
Processo Judicial (PDF)  ───►  Identificação do tipo  ───────► Laudo Pericial (PDF)
  └─ Petição inicial            └─ Seleção do modelo            └─ Código L[ano].[nº]/33
  └─ Decisão judicial                de cálculo
  └─ Documentos juntados         └─ Execução dos cálculos
  └─ Acórdão (se houver)         └─ Redação do laudo
```

### Estrutura de pastas
```
[LOTE]/
└── L[ano].[número]/
    ├── [número CNJ].pdf       ← Processo judicial (entrada)
    └── L[ano]-[número]-33.pdf ← Laudo pericial (saída)
```

---

## 2. ESTRUTURA FIXA DO LAUDO PERICIAL

Todos os laudos seguem esta estrutura, independentemente do tipo de caso:

| Seção | Conteúdo |
|---|---|
| **Capa** | Código L, número do processo, partes, data |
| **I — Introdução** | Nomeação do perito, dados do IPC-MS, escopo |
| **II — Decisão Judicial** | Transcrição literal do despacho/acórdão do juiz |
| **III — Análises e Cálculos** | Metodologia + cálculos (varia por modelo) |
| **IV — Conclusão** | Resultado final (saldo credor/devedor ou achados documentais) |
| **V — Encerramento** | Assinatura do perito, CRC/CREA, data |
| **Anexos** | Planilhas de cálculo ou relação de débitos |

### Dados extraídos do processo para o laudo

| Campo | Origem no processo |
|---|---|
| Número do processo (CNJ) | Capa / cabeçalho da petição |
| Tipo de ação | Petição inicial |
| Vara / Comarca | Endereçamento da petição |
| Nome do juiz | Decisão judicial |
| Requerente (nome, CPF/RG) | Qualificação na petição |
| Requerido (nome, CNPJ) | Qualificação na petição |
| Objeto da perícia / quesitos | Decisão judicial / despacho de nomeação |
| Parâmetros de cálculo | Acórdão ou sentença (taxas, índices, capitalização) |
| Documentos de base (extratos, contratos) | Documentos juntados ao processo |

---

## 3. ÁRVORE DE DECISÃO — SELEÇÃO DO MODELO DE CÁLCULO

### NÍVEL 1 — Tipo de ação judicial

```
Qual é o tipo de ação?
│
├── "ação de exigir contas" / "prestação de contas" / "descontos não autorizados"
│   └── ► MODELO 8 (ver seção 4.8)
│
└── Revisão / Liquidação / Cumprimento de Sentença / Monitória
    └── → NÍVEL 2
```

### NÍVEL 2 — Produto financeiro

```
Qual produto financeiro está no centro da lide?
│
├── "PASEP" / "PIS-PASEP" / "valorização de conta PASEP"
│   └── ► MODELO 2 (ver seção 4.2)
│
├── "caderneta de poupança" + "1989" / "Plano Verão" / "42,72%" / "janeiro/fevereiro de 1989"
│   └── ► MODELO 1 (ver seção 4.1)
│
├── "cédula rural" / "cédula de crédito rural" / "cédula pignoratícia"
│   └── → NÍVEL 3A
│
└── "contrato bancário" / "giro" / "CCB" / "CDC" / "financiamento" / "conta corrente"
    └── → NÍVEL 3B
```

### NÍVEL 3A — Cédula Rural: qual é o objeto?

```
O que se discute na cédula rural?
│
├── "IPC" + "março/1990" OU "84,32%" OU "BTNF" OU "BTN-F" OU "41,28%"
│   └── ► MODELO 3 (ver seção 4.3)
│
├── "juros abusivos" / "capitalização ilegal" / "12% a.a." / "comissão de permanência"
│   (SEM menção ao Plano Collor/BTNF)
│   └── ► MODELO 4 (ver seção 4.4)
│
└── "securitização" / "PESA" / "RECOOP" / "Dívida Ativa da União"
    └── ► MODELO 5 (ver seção 4.5)
```

### NÍVEL 3B — Contrato bancário: o que a decisão judicial determinou?

```
O que o acórdão/sentença mandou fazer?
│
├── Apenas "verificar se os encargos correspondem ao pactuado"
│   (sem fixar parâmetros substitutivos)
│   └── ► MODELO 6a (ver seção 4.6a)
│
├── "mora descaracterizada" (no acórdão)
│   └── ► MODELO 6b (ver seção 4.6b)
│
└── Parâmetros substitutivos fixados (nova taxa, nova capitalização, novo índice)
    └── ► MODELO 6c (ver seção 4.6c)
```

---

## 4. MODELOS DE CÁLCULO

### 4.1 MODELO 1 — Poupança / Plano Verão (1989)

**Quando usar:** caderneta de poupança + jan/fev 1989 + índice aplicado incorreto
**Caso típico:** banco aplicou 22,36% em vez de 42,72%

| Parâmetro | Valor |
|---|---|
| Correção monetária | INPC/IBGE (desde a data do erro) |
| Juros remuneratórios | 0,50% a.m. (capitalização mensal) |
| Juros moratórios | 1,00% a.m. simples (desde a citação) |
| Data base inicial | Data do crédito incorreto (jan ou fev/1989) |
| Data base final | Data do laudo (ou conforme decisão) |

**Fórmula:**
`Diferença apurada × INPC acumulado + juros remuneratórios + juros moratórios simples`

---

### 4.2 MODELO 2 — PASEP

**Quando usar:** conta PASEP + alegação de valorização incorreta

| Parâmetro | Valor |
|---|---|
| Índice de valorização | Tabela oficial STN (Secretaria do Tesouro Nacional) |
| Juros remuneratórios | 3% a.a. |
| RLA | Resultado Líquido Adicional (conforme tabela STN) |
| Período | Desde a abertura da conta até o saque/encerramento |

**Método:** cruzar cada competência do extrato PASEP com o percentual oficial da tabela STN; comparar com o percentual efetivamente aplicado pelo banco.

---

### 4.3 MODELO 3 — Cédula Rural / Plano Collor (verificação pontual)

**Quando usar:** cédula rural + IPC março/1990 (84,32%) vs BTNF (41,28%)

| Parâmetro | Valor |
|---|---|
| Índice correto | BTN-F: 41,28% (março/1990) |
| Índice aplicado pelo banco | IPC: 84,32% |
| Correção da diferença | IGP-M/FGV (desde abril/1990) |
| Juros moratórios | 1% a.m. simples (desde a citação) |
| Abatimento | Valores devolvidos pela Lei 8.088/90 |

⚠️ **Atenção:** É possível que o banco tenha aplicado corretamente o BTNF. Nesse caso, a conclusão será de que não há diferença a apurar.

---

### 4.4 MODELO 4 — Cédula Rural / Revisão Contratual

**Quando usar:** cédula rural + juros abusivos + capitalização indevida (sem Plano Collor)

| Parâmetro | Valor padrão | Observação |
|---|---|---|
| Juros remuneratórios | 12% a.a. | Conforme acórdão |
| Capitalização | Semestral | Conforme acórdão |
| Juros moratórios | 1% a.a. | Conforme acórdão |
| Multa moratória | 2% | Reduzida pelo acórdão |
| Correção monetária | TR ou TJLP | Conforme período |

**Método:** recalcular a evolução do saldo devedor substituindo os encargos contratados pelos limites fixados judicialmente; comparar com o demonstrativo bancário.

---

### 4.5 MODELO 5 — Securitização de Dívida Rural

**Quando usar:** cédula rural + securitização + PESA/RECOOP/Dívida Ativa da União

| Parâmetro | Período normal | Período inadimplência |
|---|---|---|
| Correção monetária | TR | TJLP |
| Para securitizações específicas | PMB Soja | PMB Soja |
| Juros remuneratórios | 12% a.a. | — |
| Juros moratórios | — | 1% a.a. |
| Capitalização | Semestral | Anual |

**Data base final:** data da transferência para Dívida Ativa da União (não a data do laudo).

---

### 4.6a MODELO 6a — Contrato Bancário / Auditoria de Conformidade

**Quando usar:** juiz pede apenas verificação se os encargos são compatíveis com o pactuado

| Parâmetro | Verificação |
|---|---|
| Taxa remuneratória | Comparar com taxa média BACEN do período |
| Comissão de permanência | Comparar com taxa média de mercado (inadimplência) |
| Anatocismo | Verificar capitalização efetiva |

**Resultado:** se dentro dos parâmetros → sem divergência. Não gera planilha de recálculo.

---

### 4.6b MODELO 6b — Contrato Bancário / Mora Descaracterizada

**Quando usar:** acórdão declarou mora descaracterizada

| Parâmetro | Valor |
|---|---|
| Juros remuneratórios | Taxa média de mercado BACEN (data do contrato) |
| Correção monetária | **Nenhuma** |
| Juros moratórios | **Nenhum** |
| Capitalização | Diária (conforme contrato recalculado) |

---

### 4.6c MODELO 6c — Contrato Bancário / Revisão com Parâmetros Judiciais

**Quando usar:** sentença fixa novos parâmetros substitutivos (taxa, capitalização, índice)

| Parâmetro | Fonte |
|---|---|
| Juros remuneratórios | Taxa média de mercado BACEN (data do contrato) |
| Correção monetária | IGP-M/FGV ou índice fixado na sentença |
| Juros moratórios | 1% a.m. (salvo outro percentual fixado) |
| Capitalização | Conforme sentença (geralmente anual) |

---

### 4.8 MODELO 8 — Ação de Exigir Contas / Prestação de Contas

**Quando usar:** ação de exigir contas, prestação de contas, descontos não autorizados

**Método:** verificação documental — sem recálculo de encargos.

| Etapa | Procedimento |
|---|---|
| 1 | Listar todos os lançamentos do extrato |
| 2 | Cruzar com documentos comprobatórios apresentados pelo banco |
| 3 | Identificar débitos SEM comprovação documental |
| 4 | Relacionar os valores não comprovados no Anexo |

**Resultado:** não gera planilha de atualização monetária. O valor sem comprovação é listado para eventual condenação de ressarcimento.

---

## 5. FLUXO OPERACIONAL PASSO A PASSO

```
1. RECEBIMENTO DO PROCESSO
   └─ Registrar: código L[ano].[número], número CNJ, partes

2. LEITURA DA DECISÃO JUDICIAL
   └─ Identificar: tipo de ação, produto financeiro, quesitos do juiz,
                   parâmetros fixados (taxas, índices, capitalização)

3. SELEÇÃO DO MODELO
   └─ Aplicar a Árvore de Decisão (Seção 3)
   └─ Documentar qual modelo foi selecionado e por quê

4. COLETA DOS DADOS BASE
   └─ Extrair do processo: extratos, contratos, demonstrativos bancários,
                           datas, valores, partes

5. EXECUÇÃO DOS CÁLCULOS
   └─ Aplicar o modelo selecionado (Seção 4)
   └─ Gerar planilha de cálculo (Anexo do laudo)

6. REDAÇÃO DO LAUDO
   └─ Seguir a estrutura fixa (Seção 2)
   └─ Código do laudo: L[ano].[número]/33

7. REVISÃO E ASSINATURA
   └─ Conferir parâmetros com a decisão judicial
   └─ Assinar: perito responsável (CRC/CREA)

8. ENTREGA
   └─ PDF final: L[ano]-[número]-33.pdf
   └─ Arquivar na pasta do caso junto ao processo
```

---

## 6. ALERTAS E PONTOS DE ATENÇÃO

| Situação | Ação |
|---|---|
| Processo escaneado sem OCR | Não é possível extrair texto; necessário OCR ou leitura manual |
| Acórdão modifica parâmetros da sentença | Usar sempre o acórdão (decisão mais recente) |
| Múltiplos contratos no mesmo processo | Aplicar modelo individualmente a cada contrato |
| Conclusão desfavorável ao autor (banco acertou) | Documentar claramente; não há valor a apurar |
| "Mora descaracterizada" no acórdão | Força MODELO 6b, independentemente do produto |
| Data base final não especificada | Usar data de elaboração do laudo |

---

*Documento gerado com base na análise de ~20 processos reais do IPC-MS.*
*Atualizar conforme novos tipos de caso forem identificados.*
