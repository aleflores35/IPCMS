"""
main.py — Pipeline principal do MVP IPC-MS.

Fluxo completo:
  1. Captura & Sincronização (Lê PDFs)
  2. Extração de Dados (Claude API)
  3. Classificação & Árvore de Decisão
  4. Validação de Parâmetros (.docx)
  5. Pipeline de Fluxo (Executa cálculos automaticamente)
  6. Geração de Memória de Cálculo (.xlsx)
  7. Orquestração Final (Preenche template Word)

Uso:
  python main.py <pasta_do_processo>

  Flags opcionais:
    --sem-api       Usa dados simulados (sem consumir API)
    --so-parametros Para após gerar o documento de parâmetros (etapa 4)

Exemplo:
  python main.py "C:/Drive/Processos/L2024.151"
  python main.py "C:/Drive/Processos/L2019.277" --so-parametros
"""

import os
import sys
import json
import re
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

import extrator
import classificador
import preenchedor
import parametros
import gerador_excel
from calculador_m1 import calcular_m1
from calculador_m2 import calcular_m2
from calculador_m3 import calcular_m3, calcular_m4
from calculador_m5 import calcular_m5
from calculador_m6 import calcular_m6, calcular_m6a
from calculador_m8 import calcular_m8


def validar_ambiente():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise EnvironmentError(
            "ANTHROPIC_API_KEY não definida. "
            "Crie um arquivo .env com ANTHROPIC_API_KEY=sk-ant-..."
        )
    templates_dir = os.environ.get(
        "TEMPLATES_DIR",
        str(Path(__file__).parent.parent / "Templates")
    )
    if not os.path.isdir(templates_dir):
        raise FileNotFoundError(
            f"Pasta de templates não encontrada: {templates_dir}"
        )
    return templates_dir


def _nome_laudo(nome_pasta: str) -> str:
    match = re.search(r"(L\d{4}[.\-]\d+)", nome_pasta, re.IGNORECASE)
    if match:
        return match.group(1).replace(".", "-") + "-33"
    return nome_pasta + "-33"


def executar_calculo(modelo: str, dados: dict) -> dict | None:
    """Chama o calculador correspondente ao modelo."""
    if modelo == "M1":
        return calcular_m1(dados)
    elif modelo == "M2":
        return calcular_m2(dados)
    elif modelo == "M3":
        return calcular_m3(dados)
    elif modelo == "M4":
        return calcular_m4(dados)
    elif modelo == "M5":
        return calcular_m5(dados)
    elif modelo == "M6a":
        return calcular_m6a(dados)
    elif modelo in ("M6", "M6b", "M6c"):
        resultado = calcular_m6(dados)
        resultado["modelo"] = modelo
        return resultado
    elif modelo == "M8":
        return calcular_m8(dados)
    else:
        print(f"  AVISO: Calculador para {modelo} não implementado ainda.")
        return None


