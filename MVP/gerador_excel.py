"""
gerador_excel.py — Gera a planilha Excel de cálculos formatada.

Replica o visual das planilhas reais do IPC-MS:
  - Cabeçalho com identificação (IPC-MS, Requerente, Requerido)
  - Colunas com rótulos
  - Valores numéricos formatados
  - Aba RESUMO (para M3/M4 com múltiplas operações)
  - Aba por operação (M3/M4) ou única aba (M1, M6, M8)

Uso:
  path = gerar_excel(resultado_calculo, dados_processo, pasta_processo)
"""

import os
from datetime import date, datetime

import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.utils import get_column_letter


# ── Cores ────────────────────────────────────────────────────────────────────
COR_HEADER_BG   = "003366"   # azul escuro (fundo cabeçalho)
COR_HEADER_FG   = "FFFFFF"   # branco (texto cabeçalho)
COR_COL_BG      = "D9E1F2"   # azul claro (fundo colunas)
COR_COL_FG      = "003366"   # azul escuro (texto colunas)
COR_TOTAL_BG    = "FFF2CC"   # amarelo claro (linha de totais)
COR_AVISO_BG    = "FFE0E0"   # vermelho claro (linha de aviso)

# ── Fontes ────────────────────────────────────────────────────────────────────
FONTE_TITULO    = Font(name="Arial", size=11, bold=True, color=COR_HEADER_FG)
FONTE_CABECALHO = Font(name="Arial", size=10, bold=True, color=COR_COL_FG)
FONTE_DADOS     = Font(name="Arial", size=10)
FONTE_TOTAL     = Font(name="Arial", size=10, bold=True)
FONTE_AVISO     = Font(name="Arial", size=9, italic=True, color="CC0000")

# ── Preenchimentos ────────────────────────────────────────────────────────────
FILL_HEADER  = PatternFill("solid", fgColor=COR_HEADER_BG)
FILL_COL     = PatternFill("solid", fgColor=COR_COL_BG)
FILL_TOTAL   = PatternFill("solid", fgColor=COR_TOTAL_BG)
FILL_AVISO   = PatternFill("solid", fgColor=COR_AVISO_BG)

# ── Bordas ────────────────────────────────────────────────────────────────────
BORDA_FINA = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)

# ── Formatos numéricos ────────────────────────────────────────────────────────
FMT_MOEDA  = 'R$ #,##0.00'
FMT_PCT    = '0.0000%'
FMT_DATA   = 'DD/MM/YYYY'
FMT_NUM    = '#,##0.00'


# ─────────────────────────────────────────────────────────────────────────────
# Funções auxiliares
# ─────────────────────────────────────────────────────────────────────────────

def _header_ipcms(ws, requerente: str, requerido: str, titulo_planilha: str, inicio_linha: int = 1) -> int:
    """Escreve cabeçalho padrão IPC-MS. Retorna próxima linha disponível."""
    linhas_header = [
        "INSTITUTO DE PERÍCIAS CIENTÍFICAS DE MATO GROSSO DO SUL",
        "DIVISÃO DE PERÍCIAS CONTÁBEIS E AUDITORIA",
        f"REQTE: {requerente or ''}",
        f"REQDO: {requerido or ''}",
        f"PLANILHA: {titulo_planilha}",
    ]
    for texto in linhas_header:
        c = ws.cell(row=inicio_linha, column=1, value=texto)
        c.font = Font(name="Arial", size=11, bold=(inicio_linha <= 2), color=COR_HEADER_FG)
        c.fill = FILL_HEADER
        c.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[inicio_linha].height = 18
        inicio_linha += 1
    ws.row_dimensions[inicio_linha - 1].height = 20
    return inicio_linha + 1   # linha em branco após header


def _escrever_linha_col(ws, linha: int, colunas: list[str]):
    """Escreve linha de rótulos das colunas."""
    for col_idx, texto in enumerate(colunas, start=1):
        c = ws.cell(row=linha, column=col_idx, value=texto)
        c.font    = FONTE_CABECALHO
        c.fill    = FILL_COL
        c.border  = BORDA_FINA
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[linha].height = 28
    return linha + 1


