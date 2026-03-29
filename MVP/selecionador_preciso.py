"""
selecionador_preciso.py — Seleção de páginas com validação por Claude.

Estratégia de máxima precisão:
1. Heurística rápida: pré-filtra páginas óbvias (reduz de 200+ para ~50)
2. Claude valida: envia resumo de cada página para Claude confirmar relevância
3. Resultado: apenas páginas que Claude confirmou como relevantes

Objetivo: não perder nenhum dado crítico (nomeação, decisão, quesitos, parâmetros)
"""

import fitz  # PyMuPDF
import json
import anthropic
from typing import List, Dict, Tuple


SCHEMA_VALIDACAO = {
    "é_relevante": "true se a página contém dados críticos para o laudo pericial, false caso contrário",
    "tipo_conteudo": "O que a página contém: 'capa', 'índice', 'decisão_nomeação', 'quesitos', 'dados_financeiros', 'índices_correção', 'assinatura', 'irrelevante'",
    "dados_encontrados": "Resumo dos dados-chave encontrados (ex: 'Nomeado perito em 15/03/2020', 'PASEP, saldo R$ 5.000')",
    "confiança": "Nível de confiança: 'alta', 'média' ou 'baixa'"
}


def extrair_resumo_pagina(caminho_pdf: str, num_pagina: int, max_chars: int = 1500) -> str:
    """Extrai resumo da página para análise."""
    doc = fitz.open(caminho_pdf)
    if num_pagina >= len(doc):
        return ""
    texto = doc[num_pagina].get_text("text")
    doc.close()
    return texto[:max_chars].strip()


def validar_paginas_com_claude(
    caminho_pdf: str,
    paginas_indices: List[int],
    model: str = "claude-opus-4-6"
) -> Dict[int, Dict]:
    """
    Envia resumos das páginas para Claude validar relevância.

    Args:
        caminho_pdf: caminho do PDF
        paginas_indices: índices das páginas pré-selecionadas
        model: modelo Claude a usar

    Returns:
        Dict: {índice_página: {'relevante': bool, 'tipo': str, 'dados': str, ...}}
    """
    validacoes = {}

    client = anthropic.Anthropic()

    schema_json = json.dumps(SCHEMA_VALIDACAO, ensure_ascii=False, indent=2)

    # Processa em lotes (máx 5 páginas por chamada para não sobrecarregar)
    lote_size = 5

    for lote_inicio in range(0, len(paginas_indices), lote_size):
        lote_fim = min(lote_inicio + lote_size, len(paginas_indices))
        lote = paginas_indices[lote_inicio:lote_fim]

        # Monta o contexto com resumos das páginas
        resumos_paginas = []
        for idx in lote:
            resumo = extrair_resumo_pagina(caminho_pdf, idx)
            if resumo:
                resumos_paginas.append(f"=== PÁGINA {idx+1} ===\n{resumo}")

        if not resumos_paginas:
            continue

        contexto = "\n\n".join(resumos_paginas)

        prompt = f"""Você recebera trechos de páginas de um processo judicial brasileiro.
Sua tarefa é validar se cada página contém dados CRÍTICOS para um laudo pericial contabil.

DADOS CRÍTICOS que você deve procurar:
- Nomeação do perito (data, cargo, processo)
- Decisão judicial (parâmetros, índices, taxas de juros)
- Quesitos formulados
- Dados financeiros (saldos, extratos, movimentações)
- Índices de correção monetária (INPC, IGPM, BTNF, etc.)

Para CADA página, retorne um JSON com:
{schema_json}

PÁGINAS A VALIDAR:
{contexto}

Retorne um JSON array com a validação de cada página (nesta ordem exata):
[
  {{"numero_pagina": {lote[0]+1}, "é_relevante": true/false, "tipo_conteudo": "...", "dados_encontrados": "...", "confiança": "alta/média/baixa"}},
  ...
]

Retorne APENAS o JSON array, sem explicações adicionais."""

        try:
            response = client.messages.create(
                model=model,
                max_tokens=2048,
                messages=[{"role": "user", "content": prompt}]
            )

            texto_resposta = response.content[0].text.strip()

            # Remove markdown se presente
            if texto_resposta.startswith("```"):
                linhas = texto_resposta.split("\n")
                texto_resposta = "\n".join(linhas[1:-1])

            resultados = json.loads(texto_resposta)

            # Armazena validações
            for resultado in resultados:
                idx_pagina = resultado.get("numero_pagina", 0) - 1
                validacoes[idx_pagina] = {
                    "relevante": resultado.get("é_relevante", False),
                    "tipo": resultado.get("tipo_conteudo", "desconhecido"),
                    "dados": resultado.get("dados_encontrados", ""),
                    "confianca": resultado.get("confiança", "média")
                }

        except json.JSONDecodeError as e:
            print(f"  ⚠️  Erro ao parsear resposta Claude: {e}")
            # Fallback: considera páginas como relevantes se Claude não conseguiu validar
            for idx in lote:
                validacoes[idx] = {
                    "relevante": True,
                    "tipo": "não_validado",
                    "dados": "Erro na validação - mantido para segurança",
                    "confianca": "baixa"
                }

    return validacoes


