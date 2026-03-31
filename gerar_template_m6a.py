"""
gerar_template_m6a.py
Gera TEMPLATE_M6a_CONTRATO_AUDITORIA.docx a partir do TEMPLATE_M6_CONTRATO.docx.

Modelo M6a = Contrato Bancário / Auditoria de Conformidade:
- Verifica se o banco seguiu os parâmetros contratuais
- Compara taxa contratada com taxa média BACEN
- NÃO recalcula com parâmetros judiciais substitutivos (isso é M6c)

Baseado no laudo real L2020.062/33 (auditoria do BB Giro Empresa Flex).
"""

import os, shutil
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "Templates")
BASE_TEMPLATE  = os.path.join(TEMPLATES_DIR, "TEMPLATE_M6_CONTRATO.docx")
SAIDA_TEMPLATE = os.path.join(TEMPLATES_DIR, "TEMPLATE_M6a_CONTRATO_AUDITORIA.docx")

AZUL  = RGBColor(0x00, 0x33, 0x66)   # #003366
VERDE = RGBColor(0x00, 0x66, 0x00)   # #006600
PRETO = RGBColor(0x00, 0x00, 0x00)


# ─── Helpers de formatação ────────────────────────────────────────────────────

def _run(paragrafo, texto, bold=False, italic=False, size=12, color=None, font="Arial"):
    run = paragrafo.add_run(texto)
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = color
    return run


def _par(doc, texto="", bold=False, italic=False, size=12, color=None,
         align=WD_ALIGN_PARAGRAPH.JUSTIFY, keep_together=False):
    p = doc.add_paragraph()
    p.alignment = align
    if keep_together:
        p.paragraph_format.keep_together = True
    if texto:
        _run(p, texto, bold=bold, italic=italic, size=size, color=color)
    return p


def _titulo_secao(doc, texto):
    """Título de seção principal: Arial Bold 12pt Azul, centralizado."""
    p = _par(doc, texto, bold=True, size=12, color=AZUL,
             align=WD_ALIGN_PARAGRAPH.CENTER)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after  = Pt(3)
    return p


def _titulo_sub(doc, texto):
    """Subtítulo de análise: Arial Bold 12pt Azul, justificado."""
    p = _par(doc, texto, bold=True, size=12, color=AZUL)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after  = Pt(2)
    return p


def _corpo(doc, texto):
    """Parágrafo de corpo: Arial 12pt Preto, justificado, primeira linha indentada."""
    p = _par(doc, texto, size=12, color=PRETO)
    p.paragraph_format.first_line_indent = Cm(1.25)
    return p


