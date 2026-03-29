"""
selecionador_inteligente.py — Seleciona apenas as páginas relevantes do PDF para análise,
economizando tokens e melhorando precisão na extração de dados do processo judicial.

Estratégia:
1. Analisa todas as páginas do PDF
2. Identifica seções relevantes (decisão, quesitos, documentos financeiros)
3. Retorna apenas as páginas necessárias (não há limite de 80 páginas genéricas)
4. Mantém ordem cronológica mas pula conteúdo irrelevante
"""

import fitz  # PyMuPDF
import re
from typing import List, Tuple


# Padrões para detectar seções relevantes do processo judicial
PALAVRAS_CHAVE_DECISAO = [
    "nomeado perito",
    "nomeia perito",
    "nomeação do perito",
    "designado perito",
    "designa perito",
    "perícia judicial",
    "exerce as funções de perito",
    "será realizada a perícia",
]

PALAVRAS_CHAVE_QUESITOS = [
    "quesitos",
    "quesito",
    "pergunta",
    "indaga-se",
]

PALAVRAS_CHAVE_DADOS_FINANCEIROS = [
    "extrato bancário",
    "extrato de conta",
    "saldo",
    "movimentação",
    "débito",
    "crédito",
    "contrato de abertura",
    "contrato de crédito",
    "cédula rural",
    "poupança",
    "pasep",
    "caderneta",
    "aplicação",
    "rendimento",
]

PALAVRAS_CHAVE_INDICES = [
    "índice",
    "inpc",
    "igpm",
    "btnf",
    "ufir",
    "tr",
    "taxa de juros",
    "juros",
    "taxa média",
    "overnight",
]


def calcular_score_pagina(texto: str) -> dict:
    """
    Calcula um score para cada página baseado em relevância.
    Retorna dict com scores por categoria.
    """
    texto_lower = texto.lower()

    scores = {
        "decisao": 0,
        "quesitos": 0,
        "dados_financeiros": 0,
        "indices": 0,
        "tabelas": 0,
        "assinatura": 0,
    }

    # Score para decisão judicial (CRÍTICO)
    for palavra in PALAVRAS_CHAVE_DECISAO:
        if palavra in texto_lower:
            scores["decisao"] += 10

    # Score para quesitos (ALTO)
    for palavra in PALAVRAS_CHAVE_QUESITOS:
        if palavra in texto_lower:
            scores["quesitos"] += 8
            # Penalidade se for só a palavra "quesito" sozinha
            if re.search(r"^quesit", texto_lower, re.MULTILINE):
                scores["quesitos"] += 2

    # Score para dados financeiros (MÉDIO)
    for palavra in PALAVRAS_CHAVE_DADOS_FINANCEIROS:
        if palavra in texto_lower:
            scores["dados_financeiros"] += 3

    # Score para índices/parâmetros de cálculo (MÉDIO)
    for palavra in PALAVRAS_CHAVE_INDICES:
        if palavra in texto_lower:
            scores["indices"] += 2

    # Score para tabelas/dados estruturados (MÉDIO)
    if re.search(r"[\+\-]?\s*\d+[.,]\d{2}", texto):  # valores numéricos formatados
        scores["tabelas"] += 2
    if texto.count("\t") > 5 or re.search(r"\|\s*\d+\s*\|", texto):  # tabelas
        scores["tabelas"] += 3

    # Score para páginas finais (assinatura, capa) - BAIXO
    if re.search(r"(assinado|subscrito|subscrevi|assin[.]|campo grande|mato grosso)", texto_lower):
        scores["assinatura"] += 1

    return scores