def processar_pdf_preciso(
    caminho_pdf: str,
    usar_validacao_claude: bool = True,
    verboso: bool = False
) -> Tuple[str, Dict]:
    """
    Processa PDF com máxima precisão (heurística + validação Claude).

    Args:
        caminho_pdf: caminho do PDF
        usar_validacao_claude: se True, usa Claude para validar
        verboso: se True, imprime detalhes

    Returns:
        (texto selecionado, estatísticas)
    """
    from selecionador_inteligente import analisar_pdf_completo

    doc = fitz.open(caminho_pdf)
    total_paginas = len(doc)
    doc.close()

    if verboso:
        print(f"\n[SELECIONADOR PRECISO] Analisando: {caminho_pdf}")
        print(f"  Total de páginas: {total_paginas}")

    # 1. Heurística rápida (pré-filtro)
    if verboso:
        print(f"  [1/2] Pré-filtragem heurística...")
    paginas_pre_selecionadas, _ = analisar_pdf_completo(caminho_pdf, verboso=False)

    # 2. Validação com Claude (se ativado e há páginas para validar)
    paginas_finais = paginas_pre_selecionadas
    validacoes = {}

    if usar_validacao_claude and len(paginas_pre_selecionadas) > 0:
        if verboso:
            print(f"  [2/2] Validação com Claude ({len(paginas_pre_selecionadas)} páginas)...")

        validacoes = validar_paginas_com_claude(caminho_pdf, paginas_pre_selecionadas)

        # Filtra apenas páginas que Claude confirmou como relevantes
        # MAS: mantém páginas não validadas para máxima segurança
        paginas_finais = [
            idx for idx in paginas_pre_selecionadas
            if validacoes.get(idx, {}).get("relevante", True)
        ]

        if verboso:
            relevantes = sum(1 for v in validacoes.values() if v.get("relevante"))
            print(f"    Claude confirmou: {relevantes}/{len(validacoes)} páginas")

    # Extração final
    doc = fitz.open(caminho_pdf)
    paginas_texto = []

    for idx in paginas_finais:
        if 0 <= idx < len(doc):
            texto = doc[idx].get_text("text")
            if texto.strip():
                validacao_info = validacoes.get(idx, {})
                tipo = validacao_info.get("tipo", "")
                tipo_str = f" [{tipo}]" if tipo else ""
                paginas_texto.append(f"[Página {idx+1}]{tipo_str}\n{texto.strip()}")

    doc.close()
    texto_selecionado = "\n\n".join(paginas_texto)

    # Estatísticas
    stats = {
        "total_paginas": total_paginas,
        "paginas_pre_filtradas": len(paginas_pre_selecionadas),
        "paginas_finais": len(paginas_finais),
        "percentual_reducao": 100 * (1 - len(paginas_finais) / max(1, total_paginas)),
        "caracteres": len(texto_selecionado),
        "validacoes": validacoes,
        "metodo": "heurística+Claude" if usar_validacao_claude else "heurística"
    }

    if verboso:
        print(f"  ✅ Resultado: {len(paginas_finais)}/{total_paginas} páginas ({stats['percentual_reducao']:.0f}% redução)")
        print(f"     Método: {stats['metodo']}")
        print(f"     Caracteres: {stats['caracteres']:,}")

    return texto_selecionado, stats
