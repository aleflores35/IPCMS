# VALIDAÇÕES DO CLIENTE — IPC-MS

Registro das validações campo a campo realizadas pelo perito (Bruno) sobre os laudos gerados.

Cada processo tem uma tabela com o que foi extraído, se estava correto e observações.
Erros sistemáticos (2+ processos) viram entrada no `APRENDIZADOS.md`.

---

## Como usar este documento

- `✅ Correto` — campo confirmado pelo perito como correto
- `❌ Errado` — campo errado; registrar o valor correto na observação
- `⚠️ Parcial` — campo com valor aproximado mas não exato
- `🔲 Não validado` — perito ainda não confirmou
- `➡️ N/A` — campo não aplicável a este modelo

---

## 0808845-77.2020.8.12.0001 (L2024.151 — PASEP)

**Modelo:** M2 | **Teste:** 02/04/2026 | **Validado por:** Bruno (aguardando retorno completo)

### Identificação e partes

| Campo | Extraído | Status | Observação |
|-------|----------|--------|------------|
| numero_processo | 0808845-77.2020.8.12.0001 | 🔲 | |
| tipo_acao | AÇÃO DE INDENIZAÇÃO POR DANOS MATERIAIS e MORAIS | ❌ | Deveria vir da capa do Tribunal (Procedimento Comum Cível - PASEP). Fix aplicado em 02/04. |
| vara_comarca | 1ª Vara Cível da Comarca de Campo Grande/MS | 🔲 | |
| requerente_nome | JOACIR DOS SANTOS | 🔲 | |
| requerido_nome | BANCO DO BRASIL S.A | 🔲 | |
| juiz_nome | THIAGO NAGASAWA TANAKA | ⚠️ | Dois juízes no processo em momentos distintos (Tanaka na nomeação, Giuliano nas decisões finais). A extração pegou o da nomeação — correto para o laudo. |

### Nomeação do perito

| Campo | Extraído | Status | Observação |
|-------|----------|--------|------------|
| dia_nomeacao | 30 (março) | ❌ | Cliente indicou que o correto é 11/fevereiro. Aguardando confirmação com o laudo real. |
| mes_nomeacao | março | ❌ | Idem acima — parece ser fevereiro. |
| ano_nomeacao | 2022 | 🔲 | |
| dia_nomeacao_extenso | trinta | ❌ | Idem dia_nomeacao. |

> **Nota:** O próprio laudo pericial do processo continha contradição interna: numeral "29" vs extenso "vinte e seis". A data correta (11/fevereiro) parece estar em página de score baixo. Potencial fix: expandir tier heurístico para páginas de nomeação.

### Produto PASEP

| Campo | Extraído | Status | Observação |
|-------|----------|--------|------------|
| produto_financeiro | PASEP | ✅ | |
| pasep_numero_conta | 1.010.583.668-8 | 🔲 | |
| numero_conta (agência) | 6838-1 / agência 0048-5 | 🔲 | |
| pasep_data_inicial | julho de 1978 | ❌ | Cliente indicou que o correto é junho/1978. Aguardando confirmação. |
| pasep_data_final | dezembro de 2016 | 🔲 | |
| pasep_saldo_inicial | Cz$ 111.467,00 (20/07/1988) | 🔲 | |
| pasep_indices_devidos | ORTN, LBC, OTN, IPC, BTN, TR, TJLP... | 🔲 | |

### Parâmetros técnicos

| Campo | Extraído | Status | Observação |
|-------|----------|--------|------------|
| indice_correto | JF-Benefício Previdenciário / IGP-M (FOPAG) | ⚠️ | Extraído das alegações do autor — não há decisão judicial fixando índices. Incerteza registrada. |
| juros_remuneratorios | 1% a.m. compostos | ⚠️ | Idem — posição do autor, não decisão. |
| data_base | 20/07/1988 | 🔲 | |
| data_citacao | 17/03/2020 | 🔲 | Data da propositura; citação efetiva não localizada. |

### Acórdão

| Campo | Extraído | Status | Observação |
|-------|----------|--------|------------|
| acordao_existe | true | ⚠️ | Acórdão identificado (fls. 500/501) pertence a outro processo (1405134-47.2022). Falso positivo. |
| acordao_resultado | provido | ❌ | Acórdão era de outro processo — não se aplica a este. Contradição detectada automaticamente pelo pipeline. |
| acordao_modifica_sentenca | false | ❌ | Idem. |

### Campos novos (adicionados no Ciclo 2)

| Campo | Extraído | Status | Observação |
|-------|----------|--------|------------|
| decisao_saneamento_texto | Texto completo extraído ✅ | ✅ | Campo estava NULL antes do fix. Agora extraído corretamente. |
| decisao_pontos_controvertidos | 4 pontos extraídos | ✅ | Correto conforme decisão de saneamento. |
| objeto_pericia | Extraído da decisão judicial | ✅ | Antes vinha de petição — fix aplicado no Ciclo 2. |