def analisar_pdf_completo(caminho_pdf: str, verboso: bool = False) -> Tuple[List[int], List[str]]:
    """
    Analisa todas as páginas do PDF e retorna quais são relevantes.

    Args:
        caminho_pdf: caminho do arquivo PDF
        verboso: se True, imprime score de cada página

    Returns:
        (lista de índices de páginas selecionadas, lista de motivos da seleção)
    """
    doc = fitz.open(caminho_pdf)
    total_paginas = len(doc)

    paginas_selecionadas = []
    razoes = []

    # Análise de cada página
    scores_por_pagina = []

    for i in range(total_paginas):
        texto = doc[i].get_text("text")

        if not texto.strip():
            # Página em branco - pula
            continue

        scores = calcular_score_pagina(texto)
        score_total = sum(scores.values())

        scores_por_pagina.append((i, texto, scores, score_total))

        if verboso:
            print(f"  Página {i+1}: score={score_total} | {scores}")

    doc.close()

    # Estratégia de seleção:
    # 1. Incluir sempre as primeiras 3 páginas (contexto inicial)
    # 2. Incluir todas as páginas com score > 5 (muito relevantes)
    # 3. Incluir últimas 3 páginas (assinatura, observações)
    # 4. Se total < 30 páginas, incluir tudo

    if total_paginas <= 30:
        # PDF pequeno - processa tudo
        paginas_selecionadas = list(range(total_paginas))
        razoes = [f"PDF pequeno ({total_paginas} pgs), processando tudo"]
        return paginas_selecionadas, razoes

    indices_selecionados = set()
    motivos = {}

    # 1. Primeiras 3 páginas (contexto, índice, identificação)
    for i in range(min(3, total_paginas)):
        indices_selecionados.add(i)
        motivos[i] = "primeiras páginas (contexto)"

    # 2. Últimas 3 páginas (assinatura, conclusão)
    for i in range(max(0, total_paginas - 3), total_paginas):
        indices_selecionados.add(i)
        motivos[i] = "últimas páginas (assinatura/conclusão)"

    # 3. Páginas com score alto (decisão, quesitos, dados financeiros)
    for idx, texto, scores, score_total in scores_por_pagina:
        if score_total >= 5:
            indices_selecionados.add(idx)
            razoes_score = [k for k, v in scores.items() if v > 0]
            motivos[idx] = f"relevante ({', '.join(razoes_score)})"

    # 4. Se selecionou muito pouco, adiciona páginas com score médio
    paginas_selecionadas_list = sorted(list(indices_selecionados))
    if len(paginas_selecionadas_list) < 15:
        for idx, texto, scores, score_total in scores_por_pagina:
            if 2 <= score_total < 5 and idx not in indices_selecionados:
                indices_selecionados.add(idx)
                motivos[idx] = f"complementar (score={score_total})"
            if len(indices_selecionados) >= 20:
                break

    paginas_selecionadas_list = sorted(list(indices_selecionados))
    razoes_finais = [f"Página {i+1}: {motivos.get(i, 'selecionada')}" for i in paginas_selecionadas_list]

    return paginas_selecionadas_list, razoes_finais


def extrair_paginas_selecionadas(caminho_pdf: str, paginas_indices: List[int]) -> str:
    """
    Extrai o texto das páginas selecionadas e retorna como string.

    Args:
        caminho_pdf: caminho do arquivo PDF
        paginas_indices: lista de índices das páginas (0-based)

    Returns:
        Texto concatenado das páginas selecionadas
    """
    doc = fitz.open(caminho_pdf)
    paginas_texto = []

    for idx in paginas_indices:
        if 0 <= idx < len(doc):
            texto = doc[idx].get_text("text")
            if texto.strip():
                paginas_texto.append(f"[Página {idx+1}]\n{texto.strip()}")

    doc.close()

    return "\n\n".join(paginas_texto)


def processar_pdf_inteligente(caminho_pdf: str, verboso: bool = False) -> Tuple[str, dict]:
    """
    Processa um PDF usando seleção inteligente de páginas.

    Args:
        caminho_pdf: caminho do arquivo PDF
        verboso: se True, imprime detalhes da análise

    Returns:
        (texto das páginas selecionadas, dict com estatísticas)
    """
    doc = fitz.open(caminho_pdf)
    total_paginas = len(doc)
    doc.close()

    if verboso:
        print(f"\n[SELECIONADOR] Analisando PDF: {caminho_pdf}")
        print(f"  Total de páginas: {total_paginas}")

    # Análise e seleção
    paginas_selecionadas, razoes = analisar_pdf_completo(caminho_pdf, verboso=verboso)

    # Extração do texto
    texto_selecionado = extrair_paginas_selecionadas(caminho_pdf, paginas_selecionadas)

    # Estatísticas
    stats = {
        "total_paginas": total_paginas,
        "paginas_selecionadas": len(paginas_selecionadas),
        "percentual_reducao": 100 * (1 - len(paginas_selecionadas) / max(1, total_paginas)),
        "caracteres": len(texto_selecionado),
        "razoes": razoes
    }

    if verboso:
        print(f"  Selecionadas: {len(paginas_selecionadas)}/{total_paginas} páginas ({stats['percentual_reducao']:.1f}% redução)")
        for razao in razoes[:5]:
            print(f"    - {razao}")
        if len(razoes) > 5:
            print(f"    ... (+{len(razoes)-5} mais)")

    return texto_selecionado, stats