def _escrever_dados(ws, linha: int, valores: list, formatos: list | None = None):
    for col_idx, valor in enumerate(valores, start=1):
        c = ws.cell(row=linha, column=col_idx, value=valor)
        c.font   = FONTE_DADOS
        c.border = BORDA_FINA
        c.alignment = Alignment(horizontal="right" if isinstance(valor, (int, float)) else "left",
                                 vertical="center")
        if formatos and col_idx <= len(formatos) and formatos[col_idx - 1]:
            c.number_format = formatos[col_idx - 1]
    return linha + 1


def _escrever_total(ws, linha: int, valores: list, formatos: list | None = None):
    for col_idx, valor in enumerate(valores, start=1):
        c = ws.cell(row=linha, column=col_idx, value=valor)
        c.font   = FONTE_TOTAL
        c.fill   = FILL_TOTAL
        c.border = BORDA_FINA
        c.alignment = Alignment(horizontal="right" if isinstance(valor, (int, float)) else "left",
                                 vertical="center")
        if formatos and col_idx <= len(formatos) and formatos[col_idx - 1]:
            c.number_format = formatos[col_idx - 1]


def _auto_width(ws, min_largura: int = 10):
    """Ajusta largura das colunas automaticamente."""
    for col in ws.columns:
        max_len = min_largura
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            try:
                if cell.value:
                    max_len = max(max_len, len(str(cell.value)) + 2)
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = min(max_len, 40)


# ─────────────────────────────────────────────────────────────────────────────
# Gerador por modelo
# ─────────────────────────────────────────────────────────────────────────────

def _gerar_m1(wb: openpyxl.Workbook, resultado: dict, dados: dict):
    ws = wb.active
    ws.title = "ANEXO 01"

    req = dados.get("requerente_nome", "")
    reqd = dados.get("requerido_nome", "")
    lin = _header_ipcms(ws, req, reqd,
                         "ATUALIZAÇÃO DE DIFERENÇA EM CONTA POUPANÇA")

    # Linha de parâmetros
    ws.cell(row=lin, column=1,
            value=f"Conta Poupança: {dados.get('numero_conta', '—')}").font = FONTE_DADOS
    ws.cell(row=lin, column=3,
            value=f"Percentual aplicado (banco): {resultado['pct_banco']*100:.4f}%").font = FONTE_DADOS
    ws.cell(row=lin, column=5,
            value=f"Percentual determinado: {resultado['pct_correto']*100:.4f}%").font = FONTE_DADOS
    lin += 1
    ws.cell(row=lin, column=1,
            value=f"Saldo Base: R$ {resultado['saldo_base']:,.2f}").font = FONTE_DADOS
    ws.cell(row=lin, column=3,
            value=f"Diferença apurada em {resultado['data_base'].strftime('%d/%m/%Y') if resultado['data_base'] else '—'}: "
                  f"R$ {resultado['diferenca_base']:,.2f}").font = Font(name="Arial", size=10, bold=True)
    lin += 2

    # Colunas
    colunas = ["Data", "Saldo Anterior", "INPC", "Valor Correção",
               "Juros Remuneratórios", "Saldo Atualizado"]
    formatos = [FMT_DATA, FMT_MOEDA, FMT_PCT, FMT_MOEDA, FMT_MOEDA, FMT_MOEDA]
    lin = _escrever_linha_col(ws, lin, colunas)

    # Dados
    for row in resultado.get("planilha", []):
        valores = [
            row["data"],
            row["saldo_anterior"],
            row["inpc"],
            row["correcao"],
            row["juros_remuneratorios"],
            row["saldo_atualizado"],
        ]
        lin = _escrever_dados(ws, lin, valores, formatos)

    # Totais
    lin += 1
    _escrever_total(ws, lin, [
        "TOTAL CORRIGIDO", None, None, None, None,
        resultado["total_corrigido"],
    ], [None, None, None, None, None, FMT_MOEDA])
    lin += 1

    if resultado.get("total_juros_mora"):
        _escrever_total(ws, lin, [
            f"(+) JUROS MORATÓRIOS (1% a.m. desde citação)", None, None, None, None,
            resultado["total_juros_mora"],
        ], [None, None, None, None, None, FMT_MOEDA])
        lin += 1
        _escrever_total(ws, lin, [
            "TOTAL FINAL", None, None, None, None,
            resultado["total_final"],
        ], [None, None, None, None, None, FMT_MOEDA])
        lin += 1

    # Avisos
    for aviso in resultado.get("avisos", []):
        c = ws.cell(row=lin, column=1, value=f"⚠ {aviso}")
        c.font = FONTE_AVISO
        c.fill = FILL_AVISO
        lin += 1

    _auto_width(ws)


