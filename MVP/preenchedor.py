"""
preenchedor.py — Preenche os {{CAMPOS}} do template Word com os dados extraídos.

Campos que Claude preenche automaticamente: metadados do processo, decisão, partes, parâmetros.
Campos de cálculo (SALDO_BASE, TOTAL_APURADO, etc.): ficam como {{CAMPO}} para o perito revisar.
"""

import os
import re
from datetime import date
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


MESES_PT = [
    "", "janeiro", "fevereiro", "marco", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"
]


def _data_por_extenso(d: date = None) -> str:
    d = d or date.today()
    return f"Campo Grande (MS), {d.day} de {MESES_PT[d.month]} de {d.year}"


def _extrair_codigo_laudo(pasta: str) -> str:
    """
    Extrai o código L[ano].[número] do nome da pasta.
    Ex: 'L2024.151' -> 'L2024.151/33'
    """
    nome = os.path.basename(os.path.abspath(pasta))
    match = re.search(r"(L\d{4}[.\-]\d+)", nome, re.IGNORECASE)
    if match:
        codigo = match.group(1).replace("-", ".").upper()
        return f"{codigo}/33"
    return "L____.___/33"


def _extrair_num(pasta: str) -> str:
    """Extrai o número sequencial do laudo. Ex: 'L2024.151' -> '151'"""
    nome = os.path.basename(os.path.abspath(pasta))
    match = re.search(r"L\d{4}[.\-](\d+)", nome, re.IGNORECASE)
    return match.group(1) if match else "___"


def _extrair_ano(pasta: str) -> str:
    """Extrai o ano do laudo. Ex: 'L2024.151' -> '2024'"""
    nome = os.path.basename(os.path.abspath(pasta))
    match = re.search(r"L(\d{4})[.\-]\d+", nome, re.IGNORECASE)
    return match.group(1) if match else str(date.today().year)


