"""
preenchedor.py — Preenche os {{CAMPOS}} do template Word com os dados extraídos.

Campos que Claude preenche automaticamente: metadados do processo, decisão, partes, parâmetros.
Campos de cálculo (SALDO_BASE, TOTAL_APURADO, etc.): ficam como {{CAMPO}} para o perito revisar.
"""

import os
import re
from datetime import date
from docx import Document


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
