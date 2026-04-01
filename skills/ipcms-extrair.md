---
name: ipcms-extrair
description: Extração 2-pass de dados jurídicos de PDFs para laudos periciais IPC-MS (schema, regras absolutas, campos críticos)
---

# IPC-MS — Extração de Dados

## Pipeline de extração (MVP/extrator.py)

**2-pass com roteamento LLM:**
1. Heurística local classifica páginas em 3 tiers (CRITICA / SECUNDARIA / BAIXA) sem API
2. Gemini 2.5 Flash valida tier SECUNDARIA em lotes de 100k chars
3. Pass 1: Opus/Gemini extrai schema completo das páginas CRITICAS
4. Pass 2: Opus foca só nos campos ainda nulos, usando páginas SECUNDARIAS

**Roteador:** prompt ≤ 120k chars → `claude-sonnet-4-6`; prompt > 120k → `gemini-2.5-flash`

## REGRAS ABSOLUTAS de extração

- **NUNCA inventar dados** — se não encontrou, retorna `null`
- **NUNCA escolher arbitrariamente** entre valores conflitantes — reporta em `incertezas`
- **NUNCA omitir conflitos** — datas, valores ou nomes diferentes em páginas diferentes vão para `incertezas`
- Campos com dúvida razoável → reportar em `incertezas` mesmo que aparentemente válidos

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
  "acordao_modifica_sentenca": null,
  "fls_nomeacao": null,
  "dia_nomeacao": null,
  "mes_nomeacao": null,
  "ano_nomeacao": null,
  "dia_nomeacao_extenso": null,
  "objeto_pericia": null,
  "objeto_pericia_detalhado": null,
  "decisao_judicial_transcricao": null,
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

## Campos críticos por produto

| Produto | Campos obrigatórios adicionais |
|---|---|
| PASEP/PIS | `pasep_numero_conta`, `pasep_titular`, `pasep_banco_administrador`, `pasep_data_inicial`, `pasep_data_final` |
| Contrato bancário | `numero_contrato`, `tipo_contrato`, `juros_remuneratorios`, `data_emissao_contrato` |
| Cédula rural | `indice_correto`, `data_base`, `taxa_juros_determinada` |
| Poupança M1 | `data_base`, `indice_correto` |

## Tier heurístico (sem API)

**CRITICA (score ≥ 10 ou primeiras 3 / últimas 2 páginas):**
- "sentença" / "acórdão" / "decido" / "julgo" +10
- "laudo pericial" / "perícia" +8
- "nomeio" / "nomeação" +7
- "quesitos" +6
- "conclusão" / "determino" +5

**SECUNDARIA (score 3-9):** analisa → promove ou demove
**BAIXA (score 0-2):** ignora salvo as primeiras/últimas páginas

## Saída

- `_dados_extraidos_gemini-opus46_{YYYYMMDD_HHMMSS}.json` na pasta do processo
- `paginas_criticas_ausentes: true` se sentença/acórdão não estiver completo nos PDFs
- `incertezas: [{campo, valor_encontrado, problema, pagina}]` para cada conflito
