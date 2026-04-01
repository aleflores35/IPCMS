"""
selecionador_preciso.py — Seleção de páginas com validação por Claude e Gemini.

Estratégia de máxima precisão:
1. Heurística rápida: pré-filtra páginas óbvias.
2. Claude/Gemini valida: confirma relevância das páginas.
3. Resultado: apenas páginas confirmadas como relevantes.
"""

import os
import fitz  # PyMuPDF
import json
import anthropic
import google.genai as genai
from google.genai import types as genai_types
from dotenv import load_dotenv
from typing import List, Dict, Tuple

load_dotenv()
_gemini_key = os.environ.get("GEMINI_API_KEY")
_gemini_client = genai.Client(api_key=_gemini_key) if _gemini_key else None

SCHEMA_VALIDACAO = {
    "é_relevante": "true se a página contém dados críticos para o laudo pericial, false caso contrário",
    "tipo_conteudo": "O que a página contém: 'capa', 'índice', 'decisão_nomeação', 'quesitos', 'dados_financeiros', 'índices_correção', 'assinatura', 'irrelevante'",
    "dados_encontrados": "Resumo dos dados-chave encontrados",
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
    model: str = "claude-sonnet-4-6"
) -> Dict[int, Dict]:
    """Envia resumos das páginas para Claude validar relevância."""
    validacoes = {}
    client = anthropic.Anthropic()
    schema_json = json.dumps(SCHEMA_VALIDACAO, ensure_ascii=False, indent=2)
    lote_size = 5

    for lote_inicio in range(0, len(paginas_indices), lote_size):
        lote_fim = min(lote_inicio + lote_size, len(paginas_indices))
        lote = paginas_indices[lote_inicio:lote_fim]

        resumos_paginas = []
        for idx in lote:
            resumo = extrair_resumo_pagina(caminho_pdf, idx)
            if resumo:
                resumos_paginas.append(f"=== PÁGINA {idx+1} ===\n{resumo}")

        if not resumos_paginas:
            continue

        contexto = "\n\n".join(resumos_paginas)
        prompt = f"""Você recebera trechos de páginas de um processo judicial brasileiro.
Analise se cada página contém dados CRÍTICOS para um laudo pericial contabil.

DADOS CRÍTICOS:
- Nomeação do perito, Decisão judicial, Quesitos formulados, Dados financeiros.
- Índices de correção monetária (INPC, IGPM, BTNF, TR, etc.)

Para CADA página, retorne um JSON com:
{schema_json}

PÁGINAS A VALIDAR:
{contexto}

Retorne um JSON array com a validação de cada página (nesta ordem exata):
[
  {{"numero_pagina": {lote[0]+1}, "é_relevante": true/false, "tipo_conteudo": "...", "dados_encontrados": "...", "confiança": "..."}},
  ...
]"""

        try:
            response = client.messages.create(
                model=model,
                max_tokens=2048,
                messages=[{"role": "user", "content": prompt}]
            )
            texto_resposta = response.content[0].text.strip()
            if "```json" in texto_resposta:
                texto_resposta = texto_resposta.split("```json")[1].split("```")[0]
            
            resultados = json.loads(texto_resposta)
            for resultado in resultados:
                idx_pagina = resultado.get("numero_pagina", 0) - 1
                validacoes[idx_pagina] = {
                    "relevante": resultado.get("é_relevante", False),
                    "tipo": resultado.get("tipo_conteudo", "desconhecido"),
                    "dados": resultado.get("dados_encontrados", ""),
                    "confianca": resultado.get("confiança", "média")
                }
        except Exception as e:
            print(f"  ⚠️ Erro validação Claude: {e}")
            for idx in lote:
                validacoes[idx] = {"relevante": True, "tipo": "não_validado"}

    return validacoes