# Mapeamento: placeholder_no_template -> campo_nos_dados (ou None para gerado)
# Campos de cálculo NÃO estão aqui — permanecem como {{CAMPO}} para revisão manual
MAPA_CAMPOS = {
    # Identificação
    "NUMERO_CNJ":                "numero_processo",
    "TIPO_ACAO":                 "tipo_acao",
    "VARA_COMARCA":              "vara_comarca",
    "FLS_DECISAO":               "fls_decisao",
    "FLS_NOMEACAO":              "fls_nomeacao",

    # Juiz
    "JUIZ_NOME":                 "juiz_nome",
    "QUALIFICACAO_JUIZ":         "juiz_qualificacao",

    # Partes
    "REQUERENTE_NOME":           "requerente_nome",
    "REQUERIDO_NOME":            "requerido_nome",

    # Nomeação
    "DIA_NOMEACAO":              "dia_nomeacao",
    "MES_NOMEACAO":              "mes_nomeacao",
    "ANO_NOMEACAO":              "ano_nomeacao",
    "DIA_NOMEACAO_EXTENSO":      "dia_nomeacao_extenso",

    # Objeto e decisão
    "OBJETO_PERICIA":            "objeto_pericia",
    "OBJETO_PERICIA_DETALHADO":  "objeto_pericia_detalhado",
    "DECISAO_JUDICIAL_TEXTO":    "decisao_judicial_texto",

    # Produto
    "NUMERO_CONTA":              "numero_conta",
    "AGENCIA_BANCO":             "agencia_banco",
    "TITULAR_CONTA":             "titular_conta",
    "MES_REFERENCIA":            "mes_referencia",

    # Parâmetros
    "INDICE_CORRETO":            "indice_correto",
    "INDICE_APLICADO":           "indice_aplicado",
    "JUROS_REMUNERATORIOS":      "juros_remuneratorios",
    "JUROS_MORATORIOS":          "juros_moratorios",
    "DATA_BASE":                 "data_base",
    "DATA_CITACAO":              "data_citacao",

    # Quesitos
    "TEXTO_QUESITOS":            "texto_quesitos",

    # Gerados automaticamente
    "DATA_LAUDO":                None,
    "CODIGO_LAUDO":              None,
    "NUM":                       None,
    "ANO":                       None,
    "CIDADE":                    None,

    # Alias comuns encontrados nos templates
    "NUMERO_PROCESSO":           "numero_processo",
    "NOME_JUIZ":                 "juiz_nome",
    "DATA_JUDICIAL":             "decisao_judicial_texto",
    "QUESITOS":                  "texto_quesitos",
    "OBJETO":                    "objeto_pericia",

    # Resultados de cálculo — injetados pelo pipeline após executar o calculador
    "SALDO_BASE":                "calc_saldo_base",
    "SALDO_INDICE_CORRETO":      "calc_saldo_indice_correto",
    "SALDO_INDICE_APLICADO":     "calc_saldo_indice_aplicado",
    "DIFERENCA_BRUTA":           "calc_diferenca_bruta",
    "CORRECAO_INPC":             "calc_correcao_inpc",
    "TOTAL_APURADO":             "calc_total_apurado",
    "TOTAL_APURADO_EXTENSO":     "calc_total_apurado_extenso",
    "DIFERENCA_APURADA":         "calc_diferenca_apurada",
    # M3 / cédula rural
    "VALOR_CEDULA":              "calc_valor_cedula",
    "SALDO_BTNF":                "calc_saldo_btnf",
    "SALDO_IPC":                 "calc_saldo_ipc",
    "EXCESSO_BRUTO":             "calc_excesso_bruto",
    "EXCESSO_LIQUIDO":           "calc_excesso_liquido",

    # M6a — Contrato Bancário / Auditoria de Conformidade
    "NUMERO_CONTRATO":           "numero_contrato",
    "TIPO_CONTRATO":             "tipo_contrato",
    "DATA_EMISSAO_CONTRATO":     "data_emissao_contrato",
    "LIMITE_CREDITO":            "limite_credito",
    "CAPITALIZACAO":             "capitalizacao",
    "COMISSAO_PERMANENCIA":      "comissao_permanencia",
    "MULTA_CONTRATUAL":          "multa_contratual",
    "MES_CONTRATACAO":           "mes_contratacao",
    "TAXA_MERCADO_BACEN":        "taxa_mercado_bacen",
    "DOCUMENTO_SALDO":           "documento_saldo",
    "SALDO_DEVEDOR":             "saldo_devedor",
    "DATA_SALDO":                "data_saldo",
    "ANALISE_SALDO_DEVEDOR":     "analise_saldo_devedor",
    "CONCLUSAO_TEXTO":           "conclusao_texto",
    "QUESITOS_REQUERENTE":       "quesitos_requerente",
    "NUM_FOLHAS":                "num_folhas",
    "NUM_FOLHAS_EXTENSO":        "num_folhas_extenso",
    "NUM_ANEXOS":                "num_anexos",

    # M2 — PASEP
    "NUMERO_CONTA_PASEP":        "pasep_numero_conta",
    "N_COMPETENCIAS":            None,  # calculado dinamicamente em _valor_campo

    # M3 / M4 — Cédula Rural
    "CONCLUSAO_GERAL":           "conclusao_texto",
    "TEXTO_CONCLUSAO_ESPECIFICO":"conclusao_texto",

    # M5 — Securitização PESA/RECOOP
    "DATA_SECURITIZACAO":        "data_inicio_contrato",
    "INDICE_PESA":               "indice_correto",
    "NUM_PARCELAS_PESA":         "num_parcelas",
    "VALOR_SECURITIZADO":        "valor_financiado",

    # M8 — Exigir Contas
    "DATA_INICIO":               "data_base",
    "DATA_FIM":                  "data_saldo",
}


def _valor_campo(placeholder: str, dados: dict, pasta: str) -> str | None:
    """
    Resolve o valor de um placeholder.
    Retorna None se o campo for de cálculo (deve permanecer {{CAMPO}}).
    """
    # Campos gerados
    if placeholder == "DATA_LAUDO":
        return _data_por_extenso()
    if placeholder == "CODIGO_LAUDO":
        return _extrair_codigo_laudo(pasta)
    if placeholder == "NUM":
        return _extrair_num(pasta)
    if placeholder == "ANO":
        return _extrair_ano(pasta)
    if placeholder == "CIDADE":
        return "Campo Grande"

    # N_COMPETENCIAS — calcula meses entre data_inicial e data_final do PASEP
    if placeholder == "N_COMPETENCIAS":
        try:
            import re as _re
            from dateutil.relativedelta import relativedelta
            from dateutil.parser import parse as _parse
            d_ini = dados.get("pasep_data_inicial") or ""
            d_fim = dados.get("pasep_data_final") or ""
            if d_ini and d_fim:
                ini = _parse(d_ini, dayfirst=True, default=__import__('datetime').datetime(2000, 1, 1))
                fim = _parse(d_fim, dayfirst=True, default=__import__('datetime').datetime(2000, 1, 1))
                delta = relativedelta(fim, ini)
                meses = delta.years * 12 + delta.months + 1
                return str(meses)
        except Exception:
            pass
        return None

    # Campos mapeados
    campo = MAPA_CAMPOS.get(placeholder)
    if campo is None:
        # Não está no mapa — é campo de cálculo, não substituir
        return None

    valor = dados.get(campo)
    if valor is None:
        return f"[{placeholder}]"  # marca visível para revisão
    if isinstance(valor, list):
        return "\n".join(str(v) for v in valor)
    if isinstance(valor, bool):
        return "Sim" if valor else "Nao"
    return str(valor).strip()


