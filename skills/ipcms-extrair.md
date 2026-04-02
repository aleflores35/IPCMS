---
name: ipcms-extrair
description: Extração 2-pass de dados jurídicos de PDFs para laudos periciais IPC-MS (schema, regras absolutas, campos críticos, aprendizados dos testes)
---

# IPC-MS — Extração de Dados

## Pipeline de extração (MVP/extrator.py)

**2-pass com roteamento LLM:**
1. Heurística local classifica páginas em 3 tiers (CRITICA / SECUNDARIA / BAIXA) sem API
2. Gemini 2.5 Flash valida tier SECUNDARIA em lotes de 100k chars
3. Pass 1: Claude Sonnet 4.6 / Gemini extrai schema completo das páginas CRITICAS
4. Pass 2: foca só nos campos ainda nulos, usando páginas SECUNDARIAS

**Roteador:** prompt ≤ 120k chars → `claude-sonnet-4-6`; prompt > 120k → `gemini-2.5-flash`

---

## REGRAS ABSOLUTAS de extração

### Qualidade de dados
- **NUNCA inventar dados** — se não encontrou, retorna `null`
- **NUNCA escolher arbitrariamente** entre valores conflitantes — reporta em `incertezas`
- **NUNCA omitir conflitos** — datas, valores ou nomes diferentes em páginas diferentes vão para `incertezas`
- Campos com dúvida razoável → reportar em `incertezas` mesmo que aparentemente válidos

### Hierarquia de decisões judiciais (Regra 7 — ordem decrescente de autoridade)

| Nível | Tipo | O que define | Campo principal |
|-------|------|-------------|-----------------|
| 1 | **Acórdão** | Decisão colegiada do Tribunal — **superior à sentença**. Se alterou índice/taxa, prevalece sobre tudo. | `acordao_resultado`, `acordao_modifica_sentenca` |
| 2 | **Sentença** | Encerra 1ª instância. "Manual de diretrizes" do perito quando não há acórdão. | `sentenca_texto` |
| 3 | **Embargos de Declaração** | **Complementam** omissões da sentença/acórdão (ex: data de início de juros omitida). | `embargos_declaracao_texto` |
| 4 | **Decisão de Saneamento** | Fixa pontos controvertidos, nomeia perito, define objeto da perícia. | `decisao_saneamento_texto`, `decisao_pontos_controvertidos` |
| 5 | **Decisão Interlocutória** | Resolve questões incidentes (tutela de urgência, substituição de perito etc.). | — |
| 6 | **Despacho** | Impulso processual. **Não estabelece parâmetros técnicos.** | — |
| 7 | **Documentos das partes** | Contratos, extratos, petições. Menor autoridade. | — |

> **Regra de conflito:** sempre use o parâmetro da fonte de **maior autoridade**. Não gere alerta de incerteza para divergências entre nível 7 e níveis 1–6.

### Filtro de pertinência de documentos
Antes de extrair qualquer parâmetro técnico (índices, taxas, juros), verificar se o documento pertence ao processo em análise:
- Outro número de processo no cabeçalho → **ignorar** para extração de parâmetros
- Cópias de acórdãos de outros processos juntadas como jurisprudência → **ignorar** para parâmetros
- Dúvida sobre pertinência → registrar em `incertezas`

### Objeto da perícia
`objeto_pericia` deve vir **exclusivamente** de:
- Decisão de nomeação do perito
- Decisão de saneamento / fixação de pontos controvertidos
- Decisão que deferiu a prova pericial

**NUNCA** extrair de petições, contestações ou manifestações das partes.

### Todas as decisões — não só a nomeação
Buscar e extrair **todas** as decisões relevantes:
| Decisão | Campos a preencher |
|---|---|
| Acórdão | `acordao_resultado`, `acordao_modifica_sentenca` |
| Sentença | `sentenca_texto` (parâmetros: índices, juros, base, período) |
| Embargos de Declaração | `embargos_declaracao_texto` (só se complementarem parâmetros) |
| Saneamento / pontos controvertidos | `decisao_saneamento_texto`, `decisao_pontos_controvertidos` |
| Nomeação do perito | `decisao_judicial_texto`, `fls_nomeacao`, datas de nomeação |

