# IPC-MS — Automação de Laudos Periciais

## Quem é o cliente

**Instituto de Perícias Científicas de Mato Grosso do Sul (IPC-MS)**
Empresa de perícia judicial contábil. O perito recebe intimações do TJMS (e-SAJ) para elaborar laudos periciais em processos cíveis — principalmente revisão de contratos bancários, poupança, PASEP e crédito rural.

O objetivo é automatizar o fluxo de geração do laudo pericial: PDFs do processo → Claude API extrai dados → seleciona template → preenche .docx → perito faz apenas revisão final.

---

## Estado atual do projeto (março/2026)

### Fases concluídas

**Fase 1** — Mapeamento dos PDFs e fluxo de informações
**Fase 2** — Documentação formal do processo com árvore de decisão → `PROCESSO_PADRAO.md`
**Fase 3** — Templates Word por modelo de cálculo (4 criados, 5 ainda faltam)
**Fase 4** — MVP Python funcional (código criado, ainda não testado com API real)

### O que está feito

#### Templates Word (`Templates/`)
| Arquivo | Modelo | Status |
|---|---|---|
| `TEMPLATE_M1_POUPANCA.docx` | Poupança / Plano Verão 1989 | ✅ criado |
| `TEMPLATE_M2_PASEP.docx` | Conta PASEP | ✅ criado |
| `TEMPLATE_M3_CEDULA_COLLOR.docx` | Cédula Rural / Plano Collor | ✅ criado |
| `TEMPLATE_M6_CONTRATO.docx` | Contrato Bancário (genérico) | ✅ criado |
| `TEMPLATE_M4_CEDULA_REVISAO.docx` | Cédula Rural / Revisão | ❌ falta criar |
| `TEMPLATE_M5_SECURITIZACAO.docx` | Securitização PESA/RECOOP | ❌ falta criar |
| `TEMPLATE_M6a_CONTRATO_AUDITORIA.docx` | Contrato / Auditoria conformidade | ❌ falta criar |
| `TEMPLATE_M6b_CONTRATO_MORA.docx` | Contrato / Mora descaracterizada | ❌ falta criar |
| `TEMPLATE_M6c_CONTRATO_REVISAO.docx` | Contrato / Parâmetros judiciais | ❌ falta criar |
| `TEMPLATE_M8_EXIGIR_CONTAS.docx` | Ação de exigir contas | ❌ falta criar |

**Assets de marca extraídos dos laudos reais:**
- `Templates/logo_ipcms.png` — logomarca (404×279px)
- `Templates/capa_ipcms.png` — marca d'água com impressão digital (1300×1879px)

**Layout dos templates (IMPORTANTE — não alterar):**
- Fonte corpo: Arial 12pt
- Títulos de seção: Umbrella (substituto: Arial Bold) em azul escuro `#003366`
- Termos técnicos em verde `#006600`
- Corpo em preto `#000000`
- Formato A4, margens 2,5cm
- Cabeçalho: logo IPC-MS à esquerda + texto institucional
- Rodapé: "Instituto de Perícias Científicas de Mato Grosso do Sul"
- Marca d'água na capa: `capa_ipcms.png`

#### MVP Python (`MVP/`)
```
MVP/
  main.py           # entry point: python main.py <pasta_processo>
  extrator.py       # lê PDFs com PyMuPDF + Claude API → dados estruturados (JSON)
  classificador.py  # árvore de decisão → seleciona modelo M1..M8
  preenchedor.py    # python-docx: substitui {{CAMPOS}} no template
  requirements.txt  # anthropic, pymupdf, python-docx, python-dotenv
  .env              # ANTHROPIC_API_KEY + TEMPLATES_DIR
  .env.exemplo      # template de configuração
```

**Como rodar:**
```bash
cd MVP
python main.py "C:/Drive/Processos/L2024.151"
```

**Saída:** arquivo `.docx` salvo na própria pasta do processo (ex: `L2024-151-33.docx`)
**Também salva:** `_dados_extraidos.json` para auditoria

---

## Os 8 modelos de cálculo

| Código | Nome | Produto/Situação | Template |
|---|---|---|---|
| M1 | Poupança / Plano Verão | Caderneta de poupança jan-fev/1989 | M1_POUPANCA |
| M2 | PASEP | Conta PASEP/PIS | M2_PASEP |
| M3 | Cédula Collor | Cédula rural + IPC mar/1990 vs BTNF | M3_CEDULA_COLLOR |
| M4 | Cédula Revisão | Cédula rural + revisão de encargos | M4_CEDULA_REVISAO |
| M5 | Securitização | Cédula rural + PESA/RECOOP | M5_SECURITIZACAO |
| M6a | Contrato Auditoria | Contrato bancário — verificação de conformidade | M6a_CONTRATO_AUDITORIA |
| M6b | Contrato Mora | Contrato bancário — mora descaracterizada | M6b_CONTRATO_MORA |
| M6c | Contrato Revisão | Contrato bancário — parâmetros substitutivos fixados | M6c_CONTRATO_REVISAO |
| M8 | Exigir Contas | Ação de exigir contas / prestação de contas | M8_EXIGIR_CONTAS |

---

## Campos dos templates

Os templates usam o padrão `{{CAMPO}}`. O `preenchedor.py` substitui automaticamente os campos de dados; campos de cálculo permanecem visíveis para o perito preencher.