def _gerar_m3(wb: openpyxl.Workbook, resultado: dict, dados: dict):
    """Gera aba RESUMO + uma aba por operação."""
    req  = dados.get("requerente_nome", "")
    reqd = dados.get("requerido_nome", "")
    operacoes = resultado.get("operacoes", [])

    # ── RESUMO ──────────────────────────────────────────────────────────────
    ws_res = wb.active
    ws_res.title = "RESUMO"
    lin = _header_ipcms(ws_res, req, reqd, "DEMONSTRATIVO RESUMO DAS OPERAÇÕES")

    colunas_res = ["Operação", "Saldo Banco (R$)", "Saldo Recálculo (R$)", "Diferença (R$)", "Favorável"]
    lin = _escrever_linha_col(ws_res, lin, colunas_res)

    for op in operacoes:
        lin = _escrever_dados(ws_res, lin, [
            op["num_operacao"],
            op["saldo_banco_final"],
            op["saldo_recalc_final"],
            op["diferenca"],
            "SIM" if op["favoravel_requerente"] else "NÃO",
        ], [None, FMT_MOEDA, FMT_MOEDA, FMT_MOEDA, None])

    lin += 1
    _escrever_total(ws_res, lin, [
        "TOTAL",
        resultado["total_banco"],
        resultado["total_correto"],
        resultado["diferenca_total"],
        "",
    ], [None, FMT_MOEDA, FMT_MOEDA, FMT_MOEDA, None])

    _auto_width(ws_res)

    # ── Aba por operação ─────────────────────────────────────────────────────
    colunas_op = [
        "Data", "Histórico",
        "Débito/Crédito\n(Banco)", "Saldo\n(Banco)", "% Banco",
        "Débito/Crédito\n(Recálculo)", "Saldo\n(Recálculo)", "% Recálculo",
        "Diferença",
    ]
    formatos_op = [
        FMT_DATA, None,
        FMT_MOEDA, FMT_MOEDA, FMT_PCT,
        FMT_MOEDA, FMT_MOEDA, FMT_PCT,
        FMT_MOEDA,
    ]

    for op in operacoes:
        nome_aba = str(op["num_operacao"])[:28]   # Excel: max 31 chars
        ws_op = wb.create_sheet(nome_aba)
        lin = _header_ipcms(ws_op, req, reqd,
                              f"DEMONSTRATIVO DE CONTA VINCULADA — OP {op['num_operacao']}")
        lin = _escrever_linha_col(ws_op, lin, colunas_op)

        for row in op.get("linhas", []):
            lin = _escrever_dados(ws_op, lin, [
                row["data"], row["historico"],
                row["valor_banco"], row["saldo_banco"], row["pct_banco"],
                row["valor_recalc"], row["saldo_recalc"], row["pct_recalc"],
                row["diferenca_linha"],
            ], formatos_op)

        lin += 1
        _escrever_total(ws_op, lin, [
            "SALDO FINAL", "",
            op["saldo_banco_final"], op["saldo_banco_final"], "",
            op["saldo_recalc_final"], op["saldo_recalc_final"], "",
            op["diferenca"],
        ], [None, None, FMT_MOEDA, FMT_MOEDA, None, FMT_MOEDA, FMT_MOEDA, None, FMT_MOEDA])

        _auto_width(ws_op)

    # Avisos
    for aviso in resultado.get("avisos", []):
        ws_res.cell(row=lin + 2, column=1,
                    value=f"⚠ {aviso}").font = FONTE_AVISO