### Acórdão — conceito e distinção obrigatória

**Acórdão não é um tipo de recurso** — é o OUTPUT de qualquer julgamento de Tribunal.
O recurso (Apelação, Agravo, REsp, RE) origina o julgamento; o resultado é sempre um Acórdão.

**Hierarquia entre acórdãos** (quando há múltiplos no mesmo processo):
```
STF > STJ > TRF/TJ
```
Se há acórdão do STJ e do TJ no mesmo processo, os parâmetros do STJ prevalecem.

**Valores de `acordao_resultado`:**
| Valor | Significado | Efeito nos parâmetros |
|-------|------------|----------------------|
| `"provido"` | Recurso provido — sentença reformada | Usar parâmetros do acórdão |
| `"parcialmente_provido"` | Reforma parcial | Usar parâmetros do acórdão onde alterados |
| `"negado_provimento"` | Recurso negado — sentença mantida | Usar parâmetros da sentença |
| `"anulado"` | Sentença anulada — sem valor para perícia | Aguardar nova sentença ou usar saneamento |

**Campo `acordao_instancia`:** `"TJ"` / `"TRF"` / `"STJ"` / `"STF"`

- `acordao_modifica_sentenca: true` → quando `provido` ou `parcialmente_provido` com alteração de parâmetros, **ou** quando `anulado`
- `acordao_modifica_sentenca: false` → `negado_provimento` sempre

### Embargos de Declaração — quando extrair
- **Extrair** quando os embargos esclarecem omissão de parâmetro (ex: juros fixados sem data de início)
- **Ignorar** quando apenas repetem o que já está na sentença/acórdão
- Recurso possível contra: qualquer decisão (Interlocutória, Sentença, Decisão Monocrática, Acórdão)

---

## Schema JSON completo

```json
{
  "numero_processo": null,
  "numero_cnj": null,
  "vara_comarca": null,
  "tipo_acao": null,
  "requerente_nome": null,
  "requerente_qualificacao": null,
  "requerido_nome": null,
  "requerido_qualificacao": null,
  "juiz_nome": null,
  "qualificacao_juiz": null,
  "data_distribuicao": null,
  "data_citacao": null,
  "data_sentenca": null,
  "data_acordao": null,
  "acordao_resultado": null,
  "acordao_modifica_sentenca": null,
  "fls_nomeacao": null,
  "dia_nomeacao": null,
  "mes_nomeacao": null,
  "ano_nomeacao": null,
  "dia_nomeacao_extenso": null,
  "objeto_pericia": null,
  "objeto_pericia_detalhado": null,
  "decisao_judicial_texto": null,
  "decisao_saneamento_texto": null,
  "decisao_pontos_controvertidos": [],
  "fls_decisao": null,
  "produto_financeiro": null,
  "numero_contrato": null,
  "tipo_contrato": null,
  "data_emissao_contrato": null,
  "data_inicio_contrato": null,
  "valor_financiado": null,
  "num_parcelas": null,
  "saldo_devedor": null,
  "data_saldo": null,
  "juros_remuneratorios": null,
  "juros_moratorios": null,
  "mora_descaracterizada": null,
  "capitalizacao": null,
  "comissao_permanencia": null,
  "multa_contratual": null,
  "taxa_mercado_bacen": null,
  "indice_correto": null,
  "indice_incorreto": null,
  "data_base": null,
  "taxa_juros_determinada": null,
  "pagamentos": [],
  "operacoes_extrato": [],
  "palavras_chave": [],
  "indices_aplicados": [],
  "conclusao_texto": null,
  "analise_saldo_devedor": null,
  "texto_quesitos": null,
  "quesitos_requerente": null,
  "num_folhas": null,
  "num_folhas_extenso": null,
  "num_anexos": null,
  "codigo_laudo": null,
  "data_laudo": null,
  "paginas_criticas_ausentes": false,
  "incertezas": [],
  "_campos_ainda_nulos": [],
  "pasep_numero_conta": null,
  "pasep_titular": null,
  "pasep_banco_administrador": null,
  "pasep_data_inicial": null,
  "pasep_data_final": null,
  "pasep_indices_devidos": null,
  "m6a_documento_saldo": null,
  "m6a_mes_contratacao": null
}
```

