"""
extrator_tabelas.py — OCR de tabelas bancárias em imagens de PDF.

Detecta páginas com extratos bancários em imagem (não texto) e usa Claude Vision
para extrair os dados tabulares: data, histórico, valor, saldo.

Ativado automaticamente pelo extrator.py quando operacoes_extrato está vazio
e o produto financeiro é PASEP, poupança, cédula ou contrato bancário.

Resultado esperado (validação para conferência visual pelo perito):
  [
    {"data": "01/03/1989", "historico": "Rendimento", "valor": 42.50,
     "saldo": 1042.50, "tipo": "credito", "_pagina": 5, "_fonte": "processo.pdf"},
    ...
  ]
"""

import os
import base64
import json
import anthropic
import fitz  # PyMuPDF
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

# Produtos para os quais a extração de tabelas faz sentido
PRODUTOS_COM_EXTRATO = ["pasep", "pis", "poupan", "contrato", "cedula", "cédula", "pesa", "recoop"]

# Limites para detecção de páginas candidatas
MAX_CHARS_PAGINA_TEXTUAL = 400   # Abaixo disso + imagem = candidata a OCR (era 800 — muito permissivo)
MIN_CHARS_KEYWORDS_TABLE = 50    # Mínimo de texto com palavras-chave para tentar OCR
ZOOM_OCR = 2.0                   # Fator de zoom para renderizar (melhor qualidade OCR)
MAX_PAGINAS_OCR = 30             # Limite de segurança: não processar mais que N páginas por execução

# Palavras-chave que indicam presença de tabela bancária
KEYWORDS_TABELA = [
    "saldo", "débito", "crédito", "debito", "credito",
    "rendimento", "histórico", "historico",
    "extrato", "lançamento", "lancamento", "competência", "competencia",
    "rla", "pasep", "poupança", "poupanca",
]
# Palavras genéricas demais para usar isoladas como critério (data, valor)
# foram removidas para reduzir falsos positivos


def _e_candidata_a_ocr(pagina: fitz.Page) -> tuple[bool, str]:
    """
    Verifica se a página é candidata à extração OCR de tabela.

    Retorna (candidata: bool, motivo: str).
    """
    texto = pagina.get_text().strip()
    imagens = pagina.get_images(full=False)
    n_chars = len(texto)
    n_imgs = len(imagens)
    texto_lower = texto.lower()

    has_keywords = any(kw in texto_lower for kw in KEYWORDS_TABELA)

    # Página quase em branco com imagens — alta chance de ser extrato escaneado
    if n_imgs > 0 and n_chars < MAX_CHARS_PAGINA_TEXTUAL:
        return True, f"imagem_dominante ({n_imgs} imgs, {n_chars} chars)"

    # Página com texto mas que tem keywords de tabela e texto curto (tabela parcialmente legível)
    if has_keywords and MIN_CHARS_KEYWORDS_TABLE < n_chars < MAX_CHARS_PAGINA_TEXTUAL * 2:
        return True, f"keywords_tabela ({n_chars} chars)"

    return False, ""


def _ocr_tabela_claude(img_b64: str, num_pagina: int, nome_pdf: str) -> list[dict]:
    """Envia imagem ao Claude Vision e extrai dados tabulares de extrato bancário."""
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    prompt = """Esta é uma página de um processo judicial brasileiro que pode conter um extrato bancário, extrato de conta PASEP, demonstrativo de poupança ou tabela financeira similar.

Se a página contiver uma tabela com lançamentos financeiros, extraia TODOS os lançamentos visíveis. Para cada linha da tabela, retorne:
- "data": data do lançamento (formato original, ex: "01/03/1989" ou "mar/1989")
- "historico": descrição ou histórico do lançamento (ex: "Rendimento", "Débito Automático", "Correção Monetária")
- "valor": valor numérico do lançamento (positivo para crédito, negativo para débito). null se ilegível.
- "saldo": saldo após o lançamento. null se não informado ou ilegível.
- "tipo": "credito" ou "debito" conforme sinal ou coluna da tabela.

REGRAS ABSOLUTAS:
- Se não conseguir ler um campo com certeza, use null — NUNCA invente valores.
- Se a imagem não contiver tabela financeira (ex: petição, certidão, capa), retorne [].
- Retorne APENAS um JSON array válido, sem nenhum texto fora do JSON.
- Transcreva os históricos literalmente, sem parafrasear.

Formato esperado:
[
  {"data": "01/03/1989", "historico": "Rendimento", "valor": 42.50, "saldo": 1042.50, "tipo": "credito"},
  {"data": "01/04/1989", "historico": "Correção Monetária", "valor": 18.30, "saldo": 1060.80, "tipo": "credito"}
]

Se a página não contiver tabela bancária, retorne exatamente: []"""

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": img_b64,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }],
        )

        texto = response.content[0].text.strip()

        # Remove markdown se o modelo envolver em ```json
        if texto.startswith("```"):
            linhas = texto.split("\n")
            texto = "\n".join(linhas[1:-1]).strip()

        operacoes = json.loads(texto)

        if not isinstance(operacoes, list):
            return []

        # Adiciona metadados de rastreabilidade
        for op in operacoes:
            op["_pagina"] = num_pagina
            op["_fonte"] = nome_pdf

        return operacoes

    except json.JSONDecodeError as e:
        print(f"  AVISO OCR: JSON inválido na pág {num_pagina} ({nome_pdf}): {e}")
        return []
    except Exception as e:
        print(f"  AVISO OCR: Erro na pág {num_pagina} ({nome_pdf}): {e}")
        return []


