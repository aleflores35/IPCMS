"""
extrator.py — Lê PDFs e usa Claude API para extrair dados estruturados do processo judicial.
"""

import os
import json
import fitz  # PyMuPDF
import anthropic
from selecionador_preciso import processar_pdf_preciso

# Schema de extração — campos que Claude deve tentar extrair do processo
SCHEMA = {
    # Identificação do processo
    "numero_processo": "Número CNJ completo (ex: 0808845-77.2020.8.12.0001)",
    "tipo_acao": "Tipo da ação judicial (ex: Procedimento Comum, Execução de Título, Monitória)",
    "vara_comarca": "Vara e comarca (ex: 3ª Vara Cível de Campo Grande/MS)",
    "fls_decisao": "Número de folhas/páginas onde está a decisão de nomeação do perito (ex: fls. 158/161)",
    "fls_nomeacao": "Número de folhas onde a nomeação do perito está registrada",

    # Juiz
    "juiz_nome": "Nome completo do juiz/juíza",
    "juiz_qualificacao": "Qualificação completa do juiz (ex: Excelentíssimo Senhor Doutor Juiz de Direito da 3ª Vara Cível da Comarca de Campo Grande/MS)",

    # Partes
    "requerente_nome": "Nome completo do requerente (autor)",
    "requerente_cpf_cnpj": "CPF ou CNPJ do requerente",
    "requerido_nome": "Nome completo do requerido (réu)",
    "requerido_cpf_cnpj": "CPF ou CNPJ do requerido",

    # Nomeação do perito
    "dia_nomeacao": "Dia (número) em que o IPC-MS foi formalmente nomeado perito (ex: 17)",
    "mes_nomeacao": "Mês por extenso da nomeação (ex: março)",
    "ano_nomeacao": "Ano da nomeação (ex: 2020)",
    "dia_nomeacao_extenso": "Dia da nomeação por extenso (ex: dezessete)",

    # Objeto e decisão
    "objeto_pericia": "Objeto da perícia — frase curta (ex: Revisão do Contrato de Abertura de Crédito BB Giro nº 435.101.180)",
    "objeto_pericia_detalhado": "Descrição detalhada do objeto da perícia conforme petição ou decisão",
    "decisao_judicial_texto": "Transcrição literal completa do trecho da decisão que defere a perícia (entre aspas no laudo)",

    # Produto/instrumento financeiro
    "produto_financeiro": "Produto financeiro da lide (ex: caderneta de poupança, PASEP, cédula rural, contrato bancário)",
    "numero_conta": "Número da conta poupança, PASEP ou contrato bancário mencionado no processo",
    "agencia_banco": "Agência bancária mencionada",
    "titular_conta": "Nome do titular da conta (se diferente do requerido)",
    "mes_referencia": "Mês/período de referência central da lide (ex: janeiro/fevereiro de 1989, março de 1990)",

    # Parâmetros de cálculo
    "indice_correto": "Índice/taxa que deveria ter sido aplicado conforme decisão (ex: INPC 42,72%, BTNF 41,28%)",
    "indice_aplicado": "Índice/taxa que foi efetivamente aplicado pelo banco/devedor",
    "juros_remuneratorios": "Taxa de juros remuneratórios fixada na decisão (ex: 0,50% a.m., 12% a.a.)",
    "juros_moratorios": "Taxa de juros moratórios fixada (ex: 1% a.m. simples desde a citação)",
    "capitalizacao": "Forma de capitalização (ex: mensal, semestral, anual, diária)",
    "data_base": "Data base dos cálculos (ex: janeiro de 1989, data da assinatura do contrato)",
    "data_citacao": "Data da citação do réu (usada para cálculo de juros moratórios)",

    # Quesitos
    "texto_quesitos": "Transcrição completa de todos os quesitos formulados pelas partes, numerados",

    # Classificação
    "mora_descaracterizada": "true se o acórdão declarou mora descaracterizada, false caso contrário",
    "acordao_existe": "true se há acórdão nos documentos, false caso contrário",
    "acordao_modifica_sentenca": "true se o acórdão altera os parâmetros da sentença, false se confirma",
    "palavras_chave": "Lista de palavras-chave identificadas: plano verão, poupança, PASEP, cédula rural, BTNF, IPC março/1990, securitização, PESA, exigir contas, mora descaracterizada",

    "observacoes": "Outros pontos relevantes não capturados nos campos acima"
}