### Incertezas registradas pelo pipeline

| Incerteza | Pertinente? | Observação |
|-----------|-------------|------------|
| pasep_data_inicial (1972 vs 1978) | ✅ | Correto sinalizar — fonte múltipla |
| indice_correto sem decisão judicial | ✅ | Correto — parâmetros em disputa |
| data_citacao não exata | ✅ | Correto — AR não localizado |
| documentos de outros processos ignorados | ✅ | Comportamento correto |
| dia_nomeacao ambíguo (29 vs vinte e seis) | ✅ | Correto detectar |
| acordao de outro processo | ✅ | Correto sinalizar |

**Resumo:** 11 incertezas no teste de 02/04 (eram 13 antes dos fixes do Ciclo 2 — redução de 15%).

---

## 0805602-14.2019.8.12.0017 (Prestação de Contas)

**Modelo:** M8 | **Fonte:** Relatório técnico do cliente (02/04/2026) | **Validado por:** Bruno

> Processo analisado pelos relatórios técnicos formais entregues pelo cliente.
> Dados de validação a registrar quando disponível o JSON de extração.

| Campo | Observação do relatório técnico |
|-------|--------------------------------|
| tipo_acao | Ação de Prestação de Contas — M8 |
| objeto_pericia | Verificar lançamentos e descontos não autorizados em conta corrente |
| acordao_modifica_sentenca | Acórdão negou provimento — confirmou sentença. Fix aplicado (campo acordao_resultado). |
| decisao_saneamento_texto | Campo ausente antes do fix — agora extraído. |

---

## Template para novos processos

```markdown
## NÚMERO_PROCESSO (CÓDIGO_INTERNO — PRODUTO)

**Modelo:** MX | **Teste:** DD/MM/AAAA | **Validado por:** [Nome]

| Campo | Extraído | Status | Observação |
|-------|----------|--------|------------|
| numero_processo | | 🔲 | |
| tipo_acao | | 🔲 | |
| dia_nomeacao | | 🔲 | |
| produto_financeiro | | 🔲 | |
| ... | | 🔲 | |

**Resumo:** X campos corretos, Y errados, Z não validados.
**Campos com erro sistemático (2+ processos):** → registrar em APRENDIZADOS.md.
```

---

## Documentos de referência enviados pelo cliente

| Arquivo | Data | Impacto no pipeline |
|---------|------|---------------------|
| `RELATORIO TECNICO - 0805602-14.2019.8.12.0017.docx` | 02/04/2026 | Ciclo 2: fixes 1-6 (escopo, acórdão, saneamento, precedência, OCR, jurisprudência) |
| `RELATORIO TECNICO - 0808845-77.2020.8.12.0001.docx` | 02/04/2026 | Ciclo 2: idem + validação campos PASEP |
| `PRINCIPAIS TIPOS DE DECISÕES.docx` | 02/04/2026 | Ciclo 3: hierarquia de decisões (fixes 7-10), novos campos sentenca_texto + embargos_declaracao_texto |
| `A HIERARQUIA DAS DECISÕES.docx` | 02/04/2026 | Ciclo 4: acórdão como output (fixes 11-14), novo campo acordao_instancia, valor "anulado", múltiplos acórdãos com hierarquia STF>STJ>TRF>TJ |
| `A SINTAXE DA CORREÇÃO MONETARIA - EXEMPLO REAL.docx` | 02/04/2026 | Ciclo 5: motor de cálculo (calculadora_monetaria.py), BCB SGS API, fórmula de fator diário, teste de referência R$ 1.500→R$ 2.346 |
| `TABELA CNJ COM_API.xlsx` | 02/04/2026 | Ciclo 5: calculadora honorários CNJ Res. 232/2016 (honorarios_cnj.py), tabela 1.1–1.5 Contábil indexada IPCA-E |

---

## Rastreamento de erros sistemáticos

Erros que aparecem em múltiplos processos são candidatos a fix no pipeline.

| Campo | Processos com erro | Padrão | Status no APRENDIZADOS |
|-------|--------------------|--------|------------------------|
| tipo_acao | L2024.151 | Vem de petição em vez da capa do Tribunal | ✅ Fix aplicado (Ciclo 2) |
| dia_nomeacao | L2024.151 | Data incorreta quando processo tem muitas folhas | ⏳ Aguardando mais amostras |
| pasep_data_inicial | L2024.151 | Mês levemente errado (julho vs junho) | ⏳ Aguardando mais amostras |
| acordao de outro processo | L2024.151 | Acórdão de jurisprudência detectado como do processo | ⏳ Aguardando mais amostras |