def extrair_tabelas_imagem(pasta: str, dados_extraidos: dict) -> list[dict]:
    """
    Detecta páginas com tabelas bancárias em imagem e extrai os dados via Claude Vision.

    Chamado automaticamente pelo extrator.py quando operacoes_extrato está vazio.

    Args:
        pasta: caminho da pasta com os PDFs do processo
        dados_extraidos: dados já extraídos pelo pipeline 2-pass (para contexto de produto)

    Returns:
        Lista de operações: [{data, historico, valor, saldo, tipo, _pagina, _fonte}]
        Lista vazia se produto não tem extrato ou nenhuma tabela foi encontrada.
    """
    # Verifica se o produto financeiro tem extratos relevantes
    produto = (dados_extraidos.get("produto_financeiro") or "").lower()
    if not any(p in produto for p in PRODUTOS_COM_EXTRATO):
        print(f"  [OCR tabelas] Produto '{produto}' não requer extração de tabelas.")
        return []

    pasta_path = Path(pasta)
    pdfs = sorted(pasta_path.glob("*.pdf"))
    if not pdfs:
        return []

    print(f"\n  [OCR tabelas] Buscando extratos em imagem em {len(pdfs)} PDF(s)...")

    todas_operacoes: list[dict] = []
    paginas_processadas = 0

    for pdf_path in pdfs:
        doc = fitz.open(str(pdf_path))
        candidatas = []

        for num_pagina in range(len(doc)):
            pagina = doc[num_pagina]
            candidata, motivo = _e_candidata_a_ocr(pagina)
            if candidata:
                candidatas.append((num_pagina, motivo))

        if candidatas:
            print(f"  {pdf_path.name}: {len(candidatas)} página(s) candidata(s) a OCR")

        for num_pagina, motivo in candidatas:
            if paginas_processadas >= MAX_PAGINAS_OCR:
                print(f"  AVISO: Limite de {MAX_PAGINAS_OCR} páginas OCR atingido. "
                      f"Restantes ignoradas para controlar custo.")
                break

            pagina = doc[num_pagina]
            mat = fitz.Matrix(ZOOM_OCR, ZOOM_OCR)
            pix = pagina.get_pixmap(matrix=mat)
            img_bytes = pix.tobytes("png")
            img_b64 = base64.standard_b64encode(img_bytes).decode()

            print(f"    Pág {num_pagina + 1} ({motivo}) -> Claude Vision "
                  f"({len(img_bytes) // 1024}KB)...")

            operacoes = _ocr_tabela_claude(img_b64, num_pagina + 1, pdf_path.name)
            paginas_processadas += 1

            if operacoes:
                print(f"      -> {len(operacoes)} lançamento(s) extraído(s)")
                todas_operacoes.extend(operacoes)
            else:
                print(f"      -> Sem tabela bancária detectada")

        doc.close()

    if todas_operacoes:
        print(f"\n  [OCR tabelas] Total: {len(todas_operacoes)} lançamento(s) em "
              f"{paginas_processadas} página(s) processada(s)")
    else:
        print(f"  [OCR tabelas] Nenhuma tabela bancária encontrada nas imagens.")

    return todas_operacoes