def _gerar_m6a(wb: openpyxl.Workbook, resultado: dict, dados: dict):
    """
    M6a — Auditoria de Conformidade.
    Gera dois templates em branco para o perito preencher com os dados do banco:
      ANEXO 01 — Taxa Média de Juros BACEN
      ANEXO 02 — Demonstrativo de Conta Vinculada (colar do banco)
    """
    req  = dados.get("requerente_nome", "")
    reqd = dados.get("requerido_nome", "")

    # ── ANEXO 01: Taxa BACEN ──────────────────────────────────────────────────
    ws1 = wb.active
    ws1.title = "ANEXO 01 - BACEN"
    lin = _header_ipcms(ws1, req, reqd, "TAXA MÉDIA DE JUROS - BACEN")

    ws1.cell(row=lin, column=1,
             value="Preencher com resultado da consulta ao BACEN (SGS - Sistema Gerenciador de Séries Temporais)."
             ).font = FONTE_AVISO
    lin += 1
    ws1.cell(row=lin, column=1,
             value=f"Contrato: {resultado.get('tipo_contrato') or ''} nº {resultado.get('numero_contrato') or ''}  |  "
                   f"Emissão: {resultado.get('data_emissao') or ''}  |  "
                   f"Taxa contratada: {dados.get('juros_remuneratorios') or 'ver contrato'}"
             ).font = FONTE_DADOS
    lin += 2

    colunas_bacen = ["Data (mês/AAAA)", "Série BACEN", "Taxa (% a.a.)"]
    lin = _escrever_linha_col(ws1, lin, colunas_bacen)
    for _ in range(20):
        lin = _escrever_dados(ws1, lin, ["", "", ""])

    _auto_width(ws1)

    # ── ANEXO 02: Demonstrativo de Conta Vinculada ────────────────────────────
    ws2 = wb.create_sheet("ANEXO 02 - DEMONSTRATIVO")
    lin2 = _header_ipcms(ws2, req, reqd, "DEMONSTRATIVO DE CONTA VINCULADA")

    ws2.cell(row=lin2, column=1,
             value="Colar aqui a planilha de evolução financeira fornecida pelo banco (Demonstrativo de Conta Vinculada)."
             ).font = FONTE_AVISO
    lin2 += 1
    ws2.cell(row=lin2, column=1,
             value=f"Saldo devedor banco: {resultado.get('saldo_devedor') or ''}  |  "
                   f"Data base: {resultado.get('data_saldo') or ''}"
             ).font = FONTE_DADOS
    lin2 += 2

    colunas_dem = ["Data", "Histórico", "Débito/Crédito (R$)", "Saldo (R$)", "Taxa Aplicada (%)"]
    formatos_dem = [FMT_DATA, None, FMT_MOEDA, FMT_MOEDA, FMT_PCT]
    lin2 = _escrever_linha_col(ws2, lin2, colunas_dem)
    for _ in range(50):
        lin2 = _escrever_dados(ws2, lin2, ["", "", "", "", ""], formatos_dem)

    _auto_width(ws2)

    # ── Aba de Avisos do calculador ───────────────────────────────────────────
    avisos = resultado.get("avisos", [])
    if avisos:
        ws3 = wb.create_sheet("AVISOS")
        for i, aviso in enumerate(avisos, start=1):
            c = ws3.cell(row=i, column=1, value=aviso)
            c.font = FONTE_AVISO
            c.fill = FILL_AVISO


