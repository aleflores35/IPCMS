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
    elif modelo in ("M3", "M4"):
        _gerar_m3(wb, resultado, dados)
    elif modelo in ("M6", "M6a", "M6b", "M6c"):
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