def ler_pdfs_da_pasta(pasta: str, usar_validacao_claude: bool = True) -> dict[str, str]:
    """Lê todos os PDFs de uma pasta com seleção precisa (heurística + validação Claude)."""
    textos = {}
    pasta_path = os.path.abspath(pasta)

    if not os.path.isdir(pasta_path):
        raise FileNotFoundError(f"Pasta não encontrada: {pasta_path}")

    pdfs = [f for f in os.listdir(pasta_path) if f.lower().endswith(".pdf")]
    if not pdfs:
        raise FileNotFoundError(f"Nenhum PDF encontrado em: {pasta_path}")

    print(f"  Encontrados {len(pdfs)} PDF(s):", ", ".join(pdfs))

    for nome in sorted(pdfs):
        caminho = os.path.join(pasta_path, nome)
        try:
            texto_selecionado, stats = processar_pdf_preciso(
                caminho,
                usar_validacao_claude=usar_validacao_claude,
                verboso=False
            )
            textos[nome] = texto_selecionado

            reducao = f"{stats['percentual_reducao']:.0f}% redução" if stats['percentual_reducao'] > 0 else "sem redução"
            metodo = f" ({stats['metodo']})" if "metodo" in stats else ""
            print(f"  OK {nome}: {stats['paginas_finais']}/{stats['total_paginas']} páginas ({reducao}), {stats['caracteres']:,} chars{metodo}")
        except Exception as e:
            print(f"  ERRO ao ler {nome}: {e}")

    return textos


def montar_contexto(textos: dict[str, str]) -> str:
    """Concatena os textos de todos os PDFs em um único contexto."""
    partes = []
    for nome, texto in textos.items():
        partes.append(f"=== DOCUMENTO: {nome} ===\n{texto}")
    return "\n\n".join(partes)


def extrair_dados(pasta: str) -> dict:
    """
    Pipeline principal: lê PDFs da pasta -> Claude API -> dados estruturados.

    Args:
        pasta: caminho da pasta com os PDFs do processo

    Returns:
        dict com todos os campos extraídos
    """
    print(f"\n[EXTRATOR] Lendo PDFs de: {pasta}")
    textos = ler_pdfs_da_pasta(pasta)

    contexto = montar_contexto(textos)
    total_chars = len(contexto)
    print(f"  Contexto total: {total_chars:,} caracteres")

    schema_json = json.dumps(SCHEMA, ensure_ascii=False, indent=2)

    prompt = f"""Voce recebera o texto completo de um processo judicial brasileiro \
(peticao inicial, decisao judicial de nomeacao de perito, acordao se houver, e outros documentos).

Sua tarefa e extrair os dados estruturados necessarios para redigir um laudo pericial contabil.

Retorne APENAS um objeto JSON valido com os campos abaixo.
Para campos nao encontrados, use null.
Para campos booleanos, use true ou false (sem aspas).
Nao inclua explicacoes fora do JSON.

CAMPOS ESPERADOS:
{schema_json}

DOCUMENTOS DO PROCESSO:
{contexto}

Retorne o JSON:"""

    client = anthropic.Anthropic()

    print(f"  Enviando ao Claude API ({len(prompt):,} chars)...")
    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}]
    )

    texto_resposta = response.content[0].text.strip()

    # Remove marcadores de código se presentes
    if texto_resposta.startswith("```"):
        linhas = texto_resposta.split("\n")
        texto_resposta = "\n".join(linhas[1:-1])

    try:
        dados = json.loads(texto_resposta)
        print(f"  OK Extracao concluida: {len(dados)} campos")
        return dados
    except json.JSONDecodeError as e:
        print(f"  ERRO ao parsear JSON: {e}")
        print(f"  Resposta bruta:\n{texto_resposta[:500]}...")
        raise ValueError(f"Claude retornou JSON invalido: {e}") from e
