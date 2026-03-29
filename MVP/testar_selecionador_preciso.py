#!/usr/bin/env python3
"""
testar_selecionador_preciso.py — Testa o selecionador com validação Claude.

Mostra:
1. Pré-filtragem heurística (rápido)
2. Validação Claude (preciso)
3. Resultado final com tipos de conteúdo identificados
"""

import sys
import os
from pathlib import Path
from selecionador_preciso import processar_pdf_preciso
from selecionador_inteligente import analisar_pdf_completo


def testar_pdf_preciso(caminho_pdf: str, com_claude: bool = True):
    """Processa um PDF com máxima precisão."""
    if not os.path.exists(caminho_pdf):
        print(f"❌ Arquivo não encontrado: {caminho_pdf}")
        return

    print(f"\n{'='*70}")
    print(f"🔬 Selecionador Preciso (Heurística + Claude)")
    print(f"{'='*70}")
    print(f"📄 Arquivo: {os.path.basename(caminho_pdf)}\n")

    # Teste 1: Heurística pura
    print("1️⃣  PRÉ-FILTRAGEM HEURÍSTICA")
    print("-" * 70)
    paginas_heur, razoes_heur = analisar_pdf_completo(caminho_pdf, verboso=False)
    print(f"   Páginas pré-selecionadas: {len(paginas_heur)}")
    for i, razao in enumerate(razoes_heur[:3]):
        print(f"   • {razao}")
    if len(razoes_heur) > 3:
        print(f"   ... (+{len(razoes_heur)-3} mais)\n")
    else:
        print()

    # Teste 2: Com validação Claude
    if com_claude:
        print("2️⃣  VALIDAÇÃO COM CLAUDE")
        print("-" * 70)
        print("   Enviando para Claude validar relevância...")
        print("   (Verificando: decisão, quesitos, dados financeiros, índices)\n")

    texto_selecionado, stats = processar_pdf_preciso(
        caminho_pdf,
        usar_validacao_claude=com_claude,
        verboso=True
    )

    # Resultado final
    print(f"\n{'='*70}")
    print("📊 RESULTADO FINAL")
    print(f"{'='*70}")
    print(f"Total de páginas no PDF:     {stats['total_paginas']}")
    print(f"Pré-filtradas (heurística):  {stats['paginas_pre_filtradas']}")
    print(f"Selecionadas (final):        {stats['paginas_finais']}")
    print(f"Percentual de redução:       {stats['percentual_reducao']:.1f}%")
    print(f"Caracteres extraídos:        {stats['caracteres']:,}")
    print(f"Método usado:                {stats['metodo']}")

    if stats.get('validacoes'):
        print(f"\n📋 TIPOS DE CONTEÚDO IDENTIFICADOS:")
        tipos = {}
        for idx, validacao in stats['validacoes'].items():
            tipo = validacao.get('tipo', 'desconhecido')
            if tipo not in tipos:
                tipos[tipo] = []
            tipos[tipo].append(idx + 1)

        for tipo in sorted(tipos.keys()):
            paginas = tipos[tipo]
            print(f"   • {tipo}: páginas {paginas[:3]}{'...' if len(paginas) > 3 else ''}")

        print(f"\n💡 DADOS ENCONTRADOS:")
        for idx, validacao in list(stats['validacoes'].items())[:3]:
            dados = validacao.get('dados', '')
            if dados:
                print(f"   Página {idx+1}: {dados}")

    print(f"\n✅ Teste concluído!")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    com_claude = True

    # Verifica argumento --sem-claude
    if "--sem-claude" in sys.argv:
        com_claude = False
        sys.argv.remove("--sem-claude")

    if len(sys.argv) < 2:
        # Procura por um PDF de teste
        pasta_teste = Path("../BRUNO-L2019")
        if pasta_teste.exists():
            pdfs = list(pasta_teste.glob("*.pdf"))
            if pdfs:
                print(f"\n📍 Nenhum arquivo especificado.")
                print(f"   Usando: {pdfs[0].name}\n")
                testar_pdf_preciso(str(pdfs[0]), com_claude=com_claude)
            else:
                print("❌ Nenhum PDF encontrado em:", pasta_teste)
                print("\nUso: python testar_selecionador_preciso.py <caminho_do_pdf> [--sem-claude]")
        else:
            print("Uso: python testar_selecionador_preciso.py <caminho_do_pdf> [--sem-claude]")
            print("\nExemplo:")
            print("  python testar_selecionador_preciso.py ../BRUNO-L2019/processo.pdf")
            print("  python testar_selecionador_preciso.py ../BRUNO-L2019/processo.pdf --sem-claude")
    else:
        testar_pdf_preciso(sys.argv[1], com_claude=com_claude)
