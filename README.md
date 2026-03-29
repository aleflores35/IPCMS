# IPC-MS: Automação de Laudos Periciais

Este projeto automatiza a extração de dados de processos judiciais (PDF) e gera laudos periciais e planilhas de cálculo automaticamente usando inteligência artificial (Anthropic Claude).

## Estrutura do Projeto

- `MVP/`: Contém os scripts Python de processamento.
- `Templates/`: Modelos de documentos Word (.docx) usados para gerar os laudos.

## Tecnologias

- Python 3.10+
- Anthropic Claude API
- PyMuPDF (extração de texto de PDF)
- python-docx (geração de documentos Word)
- openpyxl (geração de planilhas Excel)

## Como usar (Localmente)

1. Clone o repositório.
2. Instale as dependências: `pip install -r MVP/requirements.txt`.
3. Crie um arquivo `.env` com sua `ANTHROPIC_API_KEY`.
4. Execute: `python MVP/main.py <caminho_da_pasta_do_processo>`.