def _substituir_em_runs(paragrafo, substituicoes: dict[str, str]):
    """
    Substitui {{CAMPO}} nos runs de um parágrafo.
    Lida com campos fragmentados em múltiplos runs.
    """
    texto_completo = "".join(r.text for r in paragrafo.runs)
    original = texto_completo

    for placeholder, valor in substituicoes.items():
        marcador = "{{" + placeholder + "}}"
        if marcador in texto_completo:
            texto_completo = texto_completo.replace(marcador, valor)

    if texto_completo != original and paragrafo.runs:
        paragrafo.runs[0].text = texto_completo
        for run in paragrafo.runs[1:]:
            run.text = ""


def _substituir_em_tabelas(doc: Document, substituicoes: dict[str, str]):
    for tabela in doc.tables:
        for linha in tabela.rows:
            for celula in linha.cells:
                for paragrafo in celula.paragraphs:
                    _substituir_em_runs(paragrafo, substituicoes)


def preencher_template(template_path: str, dados: dict, pasta: str, saida_path: str):
    """
    Abre o template .docx, substitui os {{CAMPOS}} que Claude pode preencher,
    e salva o laudo com os campos de cálculo ainda marcados para revisão.

    Args:
        template_path: caminho do template .docx
        dados: dict com dados extraídos
        pasta: pasta do processo (para extrair código do laudo)
        saida_path: caminho do .docx de saída
    """
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template nao encontrado: {template_path}")

    # Descobre todos os placeholders no template
    doc_temp = Document(template_path)
    todos_placeholders = set()

    def coletar(texto):
        todos_placeholders.update(re.findall(r"\{\{([^}]+)\}\}", texto))

    for p in doc_temp.paragraphs:
        coletar(p.text)
    for tabela in doc_temp.tables:
        for linha in tabela.rows:
            for celula in linha.cells:
                for p in celula.paragraphs:
                    coletar(p.text)

    # Monta substituições apenas para campos conhecidos (não de cálculo)
    substituicoes = {}
    campos_calculo = []  # permanece {{CAMPO}}

    for placeholder in todos_placeholders:
        valor = _valor_campo(placeholder, dados, pasta)
        if valor is not None:
            substituicoes[placeholder] = valor
        else:
            campos_calculo.append(placeholder)

    print(f"  Abrindo template: {os.path.basename(template_path)}")
    print(f"  Campos para preencher: {len(substituicoes)}")
    if campos_calculo:
        print(f"  Campos de calculo (perito preenche): {', '.join(sorted(campos_calculo))}")

    doc = Document(template_path)

    for paragrafo in doc.paragraphs:
        _substituir_em_runs(paragrafo, substituicoes)
    _substituir_em_tabelas(doc, substituicoes)
    for secao in doc.sections:
        for p in secao.header.paragraphs:
            _substituir_em_runs(p, substituicoes)
        for p in secao.footer.paragraphs:
            _substituir_em_runs(p, substituicoes)

    os.makedirs(os.path.dirname(os.path.abspath(saida_path)), exist_ok=True)
    doc.save(saida_path)
    print(f"  OK Laudo salvo: {saida_path}")

    # Verifica campos não preenchidos (de dados — não os de cálculo)
    _verificar_campos_faltantes_dados(saida_path, set(campos_calculo))


def _verificar_campos_faltantes_dados(caminho: str, campos_calculo: set):
    """Verifica se sobrou algum campo de DADOS (não de cálculo) não preenchido."""
    doc = Document(caminho)
    faltantes = set()

    def checar(texto):
        for m in re.findall(r"\{\{([^}]+)\}\}", texto):
            if m not in campos_calculo:
                faltantes.add(m)

    for p in doc.paragraphs:
        checar(p.text)
    for tabela in doc.tables:
        for linha in tabela.rows:
            for celula in linha.cells:
                for p in celula.paragraphs:
                    checar(p.text)

    if faltantes:
        print(f"  AVISO dados nao encontrados: {', '.join(sorted(faltantes))}")


# ─────────────────────────────────────────────────────────────────────────────
# Memória de cálculo embutida no Word
# ─────────────────────────────────────────────────────────────────────────────