---

## Campos críticos por produto

| Produto | Campos obrigatórios adicionais |
|---|---|
| PASEP/PIS | `pasep_numero_conta`, `pasep_titular`, `pasep_banco_administrador`, `pasep_data_inicial`, `pasep_data_final` |
| Contrato bancário | `numero_contrato`, `tipo_contrato`, `juros_remuneratorios`, `data_emissao_contrato` |
| Cédula rural | `indice_correto`, `data_base`, `taxa_juros_determinada` |
| Poupança M1 | `data_base`, `indice_correto` |
| Qualquer modelo | `decisao_saneamento_texto`, `decisao_pontos_controvertidos` |

---

## Tier heurístico (sem API)

**CRITICA (score ≥ 10 ou primeiras 3 / últimas 2 páginas):**
- "sentença" / "acórdão" / "decido" / "julgo" +10
- "laudo pericial" / "perícia" +8
- "nomeio" / "nomeação" +7
- "quesitos" +6
- "pontos controvertidos" / "saneamento" +8
- "conclusão" / "determino" +5

**SECUNDARIA (score 3-9):** analisa → promove ou demove
**BAIXA (score 0-2):** ignora salvo as primeiras/últimas páginas

---

## Alertas de incerteza — quando gerar e quando NÃO gerar

| Situação | Ação |
|---|---|
| Duas decisões judiciais com datas diferentes para o mesmo evento | Gerar alerta |
| Petição da parte diz "Ação de Cobrança" mas capa do Tribunal diz "Procedimento Comum" | **NÃO** gerar alerta — usar capa |
| Índice mencionado em jurisprudência anexada difere do fixado na sentença | **NÃO** gerar alerta — usar sentença |
| Acórdão de outro processo juntado com parâmetros diferentes | **NÃO** gerar alerta — ignorar documento |
| Mesmo campo com valores diferentes em duas decisões do mesmo processo | Gerar alerta |

---

## Saída

- `_dados_extraidos_gemini-opus46_{YYYYMMDD_HHMMSS}.json` na pasta do processo
- `paginas_criticas_ausentes: true` se sentença/acórdão não estiver completo nos PDFs
- `incertezas: [{campo, problema}]` — **apenas** conflitos relevantes (ver tabela acima)
- `decisao_pontos_controvertidos: [...]` — lista extraída da decisão de saneamento

---

## Extração de tabelas em imagem (OCR — extrator_tabelas.py)

Ativado automaticamente na **Etapa 5** do pipeline quando `operacoes_extrato` está vazio após os 2 passes textuais.

**Critérios de detecção de página candidata:**
- Página com imagens e < 800 chars de texto → provavelmente extrato escaneado
- Página com palavras-chave de tabela (saldo, débito, crédito, rendimento) e texto curto

**Modelo:** `claude-sonnet-4-6` com visão (base64 PNG, zoom 2x para qualidade)

**Saída por lançamento:**
```json
{"data": "01/03/1989", "historico": "Rendimento", "valor": 42.50, "saldo": 1042.50,
 "tipo": "credito", "_pagina": 5, "_fonte": "processo.pdf"}
```

**Limites de segurança:** máximo 30 páginas por execução (controle de custo)

**Uso pelo perito:** os dados extraídos são para **conferência visual** — o perito valida e corrige antes de usar na planilha final.

---

## Aprendizados dos testes (processos 0805602 e 0808845)

1. **Objeto da perícia** — IA tendia a usar termos de petições; corrigido: usar apenas decisões judiciais
2. **Acórdão negado** — "negado provimento" foi interpretado como modificação; corrigido: campo `acordao_resultado` obrigatório
3. **Decisão de saneamento ignorada** — IA focava só na nomeação; corrigido: buscar todas as decisões explicitamente
4. **Alertas excessivos** — divergências petição vs. Tribunal geravam incertezas; corrigido: regra de precedência
5. **Jurisprudências de outros processos** — índices de outros casos eram extraídos; corrigido: filtro de pertinência por número de processo