def _gerar_m6(wb: openpyxl.Workbook, resultado: dict, dados: dict):
    ws = wb.active
    ws.title = "ANEXO 01"
    req  = dados.get("requerente_nome", "")
    reqd = dados.get("requerido_nome", "")
    lin  = _header_ipcms(ws, req, reqd,
                          "PLANILHA DE EVOLUÇÃO DO SALDO DEVEDOR")

    ws.cell(row=lin, column=1,
            value=f"Valor Financiado: R$ {resultado['valor_financiado']:,.2f}  |  "
                  f"Taxa banco: {resultado['taxa_banco']*100:.4f}% a.m.  |  "
                  f"Taxa determinada: {resultado['taxa_determinada']*100:.4f}% a.m.  |  "
                  f"Parcelas: {resultado['num_parcelas']}").font = FONTE_DADOS
    lin += 2

    colunas = [
        "Nº", "Parcela\nContratual", "Vencimento", "Data\nPagamento",
        "Dias\nAtraso", "Parcela\nRecalculada", "Mora", "Valor\nDevido",
        "Valor\nPago", "Diferença", "Saldo\nBanco", "Saldo\nDeterminado",
    ]
    formatos = [
        None, FMT_MOEDA, FMT_DATA, FMT_DATA,
        None, FMT_MOEDA, FMT_MOEDA, FMT_MOEDA,
        FMT_MOEDA, FMT_MOEDA, FMT_MOEDA, FMT_MOEDA,
    ]
    lin = _escrever_linha_col(ws, lin, colunas)

    for row in resultado.get("linhas", []):
        lin = _escrever_dados(ws, lin, [
            row["num_parcela"],
            row["pmt_banco"],
            row["vencimento"],
            row["data_pagamento"],
            row["dias_atraso"],
            row["pmt_det"],
            row["mora_det"],
            row["parcela_devida_det"],
            row["valor_pago"],
            row["diferenca"],
            row["saldo_banco"],
            row["saldo_det"],
        ], formatos)

    lin += 1
    _escrever_total(ws, lin, [
        "TOTAL", resultado["total_banco"], "", "",
        "", resultado["total_determinado"], "", "", "", resultado["diferenca_total"], "", "",
    ], [None, FMT_MOEDA, None, None, None, FMT_MOEDA, None, None, None, FMT_MOEDA, None, None])

    _auto_width(ws)


def _gerar_m8(wb: openpyxl.Workbook, resultado: dict, dados: dict):
    """Gera uma aba por categoria de lançamento."""
    req  = dados.get("requerente_nome", "")
    reqd = dados.get("requerido_nome", "")
    categorias = resultado.get("categorias", {})

    if not categorias:
        ws = wb.active
        ws.title = "ANEXO 01"
        lin = _header_ipcms(ws, req, reqd, "LANÇAMENTOS DE DÉBITOS PLEITEADOS")
        ws.cell(row=lin, column=1,
                value="⚠ Nenhum lançamento extraído automaticamente. "
                      "Preencha os dados manualmente conforme extratos nos autos.").font = FONTE_AVISO
        return

    primeiro = True
    for idx, (cat_key, cat) in enumerate(categorias.items(), start=1):
        if primeiro:
            ws = wb.active
            ws.title = f"ANEXO {idx:02d}"
            primeiro = False
        else:
            ws = wb.create_sheet(f"ANEXO {idx:02d}")

        lin = _header_ipcms(ws, req, reqd,
                              f"LANÇAMENTOS DE DÉBITOS PLEITEADOS — {cat['descricao'].upper()}")

        colunas = ["Data", "Histórico", "Documento", "Débito (R$)", "Crédito (R$)"]
        formatos = [FMT_DATA, None, None, FMT_MOEDA, FMT_MOEDA]
        lin = _escrever_linha_col(ws, lin, colunas)

        for item in cat.get("itens", []):
            lin = _escrever_dados(ws, lin, [
                item["data"], item["historico"], item["documento"],
                item["debito"] or None, item["credito"] or None,
            ], formatos)

        lin += 1
        _escrever_total(ws, lin, [
            f"TOTAL — {cat['descricao']}", "", "",
            cat["total_debitos"], cat["total_creditos"],
        ], [None, None, None, FMT_MOEDA, FMT_MOEDA])

        _auto_width(ws)

    # Aba RESUMO geral
    ws_res = wb.create_sheet("RESUMO")
    lin = _header_ipcms(ws_res, req, reqd, "RESUMO GERAL DOS LANÇAMENTOS")
    colunas_res = ["Categoria", "Qtd", "Total Débitos (R$)", "Total Créditos (R$)"]
    lin = _escrever_linha_col(ws_res, lin, colunas_res)
    for cat_key, cat in categorias.items():
        lin = _escrever_dados(ws_res, lin, [
            cat["descricao"], cat["qtd"], cat["total_debitos"], cat["total_creditos"],
        ], [None, None, FMT_MOEDA, FMT_MOEDA])
    lin += 1
    _escrever_total(ws_res, lin, [
        "TOTAL GERAL",
        sum(c["qtd"] for c in categorias.values()),
        resultado["total_debitos"],
        resultado["total_creditos"],
    ], [None, None, FMT_MOEDA, FMT_MOEDA])
    _auto_width(ws_res)