def processar(pasta_processo: str, so_parametros: bool = False, simular: bool = False):
    pasta    = os.path.abspath(pasta_processo)
    nome_p   = os.path.basename(pasta)
    nome_ldo = _nome_laudo(nome_p)

    prefixo = "[SIMULANDO] " if simular else ""
    print(f"\n{'='*60}")
    print(f"  IPC-MS — {prefixo}Gerador de Laudo Pericial")
    print(f"  Processo: {nome_p}")
    print(f"  Iniciado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print(f"{'='*60}")

    templates_dir = validar_ambiente()

    # ── ETAPA 1: Extração via Claude ──────────────────────────────────────────
    print(f"\n[1/7] Extraindo dados do processo (Claude API)...")
    pdfs = sorted([f for f in os.listdir(pasta) if f.lower().endswith(".pdf")])
    dados = extrator.extrair_dados(pasta)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dados_path = os.path.join(pasta, f"_dados_extraidos_gemini-opus46_{ts}.json")
    with open(dados_path, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2, default=str)
    print(f"  -> Dados salvos em: {dados_path}")

    # ── ETAPA 2: Classificação do modelo ─────────────────────────────────────
    print(f"\n[2/7] Classificando modelo de cálculo...")
    modelo, template_nome = classificador.classificar(dados)

    # ── ETAPA 3: Documento de Parâmetros ─────────────────────────────────────
    print(f"\n[3/7] Gerando Documento de Parâmetros...")
    params_path = parametros.gerar_documento_parametros(
        dados=dados,
        modelo=modelo,
        pasta_processo=pasta,
        pdfs_analisados=pdfs,
    )
    print(f"  -> Parâmetros: {params_path}")

    if so_parametros:
        print(f"\n{'='*60}")
        print(f"  OK ETAPA 3 CONCLUÍDA — modo --so-parametros")
        print(f"  Revise: {params_path}")
        print(f"  Depois rode sem a flag para continuar.")
        print(f"{'='*60}\n")
        return params_path

    # ── ETAPA 4: Pipeline de Fluxo ────────────────────────────────────────────
    print(f"\n[4/7] Acionando Pipeline de Fluxo ({modelo})...")
    resultado_calculo = executar_calculo(modelo, dados)

    if resultado_calculo:
        # Exibe avisos do calculador
        for aviso in resultado_calculo.get("avisos", []):
            print(f"  AVISO: {aviso}")

        # Salva resultado do cálculo em JSON
        calc_path = os.path.join(pasta, "_calculos.json")
        with open(calc_path, "w", encoding="utf-8") as f:
            json.dump(resultado_calculo, f, ensure_ascii=False, indent=2, default=str)
        print(f"  -> Cálculos salvos em: {calc_path}")

    # ── ETAPA 5: Memória de Cálculo (Excel) ──────────────────────────────────
    print(f"\n[5/7] Gerando memória de cálculo (Excel)...")
    if resultado_calculo:
        excel_path = gerador_excel.gerar_excel(
            resultado=resultado_calculo,
            dados=dados,
            pasta_processo=pasta,
            nome_laudo=nome_ldo,
        )
        print(f"  -> Excel: {excel_path}")

        # Injeta resultados de cálculo nos dados para o template
        preenchedor.injetar_resultados_calculo(dados, resultado_calculo)
    else:
        print(f"  AVISO: Planilha não gerada — cálculos não disponíveis.")
        excel_path = None

    # ── ETAPA 6: Orquestração Word ────────────────────────────────────────────
    print(f"\n[6/7] Orquestrando preenchimento final...")
    template_path = os.path.join(templates_dir, template_nome)
    if not os.path.exists(template_path):
        fallback = os.path.join(templates_dir, "TEMPLATE_M6_CONTRATO.docx")
        print(f"  AVISO: Template {template_nome} não encontrado. Usando fallback.")
        template_path = fallback

    saida_path = os.path.join(pasta, f"{nome_ldo}.docx")
    preenchedor.preencher_template(template_path, dados, pasta, saida_path)

    # Anexa memória de cálculo ao final do laudo (tabela mensal)
    if resultado_calculo and resultado_calculo.get("planilha"):
        print(f"  Anexando memória de cálculo ao laudo...")
        preenchedor.anexar_memoria_calculo(saida_path, resultado_calculo)

    print(f"\n{'='*60}")
    print(f"  OK CONCLUÍDO!")
    print(f"  Modelo:     {modelo}")
    print(f"  Parâmetros: {params_path}")
    if excel_path:
        print(f"  Planilha:   {excel_path}")
    print(f"  Laudo:      {saida_path}")
    print(f"{'='*60}\n")

    return saida_path


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        print("\nUso: python main.py <pasta_do_processo> [--so-parametros]")
        sys.exit(1)

    pasta = args[0]
    so_parametros = "--so-parametros" in args

    if not os.path.isdir(pasta):
        print(f"Erro: pasta não encontrada: {pasta}")
        sys.exit(1)

    try:
        processar(pasta, so_parametros=so_parametros)
    except Exception as e:
        print(f"\nERRO: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
