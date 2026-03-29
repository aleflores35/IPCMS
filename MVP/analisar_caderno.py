#!/usr/bin/env python3
"""
analisar_caderno.py — Analisa o caderno-unificado.pdf e extrai:
1. Número total de processos
2. Processos com nomeação do IPCMS
3. Processos com outras nomeações (peritos)
"""

import os
import json
from dotenv import load_dotenv
import anthropic

# Carrega variáveis de ambiente
load_dotenv()

def ler_caderno_extraido():
    """Lê o arquivo de texto extraído do caderno."""
    try:
        with open("caderno_selecionado.txt", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        print("Erro: caderno_selecionado.txt nao encontrado")
        return None


def analisar_com_claude(texto_caderno: str) -> dict:
    """Usa Claude para analisar o caderno e extrair nomeacoes."""

    client = anthropic.Anthropic()

    # Pega apenas os primeiros 100k caracteres para não exceder contexto
    texto_resumido = texto_caderno[:100000]

    prompt = f"""Voce recebera o conteudo de um caderno de nomeacoes de peritos do Tribunal de Justica de MS.

Sua tarefa e:
1. Identificar TODOS os processos listados
2. Para cada processo, verificar se o IPCMS (Instituto de Pericias Cientificas de Mato Grosso do Sul) foi nomeado como perito
3. Retornar duas listas separadas

IMPORTANTE: O IPCMS pode aparecer de diferentes formas:
- "IPC-MS"
- "Instituto de Pericias Cientificas de Mato Grosso do Sul"
- "IPC/MS"
- "IPCMS"

Retorne APENAS um JSON valido com esta estrutura:
{{
  "total_processos": numero_total,
  "processos_ipcms_nomeado": [
    {{"numero": "XXXX-XX", "comarca": "...", "tipo_acao": "...", "juiz": "..."}},
    ...
  ],
  "processos_outros_peritos": [
    {{"numero": "XXXX-XX", "comarca": "...", "tipo_acao": "...", "perito_nomeado": "..."}},
    ...
  ],
  "resumo": "Descricao geral do que foi encontrado"
}}

Se nao conseguir encontrar informacoes completas, use null para os campos.

CONTEUDO DO CADERNO:
{texto_resumido}

Retorne APENAS o JSON, sem explicacoes adicionais."""

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}]
    )

    texto_resposta = response.content[0].text.strip()

    # Remove markdown se presente
    if texto_resposta.startswith("```"):
        linhas = texto_resposta.split("\n")
        texto_resposta = "\n".join(linhas[1:-1])

    try:
        resultado = json.loads(texto_resposta)
        return resultado
    except json.JSONDecodeError as e:
        print(f"Erro ao parsear JSON de Claude: {e}")
        print(f"Resposta: {texto_resposta[:500]}")
        return None


def salvar_resultado(resultado: dict):
    """Salva o resultado em um arquivo JSON."""
    with open("analise_nomeacoes.json", "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)
    print(f"Resultado salvo em: analise_nomeacoes.json")


def exibir_resultado(resultado: dict):
    """Exibe o resultado de forma formatada."""
    if not resultado:
        return

    print("\n" + "="*70)
    print("ANALISE DO CADERNO-UNIFICADO")
    print("="*70)

    total = resultado.get("total_processos", 0)
    ipcms = len(resultado.get("processos_ipcms_nomeado", []))
    outros = len(resultado.get("processos_outros_peritos", []))

    print(f"\nTotal de processos: {total}")
    print(f"  - IPCMS nomeado: {ipcms}")
    print(f"  - Outros peritos: {outros}")
    print(f"  - Nao identificados: {total - ipcms - outros}")

    if ipcms > 0:
        print(f"\n--- PROCESSOS COM IPCMS NOMEADO ({ipcms}) ---")
        for proc in resultado.get("processos_ipcms_nomeado", [])[:10]:
            num = proc.get("numero", "???")
            comarca = proc.get("comarca", "???")
            tipo = proc.get("tipo_acao", "???")
            juiz = proc.get("juiz", "???")
            print(f"  {num:12} | {comarca:25} | {tipo:25} | {juiz}")
        if ipcms > 10:
            print(f"  ... (+{ipcms-10} mais)")

    if outros > 0:
        print(f"\n--- PROCESSOS COM OUTROS PERITOS ({outros}) ---")
        for proc in resultado.get("processos_outros_peritos", [])[:10]:
            num = proc.get("numero", "???")
            comarca = proc.get("comarca", "???")
            tipo = proc.get("tipo_acao", "???")
            perito = proc.get("perito_nomeado", "???")
            print(f"  {num:12} | {comarca:25} | {perito}")
        if outros > 10:
            print(f"  ... (+{outros-10} mais)")

    resumo = resultado.get("resumo", "")
    if resumo:
        print(f"\nRESUMO: {resumo}")

    print("\n" + "="*70 + "\n")


if __name__ == "__main__":
    print("Lendo caderno extraido...")
    texto = ler_caderno_extraido()

    if not texto:
        exit(1)

    print(f"Tamanho do texto: {len(texto):,} caracteres")
    print("\nAnalisando com Claude...")

    resultado = analisar_com_claude(texto)

    if resultado:
        salvar_resultado(resultado)
        exibir_resultado(resultado)
    else:
        print("Erro: nao conseguiu analisar o caderno")