# ─────────────────────────────────────────────────────────────────────────────
# Função principal
# ─────────────────────────────────────────────────────────────────────────────

def _gerar_m2(wb, resultado: dict, dados: dict):
    """Planilha PASEP — colunas para o perito preencher competencia a competencia."""
    ws = wb.active
    ws.title = "PASEP"

    requerente = dados.get("requerente_nome", "")
    requerido  = dados.get("requerido_nome", "")
    params     = resultado.get("parametros", {})

    linha = _header_ipcms(ws, requerente, requerido, "APURACAO PASEP — DIFERENCA DE RENDIMENTOS")

    # Parametros
    ws.cell(row=linha, column=1, value="CONTA PASEP:").font = FONTE_CABECALHO
    ws.cell(row=linha, column=2, value=params.get("numero_conta") or "")
    linha += 1
    ws.cell(row=linha, column=1, value="PERIODO:").font = FONTE_CABECALHO
    ws.cell(row=linha, column=2,
            value=f"{params.get('data_inicial','')} a {params.get('data_final','')}")
    linha += 1
    ws.cell(row=linha, column=1, value="JUROS MINIMOS:").font = FONTE_CABECALHO
    ws.cell(row=linha, column=2, value=params.get("juros_minimos", "3% a.a."))
    linha += 1
    ws.cell(row=linha, column=1, value="INDICES DEVIDOS:").font = FONTE_CABECALHO
    ws.cell(row=linha, column=2, value=params.get("indices_devidos") or "Conforme decisao judicial")
    linha += 2

    # Cabecalho da tabela
    cabecalhos = [
        "COMPETENCIA", "SALDO ANTERIOR (R$)", "REND. BANCO (R$)",
        "REND. DEVIDO (R$)", "DIFERENCA (R$)", "JUROS 3% a.a.",
        "RLA", "SALDO CORRETO (R$)", "OBS"
    ]
    for col, cab in enumerate(cabecalhos, 1):
        c = ws.cell(row=linha, column=col, value=cab)
        c.font = FONTE_CABECALHO
        c.fill = FILL_COL
        c.alignment = Alignment(horizontal="center", wrap_text=True)
        c.border = BORDA_FINA
    ws.row_dimensions[linha].height = 30
    linha += 1

    # Linhas de competencias
    for comp in resultado.get("planilha", []):
        ws.cell(row=linha, column=1, value=comp.get("competencia", "")).font = FONTE_DADOS
        for col in range(2, 10):
            c = ws.cell(row=linha, column=col, value="")
            c.font = FONTE_DADOS
            c.border = BORDA_FINA
        ws.cell(row=linha, column=6,
                value=comp.get("juros_3pct", "")).font = FONTE_DADOS
        linha += 1

    # Totais
    ws.cell(row=linha, column=1, value="TOTAL").font = FONTE_TOTAL
    for col in [2, 3, 4, 5, 8]:
        c = ws.cell(row=linha, column=col, value="")
        c.font = FONTE_TOTAL
        c.fill = FILL_TOTAL
        c.border = BORDA_FINA

    # Larguras
    larguras = [14, 18, 18, 18, 18, 14, 14, 18, 20]
    for i, larg in enumerate(larguras, 1):
        ws.column_dimensions[get_column_letter(i)].width = larg

    # Avisos
    linha += 2
    for aviso in resultado.get("avisos", []):
        c = ws.cell(row=linha, column=1, value=f"AVISO: {aviso}")
        c.font = FONTE_AVISO
        c.fill = FILL_AVISO
        ws.merge_cells(start_row=linha, start_column=1, end_row=linha, end_column=9)
        linha += 1