def _campo_verde(doc, texto):
    """Linha de parâmetro com {{CAMPO}} em destaque verde."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(2.5)
    for part in texto.split("{{"):
        if "}}" in part:
            campo, resto = part.split("}}", 1)
            _run(p, "{{" + campo + "}}", bold=False, size=12, color=VERDE)
            if resto:
                _run(p, resto, size=12, color=PRETO)
        else:
            if part:
                _run(p, part, size=12, color=PRETO)
    return p


def _linha_parametro(doc, label, campo):
    """Ex: 'JUROS REMUNERATÓRIOS: {{JUROS_REMUNERATORIOS}};'"""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(2.5)
    _run(p, label + ": ", bold=True, size=12, color=PRETO)
    _run(p, "{{" + campo + "}}", size=12, color=VERDE)
    _run(p, ";", size=12, color=PRETO)
    return p


def _espaco(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after  = Pt(0)
    return p


# ─── Remoção do corpo existente ───────────────────────────────────────────────

def _remover_corpo_existente(doc):
    """
    Remove todos os parágrafos e tabelas do corpo do laudo, mantendo
    apenas a CAPA (primeira seção/página) e os elementos de seção (sectPr).

    Estratégia: encontra o 2º parágrafo com texto "LAUDO PERICIAL"
    (o primeiro é a capa, o segundo é o início do corpo) e remove
    tudo a partir daí até o sectPr final.
    """
    body = doc.element.body
    children = list(body)

    # Encontra o 2º "LAUDO PERICIAL"
    count_laudo = 0
    idx_corte = None
    for i, elem in enumerate(children):
        if elem.tag.endswith("}p"):
            texto = "".join(
                t.text or ""
                for t in elem.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")
            ).strip()
            if texto == "LAUDO PERICIAL":
                count_laudo += 1
                if count_laudo == 2:
                    idx_corte = i
                    break

    if idx_corte is None:
        raise RuntimeError("Não encontrou o 2º parágrafo 'LAUDO PERICIAL' no template base.")

    # Remove elementos do idx_corte até o penúltimo (preserva sectPr final)
    to_remove = []
    for elem in children[idx_corte:]:
        if elem.tag.endswith("}sectPr"):
            break
        to_remove.append(elem)

    for elem in to_remove:
        body.remove(elem)

    print(f"  Removidos {len(to_remove)} elementos do corpo.")


# ─── Construção do corpo M6a ──────────────────────────────────────────────────

def _construir_corpo_m6a(doc):
    """Adiciona o corpo completo do template M6a."""

    # ── CABEÇALHO DA FOLHA ────────────────────────────────────────────────────
    p_titulo = doc.add_paragraph()
    p_titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p_titulo, "LAUDO PERICIAL", bold=True, size=14, color=AZUL)

    _espaco(doc)

    # Bloco de identificação (copiado do M6_CONTRATO — fica no início da 2ª página)
    p_id = doc.add_paragraph()
    p_id.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    _run(p_id,
         "INSTITUTO DE PERÍCIAS CIENTÍFICAS DE MATO GROSSO DO SUL - IPC-MS, "
         "pessoa jurídica de direito privado, inscrita junto ao CNPJ sob o nº "
         "00.920.892/0001-49, com sede à Rua da Paz nº 185 - Jardim dos Estados - "
         "CEP 79.002-190 - C. Grande / MS, PABX (67) 3041-0000, nomeado junto aos "
         "Autos supra na qualidade de ", size=12, color=PRETO)
    _run(p_id, "PERITO DO JUÍZO", bold=True, size=12, color=PRETO)
    _run(p_id,
         ", representado por seus Diretores que ao final assinam o presente Laudo, "
         "dispensados do compromisso sob a égide do art. 466 do Código de Processo "
         "Civil, com sua nova redação dada pela Lei 13.105/15, tendo realizado as "
         "pesquisas e diligenciamentos necessários ao bom desempenho de seu encargo, "
         "vem agora, respeitosamente, a presença de V. Exª, apresentar o resultado "
         "dos trabalhos desenvolvidos, que REQUER JUNTADA, através do presente...",
         size=12, color=PRETO)
    p_id.paragraph_format.first_line_indent = Cm(1.25)

    _espaco(doc)

    # ── I - INTRODUÇÃO ────────────────────────────────────────────────────────
    _titulo_secao(doc, "I - INTRODUÇÃO")
    _espaco(doc)

    _corpo(doc,
           "No dia {{DIA_NOMEACAO}} ({{DIA_NOMEACAO_EXTENSO}}) do mês de "
           "{{MES_NOMEACAO}} do ano de {{ANO_NOMEACAO}}, em acatamento a honorável "
           "nomeação da Excelentíssima {{QUALIFICACAO_JUIZ}} {{JUIZ_NOME}}, exarada "
           "em fls. {{FLS_NOMEACAO}} dos Autos, tiveram início formal os trabalhos Periciais.")

    _espaco(doc)

    _corpo(doc, "{{TEXTO_QUESITOS}}")

    _espaco(doc)

    _corpo(doc,
           "Objetiva o presente trabalho Pericial, segundo se depreende do estudo "
           "dos Autos, {{OBJETO_PERICIA_DETALHADO}}.")

    _espaco(doc)

    # ── II - DECISÕES JUDICIAIS ───────────────────────────────────────────────
    _titulo_secao(doc, "II - DECISÕES JUDICIAIS")
    _espaco(doc)

    _corpo(doc,
           "Na Decisão Judicial prolatada em fls. {{FLS_DECISAO}} dos Autos, "
           "constatamos que houve deferimento da prova Pericial, nos seguintes moldes:")

    _espaco(doc)

    p_dec = _par(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    p_dec.paragraph_format.left_indent  = Cm(2.5)
    p_dec.paragraph_format.right_indent = Cm(2.5)
    _run(p_dec, "\u201c{{DECISAO_JUDICIAL_TEXTO}}\u201d", italic=True, size=12, color=PRETO)

    _espaco(doc)

    # ── III - ANÁLISES E CÁLCULOS PERICIAIS ───────────────────────────────────
    _titulo_secao(doc, "III - ANÁLISES E CÁLCULOS PERICIAIS")
    _espaco(doc)

    _corpo(doc,
           "Conforme demonstrado no item anterior, a Decisão Judicial estabeleceu "
           "a prova Pericial para examinar a existência de excessos e/ou equívocos "
           "nos cálculos da Instituição Bancária. Sem adentrar aos aspectos jurídicos "
           "dos pontos controvertidos levantados pelo Juízo, o trabalho Pericial "
           "consiste em identificar se os encargos aplicados estão de acordo com os "
           "parâmetros contratuais e com as taxas médias de mercado divulgadas pelo "
           "Banco Central do Brasil – BACEN.")

    _espaco(doc)

    _corpo(doc,
           "Diante do exposto, para melhor apresentação dos trabalhos Periciais, "
           "dividimos as análises e cálculos nos subitens abaixo:")

    _espaco(doc)

    # ── 3.1 ──────────────────────────────────────────────────────────────────
    _titulo_sub(doc, "3.1) PARÂMETROS CONTRATUAIS")
    _espaco(doc)

    _corpo(doc,
           "O {{TIPO_CONTRATO}} de nº {{NUMERO_CONTRATO}} foi apresentado nos Autos, "
           "no qual foram estabelecidos os seguintes parâmetros de evolução do saldo:")

    _espaco(doc)

    # Sub-bloco: Período de Normalidade
    p_norm = doc.add_paragraph()
    p_norm.paragraph_format.left_indent = Cm(2.5)
    _run(p_norm, "PERÍODO DE NORMALIDADE", bold=True, size=12, color=PRETO)

    _linha_parametro(doc, "CRÉDITO", "LIMITE_CREDITO")
    _linha_parametro(doc, "EMISSÃO DO CONTRATO", "DATA_EMISSAO_CONTRATO")
    _linha_parametro(doc, "JUROS REMUNERATÓRIOS", "JUROS_REMUNERATORIOS")
    _linha_parametro(doc, "CAPITALIZAÇÃO", "CAPITALIZACAO")

    _espaco(doc)

    # Sub-bloco: Período de Inadimplência
    p_inad = doc.add_paragraph()
    p_inad.paragraph_format.left_indent = Cm(2.5)
    _run(p_inad, "PERÍODO DE INADIMPLÊNCIA", bold=True, size=12, color=PRETO)

    _linha_parametro(doc, "COMISSÃO DE PERMANÊNCIA", "COMISSAO_PERMANENCIA")
    _linha_parametro(doc, "JUROS MORATÓRIOS", "JUROS_MORATORIOS")
    _linha_parametro(doc, "MULTA", "MULTA_CONTRATUAL")

    _espaco(doc)

    # ── 3.2 ──────────────────────────────────────────────────────────────────
    _titulo_sub(doc, "3.2) JUROS REMUNERATÓRIOS")
    _espaco(doc)

    _corpo(doc,
           "O Juízo fixou como ponto controvertido a cobrança de juros. Sem "
           "analisar quaisquer aspectos jurídicos da questão, no intuito de prestar "
           "informações ao Juízo buscamos identificar a taxa média de mercado do "
           "período contratual.")

    _espaco(doc)

    _corpo(doc,
           "Para a identificação da taxa média de juros do mercado do período "
           "consideramos o mês de assinatura do contrato ({{MES_CONTRATACAO}}) e a "
           "tipologia do contrato. Assim, em busca no banco de dados do Banco Central "
           "do Brasil – BACEN, identificamos que a taxa média foi de "
           "{{TAXA_MERCADO_BACEN}}, conforme resultado de pesquisa apresentado no "
           "ANEXO 01 deste Laudo.")

    _espaco(doc)

    # ── 3.3 ──────────────────────────────────────────────────────────────────
    _titulo_sub(doc, "3.3) EVOLUÇÃO DO SALDO DEVEDOR")
    _espaco(doc)

    _corpo(doc,
           "A evolução do saldo devedor foi apresentada pela Instituição Bancária "
           "nos documentos denominados {{DOCUMENTO_SALDO}} nos Autos, sendo apontado "
           "um saldo devedor de {{SALDO_DEVEDOR}} em {{DATA_SALDO}}.")

    _espaco(doc)

    _corpo(doc,
           "Para identificação de todas as taxas efetivamente aplicadas no contrato, "
           "reproduzimos no ANEXO 02 deste Laudo a evolução financeira da operação, "
           "calculando na coluna denominada \"TAXA APLICADA\" quais foram os efetivos "
           "índices adotados pela Instituição Bancária.")

    _espaco(doc)

    _corpo(doc, "{{ANALISE_SALDO_DEVEDOR}}")

    _espaco(doc)

    # ── IV - CONCLUSÃO ────────────────────────────────────────────────────────
    _titulo_secao(doc, "IV - CONCLUSÃO")
    _espaco(doc)

    _corpo(doc,
           "Em face de todo o exposto, sem adentrar a quaisquer análises e "
           "interpretações jurídicas sobre a legalidade dos critérios fixados na "
           "Decisão Judicial, CONCLUI este Perito Judicial que {{CONCLUSAO_TEXTO}}.")

    _espaco(doc)

    # ── V - QUESITOS ──────────────────────────────────────────────────────────
    _titulo_secao(doc, "V - QUESITOS")
    _espaco(doc)

    _corpo(doc,
           "Foram formulados quesitos, os quais abaixo transcrevemos e respondemos:")

    _espaco(doc)

    _titulo_sub(doc, "5.1) Pela Parte REQUERENTE")
    _espaco(doc)
    _corpo(doc, "{{QUESITOS_REQUERENTE}}")
    _espaco(doc)

    _titulo_sub(doc, "5.2) Pela Parte REQUERIDA")
    _espaco(doc)
    _corpo(doc, "{{TEXTO_QUESITOS}}")
    _espaco(doc)

    # ── VI - ENCERRAMENTO ─────────────────────────────────────────────────────
    _titulo_secao(doc, "VI - ENCERRAMENTO")
    _espaco(doc)

    _corpo(doc,
           "Nada mais havendo a lavrar foi encerrado o presente Laudo Pericial que "
           "está lavrado no anverso de {{NUM_FOLHAS}} ({{NUM_FOLHAS_EXTENSO}}) folhas "
           "deste papel, sendo uma folha de rosto e as demais numeradas sequencialmente, "
           "estando todas as suas laudas analisadas sob a responsabilidade do signatário "
           "a seguir. Integram o presente Laudo {{NUM_ANEXOS}} ANEXOS referenciados "
           "no bojo deste Laudo, que tem o código de acesso {{CODIGO_LAUDO}}, exarado "
           "no âmbito dos Autos {{NUMERO_CNJ}}, Ação de {{TIPO_ACAO}}, em trâmite "
           "junto à {{VARA_COMARCA}}.")

    _espaco(doc)

    # Data
    p_data = doc.add_paragraph()
    p_data.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p_data, "{{DATA_LAUDO}}", size=12, color=PRETO)

    _espaco(doc)
    _espaco(doc)

    # Assinatura
    p_ass = doc.add_paragraph()
    p_ass.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p_ass, "Contador DANIEL FREITAS PEREIRA DE FIGUEIREDO", bold=True, size=12, color=PRETO)

    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p_inst, "IPC - INSTITUTO DE PERÍCIAS CIENTÍFICAS DE MATO GROSSO DO SUL",
         bold=True, size=12, color=AZUL)

    p_cargo = doc.add_paragraph()
    p_cargo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p_cargo, "Diretor Executivo e da Divisão de Perícias Contábeis", size=12, color=PRETO)

    p_crc = doc.add_paragraph()
    p_crc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p_crc, "CRC-MS nº 10.338 - CNPC nº 1778", size=12, color=PRETO)

    print("  Corpo M6a adicionado.")


# ─── Ponto de entrada ─────────────────────────────────────────────────────────

def main():
    if not os.path.exists(BASE_TEMPLATE):
        raise FileNotFoundError(f"Template base não encontrado: {BASE_TEMPLATE}")

    print(f"Copiando {os.path.basename(BASE_TEMPLATE)} para {os.path.basename(SAIDA_TEMPLATE)}")
    shutil.copy2(BASE_TEMPLATE, SAIDA_TEMPLATE)

    print("Abrindo template copiado...")
    doc = Document(SAIDA_TEMPLATE)

    print("Removendo corpo existente...")
    _remover_corpo_existente(doc)

    print("Adicionando corpo M6a...")
    _construir_corpo_m6a(doc)

    doc.save(SAIDA_TEMPLATE)
    print(f"\nOK Template salvo: {SAIDA_TEMPLATE}")

    # Verifica campos do template gerado
    from docx import Document as D2
    doc2 = D2(SAIDA_TEMPLATE)
    import re
    campos = set()
    for p in doc2.paragraphs:
        campos.update(re.findall(r"\{\{([^}]+)\}\}", p.text))
    print(f"\nCampos no template ({len(campos)}):")
    for c in sorted(campos):
        print(f"  {{{{ {c} }}}}")


if __name__ == "__main__":
    main()
