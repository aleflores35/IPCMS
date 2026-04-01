# Instruções de Agente — IPC-MS

Este projeto automatiza a extração de dados jurídicos de PDFs para geração de laudos periciais (.docx).

## Gerenciador de Pacotes
Use **pip**:
- Instalar dependências: `pip install -r MVP/requirements.txt`
- Rodar extração (CLI): `python MVP/main.py "caminho/para/pasta"`
- Rodar interface (Web): `streamlit run app.py`

## Atribuição de Commits
Commits feitos por IA DEVEM incluir:
`Co-Authored-By: Antigravity <antigravity@gemini.google.com>`

## Comandos Úteis
| Tarefa | Comando |
|--------|---------|
| Rodar App | `streamlit run app.py` |
| Testar Extração | `python MVP/main.py TEST_PROCESS` |
| Ver Logs | Ver `_dados_extraidos.json` na pasta do processo |

## Convenções do Projeto
- **Arquitetura 2-Pass**: 
    1. Heurística local e Claude Opus para páginas críticas.
    2. Gemini Flash (1.5) para varredura de larga escala em processos grandes.
- **Modelos de IA**: Preferência por `claude-3-5-sonnet-latest` ou `claude-3-opus` para precisão, e `gemini-1.5-flash` para triagem.
- **Templates Word**: Mantidos em `Templates/`. Usar Arial 12pt e cores `#003366` (títulos) e `#006600` (termos técnicos).
- **Extração**: Saída sempre em JSON estruturado antes do preenchimento do Word.
- **Ambiente**: Variáveis sensíveis no arquivo `MVP/.env`.