def _num_por_extenso(valor: float) -> str:
    """Converte valor numérico para texto simples. Ex: 2187.82 -> 'dois mil, cento e oitenta e sete reais e oitenta e dois centavos'"""
    # Implementação simplificada suficiente para laudos
    reais = int(valor)
    centavos = round((valor - reais) * 100)
    partes = []
    if reais > 0:
        partes.append(f"{reais:,}".replace(",", ".") + " reais")
    if centavos > 0:
        partes.append(f"{centavos:02d} centavos")
    return " e ".join(partes) if partes else "zero reais"


def injetar_resultados_calculo(dados: dict, resultado: dict):
    """
    Injeta os valores calculados em dados['calc_*'] para que o preenchedor
    substitua automaticamente os campos de cálculo no template Word.

    Deve ser chamado ANTES de preencher_template().
    """
    modelo = resultado.get("modelo", "")

    if modelo == "M1":
        sb   = resultado.get("saldo_base", 0)
        pb   = resultado.get("pct_banco", 0)
        pc   = resultado.get("pct_correto", 0)
        jr   = resultado.get("juros_remuneratorios", 0.005)
        db   = resultado.get("diferenca_base", 0)
        tc   = resultado.get("total_corrigido", 0)
        tf   = resultado.get("total_final", 0)

        saldo_aplicado = sb * (1 + pb) * (1 + jr)
        saldo_correto  = sb * (1 + pc) * (1 + jr)

        dados["calc_saldo_base"]            = f"R$ {sb:,.2f}"
        dados["calc_saldo_indice_aplicado"] = f"R$ {saldo_aplicado:,.2f}"
        dados["calc_saldo_indice_correto"]  = f"R$ {saldo_correto:,.2f}"
        dados["calc_diferenca_bruta"]       = f"R$ {db:,.2f}"
        dados["calc_correcao_inpc"]         = f"R$ {tc - db:,.2f}"
        dados["calc_total_apurado"]         = f"R$ {tf:,.2f}"
        dados["calc_total_apurado_extenso"] = f"({_num_por_extenso(tf)})"
        dados["calc_diferenca_apurada"]     = f"R$ {db:,.2f}"

    elif modelo in ("M3", "M4"):
        tf  = resultado.get("diferenca_total", 0)
        tb  = resultado.get("total_banco", 0)
        tc2 = resultado.get("total_correto", 0)

        dados["calc_saldo_btnf"]        = f"R$ {tb:,.2f}"
        dados["calc_saldo_ipc"]         = f"R$ {tc2:,.2f}"
        dados["calc_excesso_bruto"]     = f"R$ {tf:,.2f}"
        dados["calc_excesso_liquido"]   = f"R$ {tf:,.2f}"
        dados["calc_total_apurado"]     = f"R$ {tf:,.2f}"
        dados["calc_total_apurado_extenso"] = f"({_num_por_extenso(tf)})"
        dados["calc_diferenca_apurada"] = f"R$ {tf:,.2f}"


def _set_cell_bg(cell, hex_color: str):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def _par(cell, texto: str, bold: bool = False, size: int = 8,
         align=WD_ALIGN_PARAGRAPH.CENTER, color_hex: str = None):
    p = cell.paragraphs[0]
    p.alignment = align
    run = p.add_run(texto)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = "Arial"
    if color_hex:
        r, g, b = int(color_hex[0:2], 16), int(color_hex[2:4], 16), int(color_hex[4:6], 16)
        run.font.color.rgb = RGBColor(r, g, b)