def _gerar_m5(wb: openpyxl.Workbook, resultado: dict, dados: dict):
    """
    M5 — Securitizacao PESA/RECOOP.
    Gera 3 abas:
      ANEXO 01 — Parcelas cobradas pelo banco (perito preenche)
      ANEXO 02 — Parcelas devidas conforme PESA/RECOOP (perito preenche)
      ANEXO 03 — Diferenca apurada (calculado)
    """
    req  = dados.get("requerente_nome", "")
    reqd = dados.get("requerido_nome", "")
    params = resultado.get("parametros", {})

    titulo_programa = params.get("programa", "PESA/RECOOP")
    contrato = params.get("numero_contrato") or ""
    banco    = params.get("banco_agente") or reqd

    cabecalho_info = (
        f"Programa: {titulo_programa}  |  "
        f"Contrato: {contrato}  |  "
        f"Banco: {banco}  |  "
        f"Valor securitizado: R$ {params.get('valor_securitizado') or '---'}  |  "
        f"Parcelas: {params.get('num_parcelas') or '---'}  |  "
        f"Indice {titulo_programa}: {params.get('indice_pesa') or '---'}  |  "
        f"Taxa max.: {params.get('taxa_juros_maxima_pesa') or '3% a.a.'}"
    )

    planilha = resultado.get("planilha", [])

    # ── ANEXO 01: Parcelas cobradas pelo banco ────────────────────────────────
    ws1 = wb.active
    ws1.title = "ANEXO 01 - BANCO"
    lin = _header_ipcms(ws1, req, reqd,
                         f"PARCELAS COBRADAS PELO BANCO — {titulo_programa}")
    ws1.cell(row=lin, column=1, value=cabecalho_info).font = FONTE_DADOS
    lin += 2

    colunas_banco = [
        "Parc.", "Vencimento",
        "Indice Banco", "Fator Banco",
        "Juros (R$)", "Amort. (R$)", "Seguro/IOF (R$)",
        "Total Cobrado (R$)", "Saldo Banco (R$)", "OBS"
    ]
    formatos_banco = [
        None, FMT_DATA,
        None, FMT_PCT,
        FMT_MOEDA, FMT_MOEDA, FMT_MOEDA,
        FMT_MOEDA, FMT_MOEDA, None
    ]
    lin = _escrever_linha_col(ws1, lin, colunas_banco)
    for row in planilha:
        lin = _escrever_dados(ws1, lin, [
            row["parcela"], row["vencimento"],
            row.get("indice_banco", ""), "",
            "", "", "",
            row.get("valor_cobrado_banco", ""), "", "",
        ], formatos_banco)
    lin += 1
    _escrever_total(ws1, lin, ["TOTAL", "", "", "", "", "", "", "", "", ""],
                   [None] * len(colunas_banco))
    _auto_width(ws1)

    # ── ANEXO 02: Parcelas devidas conforme PESA/RECOOP ────────────────────────
    ws2 = wb.create_sheet(f"ANEXO 02 - {titulo_programa}")
    lin2 = _header_ipcms(ws2, req, reqd,
                          f"PARCELAS DEVIDAS CONFORME {titulo_programa} — Lei 9.138/95")
    ws2.cell(row=lin2, column=1, value=cabecalho_info).font = FONTE_DADOS
    lin2 += 2

    colunas_pesa = [
        "Parc.", "Vencimento",
        f"Indice {titulo_programa}", "Fator Correcao",
        "Saldo Anterior (R$)", "Correcao (R$)",
        f"Juros {params.get('taxa_juros_maxima_pesa', '3% a.a.')} (R$)",
        "Parcela Devida (R$)", "Saldo Correto (R$)", "OBS"
    ]
    formatos_pesa = [
        None, FMT_DATA,
        None, FMT_PCT,
        FMT_MOEDA, FMT_MOEDA,
        FMT_MOEDA,
        FMT_MOEDA, FMT_MOEDA, None
    ]
    lin2 = _escrever_linha_col(ws2, lin2, colunas_pesa)
    for row in planilha:
        lin2 = _escrever_dados(ws2, lin2, [
            row["parcela"], row["vencimento"],
            row.get("indice_pesa", ""), row.get("fator_correcao_pesa", ""),
            "", "",
            row.get("juros_3pct_aa", ""),
            row.get("valor_devido_pesa", ""), "", "",
        ], formatos_pesa)
    lin2 += 1
    _escrever_total(ws2, lin2, ["TOTAL", "", "", "", "", "", "", "", "", ""],
                   [None] * len(colunas_pesa))
    _auto_width(ws2)

    # ── ANEXO 03: Diferenca apurada ────────────────────────────────────────────
    ws3 = wb.create_sheet("ANEXO 03 - DIFERENCA")
    lin3 = _header_ipcms(ws3, req, reqd,
                          "DIFERENCA APURADA — COBRADO vs. DEVIDO")
    ws3.cell(row=lin3, column=1, value=cabecalho_info).font = FONTE_DADOS
    lin3 += 2

    colunas_dif = [
        "Parc.", "Vencimento",
        "Total Cobrado (R$)\n[ANEXO 01]",
        "Parcela Devida (R$)\n[ANEXO 02]",
        "Diferenca (R$)",
        "Diferenca Acum. (R$)"
    ]
    formatos_dif = [None, FMT_DATA, FMT_MOEDA, FMT_MOEDA, FMT_MOEDA, FMT_MOEDA]
    lin3 = _escrever_linha_col(ws3, lin3, colunas_dif)
    for row in planilha:
        lin3 = _escrever_dados(ws3, lin3, [
            row["parcela"], row["vencimento"],
            row.get("valor_cobrado_banco", ""),
            row.get("valor_devido_pesa", ""),
            row.get("diferenca", ""), "",
        ], formatos_dif)
    lin3 += 1
    _escrever_total(ws3, lin3,
                   ["TOTAL GERAL", "", "", "", "", ""],
                   [None] * len(colunas_dif))
    _auto_width(ws3)

    # ── Avisos ─────────────────────────────────────────────────────────────────
    avisos = resultado.get("avisos", [])
    if avisos:
        ws4 = wb.create_sheet("AVISOS")
        lin4 = _header_ipcms(ws4, req, reqd, "AVISOS — REVISAO OBRIGATORIA")
        for aviso in avisos:
            c = ws4.cell(row=lin4, column=1, value=f"AVISO: {aviso}")
            c.font = FONTE_AVISO
            c.fill = FILL_AVISO
            ws4.merge_cells(start_row=lin4, start_column=1,
                            end_row=lin4, end_column=6)
            lin4 += 1
        _auto_width(ws4)


