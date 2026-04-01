# AGENTS.md — Claudy Suite / IPC-MS

Documentação dos agentes implementados e planejados na suíte.

---

## Agentes implementados

### Agente Perito Contábil (Finanças M1-M8)

**Arquivo:** `agente/agente_perito.py`  
**Uso:**
```bash
python agente/agente_perito.py
python agente/agente_perito.py --pasta "C:/Processos/L2024.151"
```

**Ferramentas disponíveis:**

| Ferramenta | Descrição |
|---|---|
| `extrair_dados(pasta)` | Extrai dados dos PDFs via pipeline 2-pass |
| `classificar(dados)` | Classifica o modelo de cálculo (M1-M8) |
| `calcular(modelo, dados)` | Executa o calculador correspondente |
| `gerar_artefatos(...)` | Gera planilha Excel + laudo Word |
| `corrigir_campo(dados, campo, valor)` | Atualiza campo nos dados extraídos |
| `listar_pendencias(dados, modelo)` | Lista campos nulos e incertezas |

**Skills de domínio carregadas automaticamente:**
- `skills/ipcms-extrair.md` — pipeline de extração, schema JSON, tiers heurísticos
- `skills/ipcms-m1.md` até `skills/ipcms-m8.md` — base legal, parâmetros e alertas por modelo

**Modelos de LLM utilizados:**
- Extração: `claude-sonnet-4-6` (≤ 120k chars) / `gemini-2.5-flash` (> 120k chars)
- Agente: `claude-sonnet-4-6` com tool_use nativo

---

## Agentes planejados

### Agente de Gestão (Fase 2)

| Sub-agente | Função |
|---|---|
| Projuris | Monitora portal, detecta nomeações, baixa PDFs |
| Pastas | Organiza estrutura de diretórios do processo |
| Honorários | Lê despacho, calcula custos, gera proposta .docx |

### Agentes Especialistas (Fase 3)

| Agente | Especialidade |
|---|---|
| Engenharia | OCR de plantas, regras ABNT, SINAPI/CUB |
| Genética | Laudos de DNA, exames laboratoriais |
| Documentoscopia | Adulterações, grafoscopia, assinaturas |

---

## Convenções técnicas

- **SDK Gemini:** `google.genai` (novo) — usar `genai.Client(api_key=...)` e `client.models.generate_content()`
- **SDK Anthropic:** `anthropic.Anthropic()` — tool_use com `client.messages.create(tools=[...])`
- **Variáveis de ambiente:** `MVP/.env` — `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `TEMPLATES_DIR`
- **Templates Word:** `Templates/` — Arial 12pt, `#003366` títulos, `#006600` termos técnicos
- **Saída JSON:** sempre em `_dados_extraidos_*.json` na pasta do processo antes de gerar artefatos
