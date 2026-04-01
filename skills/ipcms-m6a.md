---
name: ipcms-m6a
description: IPC-MS Modelo M6a — Contrato Bancário / Auditoria de Conformidade (verifica se banco seguiu parâmetros contratuais e compara com taxa BACEN)
---

# IPC-MS — Modelo M6a: Contrato Bancário / Auditoria de Conformidade

## Base legal

- **CDC art. 51** — cláusulas abusivas em contratos de consumo
- **Resolução BACEN 3.516/07** — transparência em operações de crédito
- **Circular BACEN 2.957/99** — informações sobre taxas de juros
- Não envolve recálculo com parâmetros substitutivos — apenas verifica se o banco seguiu o próprio contrato e se a taxa está dentro da média de mercado

## Diferença entre M6a, M6b e M6c

| Modelo | Quando usar |
|---|---|
| **M6a** | Auditoria: verificar conformidade com contrato + comparação BACEN |
| **M6b** | Mora descaracterizada: banco cobrou juros abusivos na inadimplência |
| **M6c** | Revisão com parâmetros substitutivos fixados por acórdão |

## Parâmetros chave

| Campo | Descrição |
|---|---|
| `numero_contrato` | Número do contrato bancário |
| `tipo_contrato` | Ex: "Contrato de Abertura de Crédito", "CCB", "CDC" |
| `data_emissao_contrato` | Data de assinatura |
| `juros_remuneratorios` | Taxa contratada pelo banco (% a.m. ou a.a.) |
| `capitalizacao` | "mensal" ou "simples" |
| `saldo_devedor` | Saldo devedor informado pelo banco |
| `data_saldo` | Data de referência do saldo |
| `taxa_mercado_bacen` | Taxa média BACEN para o tipo de operação |
| `m6a_mes_contratacao` | Mês/ano de contratação (para busca BACEN) |
| `m6a_documento_saldo` | Nome do documento que apresenta o saldo (ex: "Demonstrativo de Conta Vinculada") |

## Lógica de cálculo (calculador_m6.py → calcular_m6a)

**Não recalcula parcelas** — apenas organiza os dados para o perito auditar:

```
1. Registra parâmetros contratuais (período normal e inadimplência)
2. Busca taxa média BACEN para o mesmo tipo e período de contratação
3. Compara: taxa contratada vs. taxa BACEN
4. Identifica taxa efetivamente aplicada (calculada a partir dos extratos)
5. Conclui se houve cobrança em conformidade ou excesso
```

## Planilha Excel (2 abas)

**ANEXO 01 - BACEN:** tabela da série histórica BACEN para o tipo de contrato
- Colunas: `Data (mês/AAAA) | Série BACEN | Taxa (% a.a.)`
- Perito preenche com dados do SGS (Sistema Gerenciador de Séries Temporais BACEN)

**ANEXO 02 - DEMONSTRATIVO:** evolução financeira da operação
- Perito cola/digita o demonstrativo fornecido pelo banco
- Colunas: `Data | Histórico | Débito/Crédito (R$) | Saldo (R$) | Taxa Aplicada (%)`

## Template Word

`TEMPLATE_M6a_CONTRATO_AUDITORIA.docx`

**Seções:** Parâmetros Contratuais (normal + inadimplência) → Juros Remuneratórios (comparação BACEN) → Evolução do Saldo → Conclusão

## Como buscar taxa BACEN

SGS: `https://www.bcb.gov.br/estatisticas/tabelaestatistica`
- Série 20714: Crédito Pessoal Não Consignado
- Série 25466: CDC — Aquisição de Veículos
- Série 22699: Capital de Giro
- Série 20716: Conta Garantida

## Alertas frequentes

- M6a é o fallback para contratos bancários sem mora descaracterizada nem parâmetros substitutivos
- O demonstrativo de evolução do saldo raramente está digitalizado no processo — solicitar ao banco
- Capitalização mensal em contratos bancários é permitida desde 2001 (MP 1.963-17/2000) — verificar data do contrato
- Se houver acordão com parâmetros substitutivos → reclassificar para M6c