def gerar_excel(
    resultado: dict,
    dados: dict,
    pasta_processo: str,
    nome_laudo: str | None = None,
) -> str:
    """
    Gera o arquivo Excel de cálculos.

    Args:
        resultado:      dict retornado pelo calculador (m1, m3, m6 ou m8)
        dados:          dict do extrator (identificação do processo)
        pasta_processo: pasta de destino
        nome_laudo:     nome base (ex: 'L2019-277-33') — default: pasta

    Returns:
        Caminho do .xlsx gerado
    """
    modelo = resultado.get("modelo", "M1")

    wb = openpyxl.Workbook()

    if modelo == "M1":
        _gerar_m1(wb, resultado, dados)
    elif modelo == "M2":
        _gerar_m2(wb, resultado, dados)
    elif modelo in ("M3", "M4"):
        _gerar_m3(wb, resultado, dados)
    elif modelo == "M5":
        _gerar_m5(wb, resultado, dados)
    elif modelo == "M6a":
        _gerar_m6a(wb, resultado, dados)
    elif modelo in ("M6", "M6b", "M6c"):
        _gerar_m6(wb, resultado, dados)
    elif modelo == "M8":
        _gerar_m8(wb, resultado, dados)
    else:
        ws = wb.active
        ws.title = "CÁLCULOS"
        ws.cell(row=1, column=1,
                value=f"Planilha para modelo {modelo} — preencher manualmente.")

    # Nome do arquivo
    if not nome_laudo:
        nome_laudo = os.path.basename(pasta_processo)
    nome_arquivo = f"{nome_laudo} - ANEXOS.xlsx"
    caminho = os.path.join(pasta_processo, nome_arquivo)

    wb.save(caminho)
    return caminho
