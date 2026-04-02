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
    # Nomeação do perito — IPC-MS e seus representantes
    "nomeado perito",
    "nomeia perito",
    "nomeação do perito",
    "designado perito",
    "designa perito",
    "perícia judicial",
    "exerce as funções de perito",
    "será realizada a perícia",
    # IPC-MS pode aparecer pelo nome do instituto OU pelo nome pessoal do perito
    "ipc-ms",
    "ipcms",
    "instituto de perícias científicas",
    "helder pereira de figueiredo",   # sinônimo de IPC em processos mais antigos
    "hpfigueiredo@ipcms",             # e-mail do representante
    # Sentença (principal fonte de parâmetros — "manual de diretrizes" do perito)
    "pelo exposto, julgo",
    "diante do exposto, julgo",
    "ante o exposto, julgo",
    "julgo procedente",
    "julgo improcedente",
    "julgo parcialmente procedente",
    "sentença",
    # Acórdão (hierarquicamente superior à sentença)
    "acórdão",
    "acordam os desembargadores",
    "dou provimento",
    "nego provimento",
    "dou parcial provimento",
    "recurso provido",
    "recurso não provido",
    # Embargos de Declaração (complementam parâmetros omitidos)
    "embargos de declaração",
    "embargos declaratórios",
    "omissão",
    "contradição",
    "obscuridade",
    # Decisão Monocrática (relator decide sozinho no Tribunal)
    "decisão monocrática",
    "monocraticamente",
    # Decisão de Saneamento
    "saneamento",
    "pontos controvertidos",
    "questões de fato",
    # Recursos que geram Acórdão (indicam presença de julgamento de Tribunal)
    "apelação",
    "agravo de instrumento",
    "agravo interno",
    "recurso especial",
    "recurso extraordinário",
    "resp",
    "apelante",
    "apelado",
]

PALAVRAS_CHAVE_QUESITOS = [
    "quesitos",
    "quesito",
    "pergunta",
    "indaga-se",
]

PALAVRAS_CHAVE_DADOS_FINANCEIROS = [
    # Extratos e contas
    "extrato bancário",
    "extrato de conta",
    "demonstrativo de conta",
    "conta vinculada",
    "movimentação",
    "saldo devedor",
    "saldo credor",
    # Contratos bancários (M6a/M6b/M6c)
    "contrato de abertura",
    "contrato de crédito",
    "abertura de crédito",
    "capital de giro",
    "capital-utilização",
    "comissão de permanência",
    "juros remuneratórios",
    "juros moratórios",
    "capitalização",
    "anatocismo",
    "taxa aplicada",
    "amortização",
    "tabela price",
    # Mora descaracterizada (M6b)
    "mora descaracterizada",
    "mora cumulada",
    # Cédulas rurais (M3/M4/M5)
    "cédula rural",
    "cédula de crédito",
    "cédula pignoratícia",
    "securitização",
    "pesa",
    "recoop",
    # Poupança/PASEP (M1/M2)
    "poupança",
    "caderneta",
    "pasep",
    "aplicação",
    "rendimento",
    # Ação de exigir contas (M8)
    "exigir contas",
    "prestação de contas",
    "descontos não autorizados",
]