def validar_tier_secundario_gemini(textos_secundarios: dict) -> dict:
    """
    Usa Gemini Flash (1M tokens) para classificar paginas secundarias em lotes.

    Lotes de 60 paginas (~180k chars) para evitar timeouts 504.
    Retry automatico em caso de falha (ate 3 tentativas por lote).
    Fallback SEGURO em caso de erro persistente: marca como "critica"
    para nao perder paginas potencialmente importantes em documentos juridicos.
    """
    if not textos_secundarios:
        return {}

    if not _gemini_client:
        print("  AVISO: Gemini API Key nao encontrada. Promovendo secundarias para criticas (seguro).")
        return {idx: "critica" for idx in textos_secundarios}

    indices = sorted(textos_secundarios.keys())
    resultado_final = {}

    TAMANHO_LOTE = 60   # 60 pag x ~3000 chars = ~180k chars — seguro contra timeout 504
    MAX_CHARS_PAGINA = 2500   # limita cada pagina para controlar tamanho do lote
    lotes = [indices[i:i + TAMANHO_LOTE] for i in range(0, len(indices), TAMANHO_LOTE)]

    if len(lotes) > 1:
        print(f"  [Gemini Flash] Classificando {len(indices)} paginas em {len(lotes)} lotes ({TAMANHO_LOTE} pag/lote)...")
    else:
        print(f"  [Gemini Flash] Lote: {len(lote_indices := lotes[0])} paginas ({sum(len(textos_secundarios[i][:MAX_CHARS_PAGINA]) for i in lote_indices):,} chars)...")

    _map_str_to_key = {str(k): k for k in textos_secundarios.keys()}

    for n_lote, lote_indices in enumerate(lotes):
        chars_lote = sum(len(textos_secundarios[i][:MAX_CHARS_PAGINA]) for i in lote_indices)
        if len(lotes) > 1:
            print(f"  [Gemini Flash] Lote {n_lote+1}/{len(lotes)}: {len(lote_indices)} paginas ({chars_lote:,} chars)...")

        contexto_lote = "\n\n".join([
            f"--- ID {idx} ---\n{textos_secundarios[idx][:MAX_CHARS_PAGINA]}"
            for idx in lote_indices
        ])

        prompt = f"""Você recebeu trechos de páginas de um processo judicial brasileiro para perícia contábil.
Classifique cada página em uma categoria:

"critica"    — nomeação perito, decisão judicial, quesitos, parâmetros de cálculo,
               índices de correção (IPC, INPC, BTNF, TR, IGP-M), dados financeiros
               (saldos, extratos, demonstrativos, contratos, cédulas rurais, PASEP,
               poupança, comissão de permanência, mora descaracterizada, anatocismo).

"secundaria" — contexto de suporte (histórico processual, procurações, intimações,
               contestações) mas SEM dados críticos acima.

"baixa"      — certidões, publicações, capas, termos de juntada, páginas formais,
               despachos de mero expediente, carimbos.

PÁGINAS A CLASSIFICAR:
{contexto_lote}

Retorne APENAS um JSON array. Exatamente {len(lote_indices)} itens:
[
  {{"idx": "NUMERO_ID", "tier": "critica"|"secundaria"|"baixa", "motivo": "breve justificativa"}},
  ...
]"""

        sucesso = False
        for tentativa in range(3):
            try:
                import time as _time
                response = _gemini_client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        response_mime_type="application/json",
                    ),
                )
                items = json.loads(response.text)
                for item in items:
                    idx_str = str(item.get("idx"))
                    tier = item.get("tier")
                    if tier not in ("critica", "secundaria", "baixa"):
                        tier = "secundaria"
                    chave = _map_str_to_key.get(idx_str)
                    if chave is not None:
                        resultado_final[chave] = tier
                sucesso = True
                break
            except Exception as e:
                espera = 15 * (tentativa + 1)
                print(f"  AVISO Gemini erro: {e} — lote {n_lote+1} tentativa {tentativa+1}/3 (aguardando {espera}s)")
                if tentativa < 2:
                    _time.sleep(espera)

        if not sucesso:
            # Fallback seguro: promove para critica (nao perde paginas importantes)
            print(f"  AVISO: Lote {n_lote+1} falhou todas as tentativas — promovendo para CRITICA (seguro).")
            for idx in lote_indices:
                if idx not in resultado_final:
                    resultado_final[idx] = "critica"

    # Fallback para qualquer pagina nao processada
    for idx in indices:
        if idx not in resultado_final:
            resultado_final[idx] = "critica"  # seguro: nunca perde pagina importante

    return resultado_final

def processar_pdf_preciso(caminho_pdf: str, usar_validacao_claude: bool = True, verboso: bool = False) -> Tuple[str, Dict]:
    from selecionador_inteligente import analisar_pdf_completo
    doc = fitz.open(caminho_pdf)
    total_paginas = len(doc)
    doc.close()

    if verboso:
        print(f"\n[SELECIONADOR PRECISO] Analisando: {caminho_pdf} ({total_paginas} fls)")

    paginas_pre_selecionadas, _ = analisar_pdf_completo(caminho_pdf, verboso=False)
    paginas_finais = paginas_pre_selecionadas
    validacoes = {}

    if usar_validacao_claude and paginas_pre_selecionadas:
        validacoes = validar_paginas_com_claude(caminho_pdf, paginas_pre_selecionadas)
        paginas_finais = [idx for idx in paginas_pre_selecionadas if validacoes.get(idx, {}).get("relevante", True)]

    doc = fitz.open(caminho_pdf)
    paginas_texto = []
    for idx in paginas_finais:
        if 0 <= idx < len(doc):
            texto = doc[idx].get_text("text").strip()
            if texto:
                tipo = validacoes.get(idx, {}).get("tipo", "")
                tipo_str = f" [{tipo}]" if tipo else ""
                paginas_texto.append(f"[Página {idx+1}]{tipo_str}\n{texto}")
    doc.close()

    texto_selecionado = "\n\n".join(paginas_texto)
    stats = {
        "total_paginas": total_paginas,
        "paginas_finais": len(paginas_finais),
        "percentual_reducao": 100 * (1 - len(paginas_finais) / max(1, total_paginas)),
        "caracteres": len(texto_selecionado),
        "validacoes": validacoes,
        "metodo": "heurística+Claude" if usar_validacao_claude else "heurística"
    }

    return texto_selecionado, stats
