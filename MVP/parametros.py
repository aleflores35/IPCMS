"""
parametros.py — Gerador do Documento de Parâmetros Periciais.

Gera um .docx com a metodologia e parâmetros técnicos identificados,
para ser validado ANTES da geração do laudo e das planilhas.

Serve dois propósitos:
  1. Fase de proposta — mostra ao juízo/cliente o que será feito e como
  2. Seção "Metodologia" dentro do próprio laudo

Uso:
  doc_path = gerar_documento_parametros(dados, modelo, pasta_processo)
"""

import os
from datetime import datetime

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH


# ─────────────────────────────────────────────────────────────────────────────
# Descrições dos modelos para o documento
# ─────────────────────────────────────────────────────────────────────────────
DESCRICAO_MODELO = {
    "M1": {
        "nome": "M1 — Poupança / Plano Verão (1989)",
        "produto": "Caderneta de Poupança",
        "fundamentacao": (
            "Diferença entre o índice aplicado pelo banco (TR/IRP) e o "
            "índice determinado judicialmente (IPC) no mês de janeiro/fevereiro "
            "de 1989, corrigida monetariamente pelo INPC desde a data-base até "
            "a presente data, acrescida de juros remuneratórios."
        ),
    },
    "M2": {
        "nome": "M2 — PASEP / PIS",
        "produto": "Conta PASEP/PIS",
        "fundamentacao": (
            "Revisão dos rendimentos da conta PASEP/PIS, com aplicação dos "
            "expurgos inflacionários reconhecidos judicialmente."
        ),
    },
    "M3": {
        "nome": "M3 — Cédula Rural / Plano Collor",
        "produto": "Cédula de Crédito Rural",
        "fundamentacao": (
            "Demonstrativo comparativo entre os encargos cobrados pelo banco "
            "(correção pelo BTN Fiscal) e os encargos devidos conforme "
            "determinação judicial (correção pelo IPC de março/1990), "
            "com limitação dos juros remuneratórios ao patamar fixado."
        ),
    },
    "M4": {
        "nome": "M4 — Cédula Rural / Revisão de Encargos",
        "produto": "Cédula de Crédito Rural",
        "fundamentacao": (
            "Demonstrativo comparativo entre os encargos efetivamente cobrados "
            "e os encargos devidos conforme parâmetros fixados na decisão judicial, "
            "com recálculo da evolução do saldo devedor."
        ),
    },
    "M5": {
        "nome": "M5 — Cédula Rural / Securitização (PESA/RECOOP)",
        "produto": "Cédula de Crédito Rural — Securitização",
        "fundamentacao": (
            "Revisão dos encargos da dívida rural securitizada pelo "
            "programa PESA ou RECOOP, verificando a conformidade dos "
            "lançamentos com os termos do acordo de renegociação."
        ),
    },
    "M6a": {
        "nome": "M6a — Contrato Bancário / Auditoria de Conformidade",
        "produto": "Contrato Bancário / Financiamento",
        "fundamentacao": (
            "Auditoria de conformidade do contrato bancário, verificando "
            "se os encargos cobrados estão dentro dos limites pactuados "
            "e dos parâmetros regulatórios vigentes."
        ),
    },
    "M6b": {
        "nome": "M6b — Contrato Bancário / Mora Descaracterizada",
        "produto": "Contrato Bancário / Financiamento",
        "fundamentacao": (
            "Recálculo da dívida com reconhecimento de mora descaracterizada: "
            "eliminação das multas/penalidades e recálculo dos juros moratórios "
            "dentro dos limites legais, conforme acórdão."
        ),
    },
    "M6c": {
        "nome": "M6c — Contrato Bancário / Parâmetros Substitutivos",
        "produto": "Contrato Bancário / Financiamento",
        "fundamentacao": (
            "Recálculo do contrato bancário com substituição dos encargos "
            "abusivos pelos parâmetros fixados na decisão judicial "
            "(taxa de mercado, limitação de juros, capitalização simples)."
        ),
    },
    "M8": {
        "nome": "M8 — Ação de Exigir Contas / Prestação de Contas",
        "produto": "Conta Corrente / Financiamentos",
        "fundamentacao": (
            "Tabulação e análise dos lançamentos bancários constantes dos "
            "extratos, segregados por categoria (débitos, créditos, cheques, "
            "empréstimos), para prestação de contas judicial."
        ),
    },
}

