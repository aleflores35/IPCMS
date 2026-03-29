#!/usr/bin/env python3
"""
testar_selecionador.py — Testa o selecionador inteligente de páginas.
Processa um PDF real e mostra quais páginas foram selecionadas e por quê.
"""

import sys
import os
from pathlib import Path
from selecionador_inteligente import processar_pdf_inteligente, analisar_pdf_completo


def testar_pdf(caminho_pdf: str):
    """Processa um PDF e mostra análise detalhada."""
    if not os.path.exists(caminho_pdf):
        print(f"Erro: arquivo não encontrado: {caminho_pdf}")
        return

    print(f"\n{'='*70}")
    print(f"Testando selecionador inteligente")
    print(f"{'='*70}")
    print(f"Arquivo: {caminho_pdf}\n")

    # Análise detalhada
    print("📊 Analisando PDF...\n")
    paginas_idx, razoes = analisar_pdf_completo(caminho_pdf, verboso=True)

    # Processamento
    print(f"\n✂️  Selecionando páginas...\n")
    texto_selecionado, stats = processar_pdf_inteligente(caminho_pdf, verboso=True)

    # Resultado
    print(f"\n{'='*70}")
    print("📋 RESULTADO")
    print(f"{'='*70}")
    print(f"Total de páginas no PDF:     {stats['total_paginas']}")
    print(f"Páginas selecionadas:        {stats['paginas_selecionadas']}")
    print(f"Percentual de redução:       {stats['percentual_reducao']:.1f}%")
    print(f"Caracteres extraídos:        {stats['caracteres']:,}")

    print(f"\n📍 Páginas selecionadas:")
    for razao in stats['razoes']:
        print(f"   {razao}")

    print(f"\n✅ Selecionador testado com sucesso!")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        # Procura por um PDF de teste nas pastas conhecidas
        pasta_teste = Path("../BRUNO-L2019")
        if pasta_teste.exists():
            pdfs = list(pasta_teste.glob("*.pdf"))
            if pdfs:
                print(f"Nenhum arquivo especificado. Usando: {pdfs[0]}")
                testar_pdf(str(pdfs[0]))
            else:
                print("Uso: python testar_selecionador.py <caminho_do_pdf>")
                print(f"\nPasta de teste não tem PDFs: {pasta_teste}")
        else:
            print("Uso: python testar_selecionador.py <caminho_do_pdf>")
            print("\nExemplo:")
            print("  python testar_selecionador.py ../BRUNO-L2019/processo.pdf")
    else:
        testar_pdf(sys.argv[1])