PALAVRAS_CHAVE_INDICES = [
    "índice",
    "inpc",
    "igpm",
    "btnf",
    "ufir",
    "ipc",
    "tr",
    "taxa de juros",
    "juros",
    "taxa média",
    "taxa média de mercado",
    "taxa pactuada",
    "bacen",
    "banco central",
    "overnight",
    "plano verão",
    "plano collor",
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
        "autuacao": 0,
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

    # Score para capa/autuação do processo (ALTO) — contém tipo_acao oficial
    # Páginas de autuação têm a classe processual oficial do Tribunal (ex: "Procedimento Comum Cível")
    if re.search(r"(autuaç[aã]o|distribuiç[aã]o|classe[:\s]|assunto[:\s]|comarca[:\s]|vara[:\s]|"
                 r"procedimento comum|cumprimento de senten|execuç[aã]o de t[ií]tulo|"
                 r"tribunal de justi[çc]a|foro|1[aº]\s+inst[aâ]ncia)", texto_lower):
        scores["autuacao"] = 8

    # Score para páginas finais (assinatura, capa) - BAIXO
    if re.search(r"(assinado|subscrito|subscrevi|assin[.]|campo grande|mato grosso)", texto_lower):
        scores["assinatura"] += 1

    return scores


def analisar_pdf_completo(
    caminho_pdf: str,
    verboso: bool = False,
    max_chars: int = 280_000,
) -> Tuple[List[int], List[str]]:
    """
    Analisa todas as páginas do PDF e retorna as mais relevantes dentro do orçamento.

    Estratégia:
    - Sempre inclui primeiras 3 e últimas 2 páginas (contexto obrigatório)
    - Ordena o restante por score decrescente
    - Adiciona páginas por score até atingir max_chars (sem truncar no meio)

    Args:
        caminho_pdf: caminho do arquivo PDF
        verboso: se True, imprime score de cada página
        max_chars: limite de caracteres total (padrão: 280k ≈ 70k tokens)

    Returns:
        (lista de índices de páginas selecionadas em ordem, lista de motivos)
    """
    doc = fitz.open(caminho_pdf)
    total_paginas = len(doc)

    scores_por_pagina = []
    for i in range(total_paginas):
        texto = doc[i].get_text("text")
        if not texto.strip():
            continue
        scores = calcular_score_pagina(texto)
        score_total = sum(scores.values())
        scores_por_pagina.append((i, texto, scores, score_total))
        if verboso:
            print(f"  Pagina {i+1}: score={score_total} | {scores}")

    doc.close()

    if total_paginas <= 30:
        paginas_selecionadas = [idx for idx, _, _, _ in scores_por_pagina]
        razoes = [f"PDF pequeno ({total_paginas} pgs), processando tudo"]
        return paginas_selecionadas, razoes

    # Páginas obrigatórias (primeiras 3 + últimas 2)
    obrigatorias = set()
    for i in range(min(3, total_paginas)):
        obrigatorias.add(i)
    for i in range(max(0, total_paginas - 2), total_paginas):
        obrigatorias.add(i)

    indices_selecionados = set(obrigatorias)
    chars_usados = sum(
        len(t) for idx, t, _, _ in scores_por_pagina if idx in obrigatorias
    )
    motivos = {i: "obrigatoria" for i in obrigatorias}

    # Adiciona páginas por score decrescente até encher o orçamento
    candidatas = sorted(
        [(idx, t, sc) for idx, t, _, sc in scores_por_pagina if idx not in obrigatorias],
        key=lambda x: x[2],
        reverse=True,
    )
    for idx, texto, score in candidatas:
        if score == 0:
            break  # nenhuma relevância
        chars_pagina = len(texto)
        if chars_usados + chars_pagina > max_chars:
            continue  # pula esta mas verifica próximas (menores)
        indices_selecionados.add(idx)
        chars_usados += chars_pagina
        motivos[idx] = f"score={score}"

    paginas_selecionadas_list = sorted(list(indices_selecionados))
    razoes_finais = [f"Pagina {i+1}: {motivos.get(i, 'selecionada')}" for i in paginas_selecionadas_list]

    return paginas_selecionadas_list, razoes_finais


def classificar_paginas_3_tiers(caminho_pdf: str) -> dict:
    """
    Classifica todas as paginas do PDF em 3 tiers usando apenas heuristica (sem API).

    Tier CRITICA  (score >= 10 OU primeiras 3 / ultimas 2): sempre vai ao Opus pass 1.
    Tier SECUNDARIA (score 3-9): validada pelo Sonnet; vai ao Opus pass 2 se necessario.
    Tier BAIXA (score 0-2): nunca enviada a nenhum LLM.

    Args:
        caminho_pdf: caminho do arquivo PDF

    Returns:
        {
            "criticas": [list de indices de paginas],
            "secundarias": [list de indices de paginas],
            "baixas": [list de indices de paginas],
            "textos": {idx: "texto da pagina"},
            "scores": {idx: score},
            "total_paginas": int,
        }
    """
    doc = fitz.open(caminho_pdf)
    total_paginas = len(doc)

    # Paginas obrigatorias: primeiras 10 + ultimas 5 (mais contexto inicial/final)
    obrigatorias = set()
    for i in range(min(10, total_paginas)):
        obrigatorias.add(i)
    for i in range(max(0, total_paginas - 5), total_paginas):
        obrigatorias.add(i)

    criticas = []
    secundarias = []
    baixas = []
    textos = {}
    scores = {}

    for i in range(total_paginas):
        texto = doc[i].get_text("text")
        if not texto.strip():
            continue

        score_dict = calcular_score_pagina(texto)
        score_total = sum(score_dict.values())

        textos[i] = texto
        scores[i] = score_total

        # Tier CRITICA: Score >= 4 OU Obrigatoria
        # Threshold conservador: documentos jurídicos exigem máxima cobertura.
        # Score 4 = ex: 1 palavra financeira (3) + 1 índice (2) — página de contrato sem keyword exata.
        if score_total >= 4 or i in obrigatorias:
            criticas.append(i)
        elif 2 <= score_total < 4:
            secundarias.append(i)
        else:
            # score 0-1 e nao obrigatoria: certidões, publicações, capas
            baixas.append(i)

    doc.close()

    return {
        "criticas": sorted(criticas),
        "secundarias": sorted(secundarias),
        "baixas": sorted(baixas),
        "textos": textos,
        "scores": scores,
        "total_paginas": total_paginas,
    }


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