CAMPOS_OBRIGATORIOS_POR_MODELO = {
    "M1": [
        ("SALDO_BASE", "Saldo da conta poupança na data-base (jan/1989) — extrair do extrato bancário"),
        ("indice_aplicado", "Índice aplicado pelo banco (ex: 22,36%)"),
        ("indice_correto",  "Índice determinado judicialmente (ex: 42,72%)"),
        ("data_citacao",    "Data da citação do réu — para cálculo dos juros moratórios"),
    ],
    "M2": [
        ("SALDO_BASE",   "Saldo da conta PASEP/PIS na data-base — extrair dos extratos"),
        ("data_citacao", "Data da citação do réu"),
    ],
    "M3": [
        ("VALOR_CEDULA",       "Valor original da cédula rural — extrair do contrato nos autos"),
        ("data_vencimento",    "Data de vencimento da cédula"),
        ("data_citacao",       "Data da citação do réu"),
    ],
    "M4": [
        ("VALOR_CEDULA",    "Valor original da cédula rural"),
        ("data_citacao",    "Data da citação do réu"),
    ],
    "M6": [
        ("VALOR_CONTRATO",  "Valor original do contrato bancário — extrair do contrato"),
        ("data_contrato",   "Data de assinatura do contrato"),
        ("data_citacao",    "Data da citação do réu"),
    ],
    "M6a": [
        ("VALOR_CONTRATO", "Valor original do contrato"),
        ("data_citacao",   "Data da citação"),
    ],
    "M6b": [
        ("VALOR_CONTRATO", "Valor original do contrato"),
        ("data_citacao",   "Data da citação"),
    ],
    "M6c": [
        ("VALOR_CONTRATO", "Valor original do contrato"),
        ("data_citacao",   "Data da citação"),
    ],
    "M8": [
        ("data_extrato_inicio", "Data inicial dos extratos a serem analisados"),
        ("data_extrato_fim",    "Data final dos extratos a serem analisados"),
    ],
}

TECNICAS_POR_MODELO = {
    "M1": [
        "Cálculo da diferença de correção no mês de referência (banco × determinado judicialmente)",
        "Correção monetária pelo INPC desde a data-base até a data do laudo",
        "Acréscimo de juros remuneratórios de 0,50% ao mês sobre o saldo corrigido",
        "Acréscimo de juros moratórios de 1% ao mês simples desde a data da citação",
        "Tabela de índices: INPC/IBGE (fonte: IBGE)",
    ],
    "M3": [
        "Transcrição dos lançamentos do extrato bancário conforme autos",
        "Recálculo coluna a coluna: banco cobrou × deveria cobrar",
        "Índice de correção monetária: IPC/FIPE (conforme decisão judicial)",
        "Limitação dos juros remuneratórios ao patamar fixado na sentença",
        "Apuração do saldo devedor correto ao final do período",
    ],
    "M4": [
        "Transcrição dos lançamentos do extrato bancário conforme autos",
        "Recálculo coluna a coluna: banco cobrou × deveria cobrar",
        "Índice de correção monetária: conforme determinação judicial",
        "Limitação dos juros remuneratórios ao patamar fixado",
        "Apuração do saldo devedor correto ao final do período",
    ],
    "M6a": [
        "Conferência das parcelas pagas versus parcelas contratadas",
        "Verificação dos encargos (juros, IOF, seguros) cobrados",
        "Comparação com os limites pactuados no contrato",
        "Apuração de diferenças a restituir",
    ],
    "M6b": [
        "Recálculo das parcelas sem incidência de multas/penalidades",
        "Aplicação de juros moratórios dentro dos limites legais",
        "Apuração do saldo devedor com mora descaracterizada",
        "Demonstrativo da diferença a ser compensada",
    ],
    "M6c": [
        "Recálculo do contrato com taxa de juros substitutiva fixada",
        "Aplicação de capitalização simples (não composta)",
        "Apuração das diferenças parcela a parcela",
        "Demonstrativo do saldo devedor correto",
    ],
    "M8": [
        "Tabulação dos lançamentos por categoria (cheques, saques, empréstimos, etc.)",
        "Verificação da autenticidade dos lançamentos contra documentos nos autos",
        "Demonstrativo de débitos, créditos e saldo por período",
        "Análise de lançamentos questionados",
    ],
    "M2": [
        "Verificação dos rendimentos creditados na conta PASEP/PIS",
        "Aplicação dos expurgos inflacionários reconhecidos",
        "Correção do saldo pela diferença de rendimento",
    ],
    "M5": [
        "Conferência dos termos do acordo de securitização",
        "Verificação da evolução do saldo devedor renegociado",
        "Apuração de diferenças entre o cobrado e o pactuado no PESA/RECOOP",
    ],
}