**Campos preenchidos automaticamente pelo Claude:**
`{{NUMERO_CNJ}}`, `{{TIPO_ACAO}}`, `{{VARA_COMARCA}}`, `{{JUIZ_NOME}}`, `{{QUALIFICACAO_JUIZ}}`,
`{{REQUERENTE_NOME}}`, `{{REQUERIDO_NOME}}`, `{{DIA_NOMEACAO}}`, `{{MES_NOMEACAO}}`, `{{ANO_NOMEACAO}}`,
`{{OBJETO_PERICIA}}`, `{{OBJETO_PERICIA_DETALHADO}}`, `{{DECISAO_JUDICIAL_TEXTO}}`,
`{{NUMERO_CONTA}}`, `{{AGENCIA_BANCO}}`, `{{MES_REFERENCIA}}`,
`{{INDICE_CORRETO}}`, `{{INDICE_APLICADO}}`, `{{JUROS_REMUNERATORIOS}}`, `{{JUROS_MORATORIOS}}`,
`{{DATA_BASE}}`, `{{DATA_CITACAO}}`, `{{TEXTO_QUESITOS}}`,
`{{DATA_LAUDO}}` (gerado), `{{CODIGO_LAUDO}}` (gerado do nome da pasta), `{{CIDADE}}` (Campo Grande)

**Campos de cálculo (perito preenche — planilhas Excel):**
`{{SALDO_BASE}}`, `{{TOTAL_APURADO}}`, `{{JUROS_CALCULADOS}}`, `{{DIFERENCA_APURADA}}`, etc.

---

## Pendências principais

### 1. Automação das planilhas (próximo passo)
O perito usa planilhas Excel para calcular os valores numéricos (saldo corrigido, juros, total apurado).
**Ação necessária:** pedir ao cliente as planilhas Excel existentes para cada modelo.

Com as planilhas em mãos, a abordagem recomendada é:
- **xlwings**: Python controla o Excel (Windows), preenche células de entrada, força recálculo, lê saída
- **openpyxl**: Abre o .xlsx, escreve nas células de entrada, salva — mas exige que as fórmulas sejam simples (sem macros/VBA complexo)
- **Python puro**: Reimplementar as fórmulas (numpy-financial) — sem dependência do Excel, mais portátil

### 2. Templates faltantes
Faltam criar os templates para M4, M5, M6a, M6b, M6c, M8.
Usar como base os templates já criados (especialmente `TEMPLATE_M6_CONTRATO.docx`).
Usar o skill `docx` para gerá-los via script Node.js (já foi usado antes: `gerar_templates_v2.js`).

### 3. Teste com API real
O MVP ainda não foi testado com `ANTHROPIC_API_KEY` real num processo real.
Existe `testar_sem_api.py` que simula a extração com dados fictícios.

### 4. Google Drive integration (futuro)
Perito salva PDFs numa pasta específica do Drive → Python monitora → roda pipeline automaticamente.
Por ora: perito roda manualmente `python main.py <pasta>`.

---

## Fluxo de trabalho do perito (20 passos — referência)

O perito descreveu o processo em 3 gravações de áudio. O manual completo está em:
`C:\Users\aless\Downloads\manual_pericia_judicial_estruturado.md`

**Etapas que a automação substitui:**
- Etapa 5: geração da introdução e quesitos → Claude extrai do processo
- Etapa 14: extração de parâmetros numéricos da sentença → `extrator.py`
- Etapa 15: seleção da planilha/família → `classificador.py`

**Etapas que ainda dependem do perito:**
- Etapa 2: download dos PDFs do e-SAJ (portal TJMS com certificado digital)
- Cálculos numéricos (até as planilhas serem integradas)
- Revisão e protocolo do laudo no e-SAJ

---

## Estrutura de pastas

```
IPCMS/
  CLAUDE.md                    ← este arquivo
  PROCESSO_PADRAO.md           ← documentação formal do processo (Fase 2)
  Templates/
    logo_ipcms.png             ← logomarca extraída dos laudos reais
    capa_ipcms.png             ← marca d'água da capa
    TEMPLATE_M1_POUPANCA.docx
    TEMPLATE_M2_PASEP.docx
    TEMPLATE_M3_CEDULA_COLLOR.docx
    TEMPLATE_M6_CONTRATO.docx  ← template genérico (usado como fallback)
  MVP/
    main.py
    extrator.py
    classificador.py
    preenchedor.py
    requirements.txt
    .env                       ← não commitar
  BRUNO-L2019/                 ← casos reais para teste (PDFs originais)
  BRUNO/
  BRUNO2/
```

---

## Decisões técnicas importantes

- **Modelo Claude:** `claude-opus-4-6` (mais preciso para leitura jurídica)
- **PDF:** PyMuPDF (`fitz`) — não usar pdftoppm
- **Word:** `python-docx` (Python) / `docx` npm (Node.js para gerar templates)
- **Limite PDFs:** 80 páginas por arquivo para não exceder contexto
- **Nome do laudo:** padrão `L[ano]-[num]-33.docx` (ex: `L2024-151-33.docx`)
- **JSON de auditoria:** sempre salvo como `_dados_extraidos.json` na pasta do processo
- **Fallback de template:** se modelo não tem template ainda, usa `TEMPLATE_M6_CONTRATO.docx`