def anexar_memoria_calculo(doc_path: str, resultado: dict):
    """
    Adiciona a memória de cálculo mensal ao final do .docx do laudo.

    Suporta M1 (poupança com dados calculados automaticamente).
    Modelos em modo manual (M2, M5) não têm dados para anexar.
    """
    modo = resultado.get("modo", "")

    # Só anexa para modelos com cálculo automático — modo manual não tem dados
    if modo == "manual":
        return

    planilha = resultado.get("planilha", [])
    if not planilha:
        return

    doc = Document(doc_path)

    # ── Quebra de página antes do anexo ──────────────────────────────────────
    doc.add_page_break()

    # ── Título do anexo ───────────────────────────────────────────────────────
    titulo = doc.add_paragraph()
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_t = titulo.add_run("ANEXO — MEMÓRIA DE CÁLCULO")
    run_t.bold = True
    run_t.font.size = Pt(11)
    run_t.font.name = "Arial"
    run_t.font.color.rgb = RGBColor(0, 51, 102)   # azul IPC-MS

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_s = sub.add_run(
        "ATUALIZAÇÃO DE DIFERENÇA EM CONTA POUPANÇA — INPC + JUROS REMUNERATÓRIOS 0,5% a.m."
    )
    run_s.font.size = Pt(9)
    run_s.font.name = "Arial"
    run_s.italic = True

    # ── Parâmetros ────────────────────────────────────────────────────────────
    p_params = doc.add_paragraph()
    p_params.add_run(
        f"Saldo base: R$ {resultado['saldo_base']:,.2f}  |  "
        f"Índice banco: {resultado['pct_banco']*100:.4f}%  |  "
        f"Índice correto: {resultado['pct_correto']*100:.4f}%  |  "
        f"Diferença apurada: R$ {resultado['diferenca_base']:,.4f}"
    ).font.size = Pt(8)
    p_params.runs[0].font.name = "Arial"

    doc.add_paragraph()   # espaço

    # ── Tabela de cálculo ────────────────────────────────────────────────────
    cabecalhos = [
        "Data", "Saldo Anterior (R$)", "INPC (%)",
        "Correção (R$)", "Juros Rem. (R$)", "Saldo Atualizado (R$)"
    ]
    n_cols = len(cabecalhos)
    table = doc.add_table(rows=1, cols=n_cols)

    # Cabeçalho
    hdr = table.rows[0].cells
    for i, texto in enumerate(cabecalhos):
        _set_cell_bg(hdr[i], "003366")
        _par(hdr[i], texto, bold=True, size=8, color_hex="FFFFFF")

    # Dados mensais
    for row in planilha:
        cells = table.add_row().cells
        d = row["data"]
        data_str = f"{d.month:02d}/{d.year}" if hasattr(d, "month") else str(d)
        _par(cells[0], data_str, size=8)
        _par(cells[1], f"{row['saldo_anterior']:,.4f}", size=8)
        _par(cells[2], f"{row['inpc']*100:.4f}%", size=8)
        _par(cells[3], f"{row['correcao']:,.4f}", size=8)
        _par(cells[4], f"{row['juros_remuneratorios']:,.4f}", size=8)
        _par(cells[5], f"{row['saldo_atualizado']:,.4f}", size=8)

    # Linha de total
    tot = table.add_row().cells
    _set_cell_bg(tot[0], "FFF2CC")
    _par(tot[0], "TOTAL CORRIGIDO", bold=True, size=8,
         align=WD_ALIGN_PARAGRAPH.LEFT)
    for i in range(1, n_cols - 1):
        _set_cell_bg(tot[i], "FFF2CC")
        _par(tot[i], "", size=8)
    _set_cell_bg(tot[n_cols - 1], "FFF2CC")
    _par(tot[n_cols - 1], f"R$ {resultado['total_corrigido']:,.2f}", bold=True, size=8)

    if resultado.get("total_juros_mora"):
        tot2 = table.add_row().cells
        _set_cell_bg(tot2[0], "FFF2CC")
        _par(tot2[0], "JUROS MORATÓRIOS", bold=True, size=8,
             align=WD_ALIGN_PARAGRAPH.LEFT)
        for i in range(1, n_cols - 1):
            _set_cell_bg(tot2[i], "FFF2CC")
            _par(tot2[i], "", size=8)
        _set_cell_bg(tot2[n_cols - 1], "FFF2CC")
        _par(tot2[n_cols - 1], f"R$ {resultado['total_juros_mora']:,.2f}", bold=True, size=8)

        tot3 = table.add_row().cells
        _set_cell_bg(tot3[0], "003366")
        _par(tot3[0], "TOTAL FINAL", bold=True, size=8,
             align=WD_ALIGN_PARAGRAPH.LEFT, color_hex="FFFFFF")
        for i in range(1, n_cols - 1):
            _set_cell_bg(tot3[i], "003366")
            _par(tot3[i], "", size=8)
        _set_cell_bg(tot3[n_cols - 1], "003366")
        _par(tot3[n_cols - 1], f"R$ {resultado['total_final']:,.2f}",
             bold=True, size=8, color_hex="FFFFFF")

    # Larguras aproximadas das colunas (A4 com margens 2,5cm → ~16cm úteis)
    larguras = [Cm(2.0), Cm(3.2), Cm(2.2), Cm(2.8), Cm(2.8), Cm(3.0)]
    for col_idx, larg in enumerate(larguras):
        for row in table.rows:
            row.cells[col_idx].width = larg

    doc.save(doc_path)
    print(f"  OK Memória de cálculo anexada: {os.path.basename(doc_path)}")