# ─────────────────────────────────────────────────────────────────────────────
# Funções auxiliares de formatação
# ─────────────────────────────────────────────────────────────────────────────

def _add_heading(doc: Document, texto: str, nivel: int = 1):
    """Adiciona título formatado."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(texto)
    run.bold = True
    run.font.size = Pt(13 if nivel == 1 else 11)
    run.font.color.rgb = RGBColor(0, 51, 102)   # azul escuro #003366
    p.space_before = Pt(12)
    p.space_after = Pt(4)
    return p


def _add_field(doc: Document, rotulo: str, valor: str | None, negrito_valor: bool = False):
    """Adiciona linha 'RÓTULO: valor'."""
    if not valor:
        return
    p = doc.add_paragraph()
    p.space_before = Pt(2)
    p.space_after = Pt(2)
    run_r = p.add_run(f"{rotulo}: ")
    run_r.bold = True
    run_r.font.size = Pt(11)
    run_v = p.add_run(str(valor))
    run_v.bold = negrito_valor
    run_v.font.size = Pt(11)
    return p


def _add_bullet(doc: Document, texto: str):
    """Adiciona item de lista."""
    p = doc.add_paragraph(style="List Bullet")
    run = p.add_run(texto)
    run.font.size = Pt(11)
    return p


def _add_body(doc: Document, texto: str):
    """Adiciona parágrafo de corpo."""
    p = doc.add_paragraph()
    run = p.add_run(texto)
    run.font.size = Pt(11)
    p.space_before = Pt(2)
    p.space_after = Pt(4)
    return p


def _add_divider(doc: Document):
    """Linha divisória visual."""
    p = doc.add_paragraph("─" * 70)
    run = p.runs[0]
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(180, 180, 180)
    p.space_before = Pt(6)
    p.space_after = Pt(6)


# ─────────────────────────────────────────────────────────────────────────────
# Função principal
# ─────────────────────────────────────────────────────────────────────────────

def gerar_documento_parametros(
    dados: dict,
    modelo: str,
    pasta_processo: str,
    pdfs_analisados: list[str] | None = None,
) -> str:
    """
    Gera o Documento de Parâmetros Periciais em .docx.

    Args:
        dados:            dict retornado pelo extrator.py
        modelo:           código do modelo (ex: "M1", "M3", "M6b")
        pasta_processo:   pasta onde será salvo o arquivo
        pdfs_analisados:  lista de nomes dos PDFs lidos

    Returns:
        Caminho completo do arquivo .docx gerado
    """
    doc = Document()

    # Margens
    for section in doc.sections:
        section.top_margin    = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin   = Cm(2.5)
        section.right_margin  = Cm(2.5)

    info = DESCRICAO_MODELO.get(modelo, {
        "nome": f"Modelo {modelo}",
        "produto": "—",
        "fundamentacao": "—",
    })
    tecnicas = TECNICAS_POR_MODELO.get(modelo, [])

    # ── Título ────────────────────────────────────────────────────────────────
    titulo = doc.add_paragraph()
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_t = titulo.add_run("INSTITUTO DE PERÍCIAS CIENTÍFICAS DE MATO GROSSO DO SUL")
    run_t.bold = True
    run_t.font.size = Pt(13)
    run_t.font.color.rgb = RGBColor(0, 51, 102)

    subtitulo = doc.add_paragraph()
    subtitulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_s = subtitulo.add_run("DIVISÃO DE PERÍCIAS CONTÁBEIS E AUDITORIA")
    run_s.font.size = Pt(11)
    run_s.font.color.rgb = RGBColor(0, 51, 102)

    doc.add_paragraph()

    doc_titulo = doc.add_paragraph()
    doc_titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_dt = doc_titulo.add_run("DOCUMENTO DE PARÂMETROS PERICIAIS")
    run_dt.bold = True
    run_dt.font.size = Pt(14)

    rodape_ia = doc.add_paragraph()
    rodape_ia.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_ia = rodape_ia.add_run(
        "Extracao automatica: Sonnet 4.6 (selecao de paginas) + Opus 4.6 (extracao de dados)"
    )
    run_ia.font.size = Pt(9)
    run_ia.font.color.rgb = RGBColor(120, 120, 120)

    _add_divider(doc)

    # ── 1. Identificação do Processo ──────────────────────────────────────────
    _add_heading(doc, "1. IDENTIFICAÇÃO DO PROCESSO")

    _add_field(doc, "Processo",     dados.get("numero_processo"))
    _add_field(doc, "Ação",         dados.get("tipo_acao"))
    _add_field(doc, "Vara/Comarca", dados.get("vara_comarca"))
    _add_field(doc, "Juiz(a)",      dados.get("juiz_nome"))
    _add_field(doc, "Requerente",   dados.get("requerente_nome"))
    _add_field(doc, "Requerido",    dados.get("requerido_nome"))
    _add_field(doc, "Objeto da Perícia", dados.get("objeto_pericia"))

    # ── 2. Classificação do Caso ──────────────────────────────────────────────
    _add_heading(doc, "2. CLASSIFICAÇÃO DO CASO")

    _add_field(doc, "Modelo de Cálculo", info["nome"], negrito_valor=True)
    _add_field(doc, "Produto Financeiro", info["produto"])
    doc.add_paragraph()
    _add_body(doc, info["fundamentacao"])

    # Sinalizadores relevantes
    flags = []
    if dados.get("mora_descaracterizada") in (True, "true"):
        flags.append("Mora descaracterizada reconhecida pelo acórdão")
    if dados.get("acordao_existe") in (True, "true"):
        flags.append("Há acórdão nos autos")
    if dados.get("acordao_modifica_sentenca") in (True, "true"):
        flags.append("Acórdão modifica os parâmetros da sentença")
    if flags:
        _add_field(doc, "Observações", None)
        for f in flags:
            _add_bullet(doc, f)

    # ── 3. Parâmetros Técnicos ────────────────────────────────────────────────
    _add_heading(doc, "3. PARÂMETROS TÉCNICOS APLICADOS")

    _add_field(doc, "Índice de Correção",           dados.get("indice_correto")      or "Conforme decisão judicial")
    _add_field(doc, "Índice Aplicado pelo Banco",   dados.get("indice_aplicado")     or "—")
    _add_field(doc, "Juros Remuneratórios",         dados.get("juros_remuneratorios") or "0,50% a.m.")
    _add_field(doc, "Juros Moratórios",             dados.get("juros_moratorios")    or "1% a.m. simples desde a citação")
    _add_field(doc, "Capitalização",                dados.get("capitalizacao")       or "Mensal")
    _add_field(doc, "Data-Base",                    dados.get("data_base")           or dados.get("mes_referencia"))
    _add_field(doc, "Data da Citação",              dados.get("data_citacao"))
    _add_field(doc, "Número da Conta/Contrato",     dados.get("numero_conta"))
    _add_field(doc, "Agência/Banco",                dados.get("agencia_banco"))
    _add_field(doc, "Período de Referência",        dados.get("mes_referencia"))

    # ── 4. Metodologia / Técnicas ─────────────────────────────────────────────
    _add_heading(doc, "4. METODOLOGIA E TÉCNICAS UTILIZADAS")

    if tecnicas:
        for t in tecnicas:
            _add_bullet(doc, t)
    else:
        _add_body(doc, "Metodologia a ser definida conforme decisão judicial.")

    # ── 5. Base Legal ─────────────────────────────────────────────────────────
    _add_heading(doc, "5. BASE LEGAL (DECISÃO JUDICIAL)")

    decisao = dados.get("decisao_judicial_texto")
    if decisao:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent  = Cm(1)
        p.paragraph_format.right_indent = Cm(1)
        run = p.add_run(f'"{decisao}"')
        run.font.size  = Pt(10)
        run.font.italic = True
        fls = dados.get("fls_decisao")
        if fls:
            p2 = doc.add_paragraph()
            p2.paragraph_format.left_indent = Cm(1)
            r2 = p2.add_run(f"(fls. {fls})")
            r2.font.size = Pt(10)
    else:
        _add_body(doc, "Decisão judicial não identificada automaticamente. "
                       "Verificar manualmente nos autos.")

    # ── 6. Quesitos ───────────────────────────────────────────────────────────
    quesitos = dados.get("texto_quesitos")
    if quesitos:
        _add_heading(doc, "6. QUESITOS FORMULADOS")
        _add_body(doc, quesitos)

    # ── 7. Documentos Analisados ──────────────────────────────────────────────
    _add_heading(doc, "7. DOCUMENTOS ANALISADOS")

    if pdfs_analisados:
        for pdf in pdfs_analisados:
            _add_bullet(doc, pdf)
    else:
        _add_body(doc, "PDFs da pasta do processo.")

    # ── 8. Dados Pendentes ────────────────────────────────────────────────────
    campos_req = CAMPOS_OBRIGATORIOS_POR_MODELO.get(modelo, [])
    pendentes = [
        (campo, descricao)
        for campo, descricao in campos_req
        if not dados.get(campo)
    ]
    if pendentes:
        _add_heading(doc, "8. DADOS PENDENTES — ACAO NECESSARIA")
        p_aviso = doc.add_paragraph()
        r_aviso = p_aviso.add_run(
            "Os campos abaixo NAO foram encontrados automaticamente no processo. "
            "O perito deve obtê-los (extrato bancário, contrato, etc.) e inserir "
            "no arquivo _dados_extraidos.json antes de gerar o laudo final:"
        )
        r_aviso.font.size = Pt(11)
        r_aviso.font.color.rgb = RGBColor(180, 0, 0)
        for campo, descricao in pendentes:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            r_c = p.add_run(f"{campo}: ")
            r_c.bold = True
            r_c.font.size = Pt(11)
            r_c.font.color.rgb = RGBColor(180, 0, 0)
            r_d = p.add_run(descricao)
            r_d.font.size = Pt(11)

    # ── 9. Incertezas / Alertas de Revisão ───────────────────────────────────
    incertezas = dados.get("incertezas") or []
    paginas_ausentes = dados.get("paginas_criticas_ausentes")
    if incertezas or paginas_ausentes:
        _add_heading(doc, "9. ALERTAS — REVISAO OBRIGATORIA PELO PERITO")
        p_aviso2 = doc.add_paragraph()
        r_aviso2 = p_aviso2.add_run(
            "ATENCAO: Os itens abaixo foram identificados automaticamente como ambiguos, "
            "contraditorios ou inconclusivos. O perito DEVE verificar manualmente nos "
            "autos antes de assinar o laudo. NENHUM dado duvidoso foi utilizado nos calculos."
        )
        r_aviso2.font.size = Pt(11)
        r_aviso2.bold = True
        r_aviso2.font.color.rgb = RGBColor(180, 0, 0)

        if paginas_ausentes:
            p = doc.add_paragraph()
            r_label = p.add_run("Documentos possivelmente ausentes: ")
            r_label.bold = True
            r_label.font.size = Pt(11)
            r_label.font.color.rgb = RGBColor(180, 0, 0)
            r_val = p.add_run(str(paginas_ausentes))
            r_val.font.size = Pt(11)

        if isinstance(incertezas, list):
            for item in incertezas:
                if isinstance(item, dict):
                    campo = item.get("campo", "?")
                    problema = item.get("problema", "")
                else:
                    campo, problema = "?", str(item)
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.5)
                r_c = p.add_run(f"Campo '{campo}': ")
                r_c.bold = True
                r_c.font.size = Pt(11)
                r_c.font.color.rgb = RGBColor(180, 0, 0)
                r_d = p.add_run(problema)
                r_d.font.size = Pt(11)
        elif isinstance(incertezas, str) and incertezas.strip():
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            r = p.add_run(incertezas)
            r.font.size = Pt(11)

    # ── 10. Assinatura ────────────────────────────────────────────────────────
    _add_divider(doc)

    data_hoje = datetime.now().strftime("%d de %B de %Y").replace(
        "January","janeiro").replace("February","fevereiro").replace(
        "March","março").replace("April","abril").replace(
        "May","maio").replace("June","junho").replace(
        "July","julho").replace("August","agosto").replace(
        "September","setembro").replace("October","outubro").replace(
        "November","novembro").replace("December","dezembro")

    # Tenta usar locale pt_BR para o mês, mas não depende disso
    try:
        import locale
        locale.setlocale(locale.LC_TIME, "pt_BR.UTF-8")
        data_hoje = datetime.now().strftime("%d de %B de %Y")
    except Exception:
        pass

    p_ass = doc.add_paragraph()
    p_ass.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_ass = p_ass.add_run(f"Campo Grande/MS, {data_hoje}")
    r_ass.font.size = Pt(11)

    doc.add_paragraph()
    doc.add_paragraph()

    p_nome = doc.add_paragraph()
    p_nome.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_nome = p_nome.add_run("_" * 50)
    r_nome.font.size = Pt(11)

    p_cargo = doc.add_paragraph()
    p_cargo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_cargo = p_cargo.add_run("Perito Contador Judicial")
    r_cargo.font.size = Pt(11)
    r_cargo.bold = True

    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_inst = p_inst.add_run("Instituto de Perícias Científicas de Mato Grosso do Sul")
    r_inst.font.size = Pt(10)

    # ── Salva o arquivo ───────────────────────────────────────────────────────
    nome_saida = "_parametros_periciais.docx"
    caminho_saida = os.path.join(pasta_processo, nome_saida)
    doc.save(caminho_saida)

    return caminho_saida
