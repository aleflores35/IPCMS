"""
extrator.py — Lê PDFs e usa Claude API para extrair dados estruturados do processo judicial.
"""

import os
import json
import time
import anthropic
import google.genai as genai
from google.genai import types as genai_types
from dotenv import load_dotenv
from selecionador_preciso import processar_pdf_preciso, validar_tier_secundario_gemini
from selecionador_inteligente import classificar_paginas_3_tiers
from extrator_tabelas import extrair_tabelas_imagem

load_dotenv()
_gemini_key = os.environ.get("GEMINI_API_KEY")
_gemini_client = genai.Client(api_key=_gemini_key) if _gemini_key else None

# Roteamento de LLMs:
#   <= SONNET_MAX_CHARS → Sonnet 4.6  (precisão jurídica, custo médio)
#   >  SONNET_MAX_CHARS → Gemini 2.5 Flash (contexto 1M tokens, barato, para processos grandes)
SONNET_MAX_CHARS = 120_000

# Schema de extração — campos que Claude deve tentar extrair do processo
SCHEMA = {
    # Identificação do processo
    "numero_processo": "Número CNJ completo (ex: 0808845-77.2020.8.12.0001)",
    "tipo_acao": "Tipo/classe da ação judicial conforme consta na autuação ou cabeçalho do processo (ex: Procedimento Comum, Cumprimento de Sentença, Execução de Título Extrajudicial, Monitória, Ação de Cobrança). ATENÇÃO: leia o valor EXATO do processo — não use 'Procedimento Comum' como padrão se o processo for de cumprimento de sentença ou execução.",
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
    "acordao_instancia": (
        "Instância que proferiu o acórdão mais recente e relevante para a perícia. "
        "Valores possíveis: 'TJ' (Tribunal de Justiça Estadual), 'TRF' (Tribunal Regional Federal), "
        "'STJ' (Superior Tribunal de Justiça), 'STF' (Supremo Tribunal Federal). "
        "Se houver múltiplos acórdãos de instâncias diferentes, informe a MAIS ALTA. "
        "null se não há acórdão."
    ),
    "acordao_resultado": (
        "Resultado do acórdão mais relevante — OBRIGATÓRIO quando acordao_existe=true. Valores possíveis: "
        "'provido' (recurso foi provido, sentença reformada), "
        "'parcialmente_provido' (reforma parcial), "
        "'negado_provimento' (recurso negado, sentença mantida integralmente), "
        "'anulado' (sentença anulada — retorna ao início; sentença não tem mais valor para a perícia). "
        "null se não há acórdão."
    ),
    "acordao_modifica_sentenca": (
        "true SOMENTE se acordao_resultado='provido' ou 'parcialmente_provido' E os parâmetros "
        "técnicos foram alterados. 'Negado provimento' = false SEMPRE. "
        "'anulado' = true (sentença foi anulada, seus parâmetros não valem). "
        "false se não há acórdão."
    ),
    "palavras_chave": "Lista de palavras-chave identificadas: plano verão, poupança, PASEP, cédula rural, BTNF, IPC março/1990, securitização, PESA, exigir contas, mora descaracterizada",

    # Decisões — extrair TODAS, não só a de nomeação
    "sentenca_texto": (
        "Transcrição dos trechos da SENTENÇA que fixam os parâmetros técnicos da perícia: "
        "índices, taxas de juros, base de cálculo, período de apuração, critérios de atualização. "
        "É a principal fonte de parâmetros quando não há acórdão. null se não localizada."
    ),
    "decisao_saneamento_texto": (
        "Transcrição literal da decisão de saneamento que define os pontos controvertidos "
        "e os parâmetros técnicos da perícia (juros, índices, RLA, comissão de permanência etc.). "
        "Frequentemente está em folhas diferentes da nomeação. null se não localizada."
    ),
    "decisao_pontos_controvertidos": (
        "Lista dos pontos controvertidos fixados pelo juiz para a perícia, extraída da decisão "
        "de saneamento. Ex: ['verificar se houve aplicação do IPC-DI FGV', 'apurar RLA previsto na LC 26/75']. "
        "null se não localizado."
    ),
    "embargos_declaracao_texto": (
        "Transcrição do trecho de Embargos de Declaração que complementa ou esclarece parâmetros "
        "da sentença/acórdão (ex: data de início de juros não especificada, índice omitido). "
        "null se não há embargos ou se eles não alteram parâmetros técnicos."
    ),

    # Campos específicos M6a — Contrato Bancário / Auditoria de Conformidade
    "numero_contrato":        "Número/identificador do contrato bancário (ex: 435.101.180, BB Giro Empresa Flex nº 435.101.180)",
    "tipo_contrato":          "Tipo completo do contrato (ex: Contrato de Abertura de Crédito - BB Giro Empresa Flex)",
    "data_emissao_contrato":  "Mês e ano de emissão/assinatura do contrato (ex: abril/2009)",
    "limite_credito":         "Limite de crédito contratado (ex: até o limite de R$ 50.000,00)",
    "comissao_permanencia":   "Tipo de comissão de permanência pactuada (ex: Taxa média de mercado, 2,5% a.m.)",
    "multa_contratual":       "Percentual de multa contratual por inadimplência (ex: 2,00%)",
    "mes_contratacao":        "Mês/ano da contratação para consulta BACEN (ex: abril/2009) — igual a data_emissao_contrato",
    "documento_saldo":        "Nome e localização do documento que apresenta a evolução do saldo (ex: Demonstrativo de Conta Vinculada em fls. 047/051)",
    "saldo_devedor":          "Saldo devedor final apontado pelo banco no demonstrativo (ex: R$ 115.530,60)",
    "data_saldo":             "Data de referência do saldo devedor (ex: 20 de setembro de 2019)",
    "analise_saldo_devedor":  "Resumo da análise da evolução financeira: se o banco seguiu os parâmetros contratuais, se houve cobranças acima do pactuado (2-3 frases técnicas)",
    "conclusao_texto":        "Texto da conclusão pericial (2-3 frases): o que o perito conclui sobre a conformidade dos cálculos do banco em relação ao contrato e às taxas de mercado",
    "quesitos_requerente":    "Quesitos formulados pela parte requerente, numerados. Se não houve, retorne: 'Não foram formulados quesitos.'",

    # Campos específicos PASEP (M2)
    "pasep_numero_conta":     "Número da conta PASEP (ex: 1.010.583.668-8)",
    "pasep_saldo_inicial":    "Saldo inicial da conta PASEP na data de abertura ou início do período apurado",
    "pasep_data_inicial":     "Data inicial do período de apuração PASEP (ex: julho de 1978)",
    "pasep_data_final":       "Data final do período de apuração PASEP (ex: dezembro de 2016)",
    "pasep_indices_devidos":  "Índices que deveriam ter sido aplicados conforme decisão (ex: IPC-DI FGV, juros 3% a.a., RLA)",
    "pasep_indices_aplicados":"Índices efetivamente aplicados pelo banco na conta PASEP",

    "observacoes": "Outros pontos relevantes não capturados nos campos acima",

    # Controle de qualidade da extração — NUNCA inventar dados
    "incertezas": (
        "Lista de campos onde a informação estava ambígua, contraditória, ilegível "
        "ou onde há mais de uma versão nos documentos. Formato: "
        "[{'campo': 'nome_do_campo', 'problema': 'descrição do que foi encontrado e por que há dúvida'}]. "
        "Exemplo: campo 'data_citacao' aparece em duas peças com datas diferentes (05/03/2018 e 12/03/2018). "
        "Se não há incertezas, retorne lista vazia []."
    ),
    "paginas_criticas_ausentes": (
        "Descreva se alguma parte crítica do processo parece estar faltando nos documentos fornecidos "
        "(ex: 'a decisão de nomeação não foi localizada', 'os quesitos do assistente técnico não constam'). "
        "Se tudo parece completo, retorne null."
    ),
}

DUMMY_DADOS = {
    "numero_processo": "0801234-56.2023.8.12.0001",
    "tipo_acao": "Ação de Cobrança - Expurgos Inflacionários",
    "vara_comarca": "2ª Vara Cível de Campo Grande/MS",
    "juiz_nome": "Dr. Sergio Ricardo de Souza",
    "requerente_nome": "JOSE DA SILVA",
    "requerido_nome": "BANCO DO BRASIL S/A",
    "objeto_pericia": "Recálculo de expurgos inflacionários em conta poupança (Plano Verão).",
    "numero_conta": "1.234-5",
    "agencia_banco": "0001-9 / Banco do Brasil",
    "indice_correto": "IPC/INPC",
    "indice_aplicado": "TR",
    "juros_remuneratorios": "0,50% a.m.",
    "juros_moratorios": "1% a.m. simples desde a citação",
    "data_base": "01/01/1989",
    "mes_referencia": "Janeiro/1989",
    "decisao_judicial_texto": "Julgo procedentes os pedidos para condenar o banco ao pagamento da diferença de correção monetária do Plano Verão...",
    "texto_quesitos": "1. Qual o saldo na data base? 2. Qual o índice aplicado?",
    "mora_descaracterizada": False,
    "acordao_existe": True,
    "acordao_modifica_sentenca": False
}


def ler_pdfs_da_pasta(pasta: str, usar_validacao_claude: bool = True) -> dict[str, str]:
    """
    Le todos os PDFs de uma pasta.

    Mantida para compatibilidade com outros modulos.
    Internamente usa processar_pdf_preciso (heuristica + validacao Claude opcional).

    Returns:
        {nome_arquivo: texto_selecionado}
    """
    textos = {}
    pasta_path = os.path.abspath(pasta)

    if not os.path.isdir(pasta_path):
        raise FileNotFoundError(f"Pasta nao encontrada: {pasta_path}")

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

            reducao = f"{stats['percentual_reducao']:.0f}% reducao" if stats['percentual_reducao'] > 0 else "sem reducao"
            metodo = f" ({stats['metodo']})" if "metodo" in stats else ""
            print(f"  OK {nome}: {stats['paginas_finais']}/{stats['total_paginas']} paginas ({reducao}), {stats['caracteres']:,} chars{metodo}")
        except Exception as e:
            print(f"  ERRO ao ler {nome}: {e}")

    return textos


def _coletar_tiers_da_pasta(pasta_path: str) -> dict:
    """
    Coleta e consolida os tiers de todos os PDFs da pasta.

    Passo 1: heuristica classifica paginas em 3 tiers (sem API).
    Passo 2: Sonnet re-valida o tier SECUNDARIA.

    Returns:
        {
            "criticas": {idx_global: texto},
            "secundarias": {idx_global: texto},   # apos refinamento Sonnet
            "baixas": [(idx_global, score, nome_pdf)],
            "resumo": {nome_pdf: {"criticas": N, "secundarias": N, "baixas": N, "total": N}},
        }

    idx_global e uma string "nome_pdf::idx" para evitar colisoes entre PDFs.
    """
    pdfs = sorted([f for f in os.listdir(pasta_path) if f.lower().endswith(".pdf")])
    if not pdfs:
        raise FileNotFoundError(f"Nenhum PDF encontrado em: {pasta_path}")

    print(f"  Encontrados {len(pdfs)} PDF(s):", ", ".join(pdfs))

    criticas_texto = {}
    secundarias_texto = {}
    baixas_lista = []
    resumo = {}

    for nome in pdfs:
        caminho = os.path.join(pasta_path, nome)
        print(f"  [heuristica] Classificando paginas: {nome}")
        tiers = classificar_paginas_3_tiers(caminho)

        n_crit = len(tiers["criticas"])
        n_sec = len(tiers["secundarias"])
        n_baixa = len(tiers["baixas"])
        print(f"    {tiers['total_paginas']} paginas -> criticas={n_crit}, secundarias={n_sec}, baixas={n_baixa}")

        resumo[nome] = {
            "criticas": n_crit,
            "secundarias": n_sec,
            "baixas": n_baixa,
            "total": tiers["total_paginas"],
        }

        for idx in tiers["criticas"]:
            chave = f"{nome}::{idx}"
            criticas_texto[chave] = f"[{nome} - Pagina {idx + 1}]\n{tiers['textos'][idx]}"

        # Prepara dicionario para validacao Gemini: todas as secundarias
        # Gemini Flash suporta 1M tokens — processa tudo em 1 chamada sem limite
        sec_para_validar = {}
        for idx in tiers["secundarias"]:
            chave = f"{nome}::{idx}"
            sec_para_validar[chave] = tiers["textos"][idx]

        for idx in tiers["baixas"]:
            baixas_lista.append((f"{nome}::{idx}", tiers["scores"].get(idx, 0), nome))

        # Passo 2: Gemini Flash re-valida as secundarias em 1 chamada (1M tokens)
        if sec_para_validar:
            chaves_lista = list(sec_para_validar.keys())
            textos_por_int = {i: sec_para_validar[chaves_lista[i]] for i in range(len(chaves_lista))}
            resultado_sonnet = validar_tier_secundario_gemini(textos_por_int)

            promovidas = 0
            mantidas = 0
            demovidas = 0
            for i, tier_result in resultado_sonnet.items():
                chave_real = chaves_lista[i]
                # extrai idx original para recuperar texto completo
                _, idx_str = chave_real.rsplit("::", 1)
                idx_orig = int(idx_str)
                texto_completo = f"[{nome} - Pagina {idx_orig + 1}]\n{tiers['textos'][idx_orig]}"
                if tier_result == "critica":
                    criticas_texto[chave_real] = texto_completo
                    promovidas += 1
                elif tier_result == "baixa":
                    baixas_lista.append((chave_real, tiers["scores"].get(idx_orig, 0), nome))
                    demovidas += 1
                else:
                    secundarias_texto[chave_real] = texto_completo
                    mantidas += 1

            print(f"    Sonnet: promovidas={promovidas}, mantidas={mantidas}, demovidas={demovidas}")
        else:
            print(f"  Nenhuma pagina secundaria para validar em {nome}.")

    return {
        "criticas": criticas_texto,
        "secundarias": secundarias_texto,
        "baixas": baixas_lista,
        "resumo": resumo,
    }


def montar_contexto(textos: dict[str, str]) -> str:
    """Concatena os textos de todos os PDFs em um único contexto."""
    partes = []
    for nome, texto in textos.items():
        partes.append(f"=== DOCUMENTO: {nome} ===\n{texto}")
    return "\n\n".join(partes)


# Campos obrigatorios para todos os modelos
CAMPOS_CRITICOS = [
    "numero_processo",
    "tipo_acao",
    "vara_comarca",
    "juiz_nome",
    "requerente_nome",
    "requerido_nome",
    "dia_nomeacao",
    "mes_nomeacao",
    "ano_nomeacao",
    "objeto_pericia",
    "decisao_judicial_texto",
    "produto_financeiro",
]

# Campos obrigatorios adicionais por tipo de produto financeiro
CAMPOS_CRITICOS_POR_PRODUTO = {
    "poupanca":  ["indice_correto", "indice_aplicado", "juros_remuneratorios", "data_base"],
    "cedula":    ["indice_correto", "indice_aplicado", "data_base"],
    "contrato":  ["juros_remuneratorios", "numero_contrato", "saldo_devedor", "data_saldo"],
    "pasep":     ["pasep_numero_conta", "pasep_data_inicial", "pasep_data_final"],
    "pas":       ["pasep_numero_conta", "pasep_data_inicial", "pasep_data_final"],
}


def _campos_criticos_efetivos(dados: dict) -> list:
    """Retorna lista de campos criticos considerando o produto financeiro extraido."""
    produto = (dados.get("produto_financeiro") or "").lower()
    extras = []
    for chave, campos in CAMPOS_CRITICOS_POR_PRODUTO.items():
        if chave in produto:
            extras = campos
            break
    if not extras:
        # Produto generico: exige pelo menos indice e data_base
        extras = ["indice_correto", "data_base"]
    return CAMPOS_CRITICOS + extras


def _chamar_sonnet(prompt: str, label: str) -> dict:
    """Envia prompt ao Claude Opus 4.6 com retry. Usado para precisão jurídica máxima."""
    client = anthropic.Anthropic()
    print(f"  [Opus] Enviando {label} ({len(prompt):,} chars)...")

    for tentativa in range(4):
        try:
            response = client.messages.create(
                model="claude-opus-4-6",
                max_tokens=4096,
                messages=[{"role": "user", "content": prompt}]
            )
            break
        except anthropic.RateLimitError:
            if tentativa == 3:
                raise
            espera = 60 * (tentativa + 1)
            print(f"  Rate limit — aguardando {espera}s (tentativa {tentativa + 1}/4)...")
            time.sleep(espera)

    texto_resposta = response.content[0].text.strip()
    if texto_resposta.startswith("```"):
        linhas = texto_resposta.split("\n")
        texto_resposta = "\n".join(linhas[1:-1])

    try:
        dados = json.loads(texto_resposta)
        return dados
    except json.JSONDecodeError as e:
        print(f"  ERRO JSON ({label}): {e}")
        raise ValueError(f"Claude retornou JSON invalido ({label}): {e}")


def _chamar_gemini(prompt: str, label: str) -> dict:
    """Envia prompt ao Gemini 2.5 Flash. Retorna dict parseado do JSON."""
    if not _gemini_client:
        raise EnvironmentError("GEMINI_API_KEY nao definida — necessaria para processos grandes")

    print(f"  [Gemini 2.5 Flash] Enviando {label} ({len(prompt):,} chars)...")

    try:
        response = _gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                response_mime_type="application/json",
            ),
        )
        
        texto_resposta = response.text.strip()
        
        # O Gemini as vezes envolve em markdown mesmo pedindo JSON
        if texto_resposta.startswith("```"):
            linhas = texto_resposta.split("\n")
            if "json" in linhas[0].lower():
                texto_resposta = "\n".join(linhas[1:-1])
            else:
                texto_resposta = "\n".join(linhas[1:-1])

        dados = json.loads(texto_resposta)
        return dados
    except Exception as e:
        print(f"  ERRO Gemini ({label}): {e}")
        # Retorna um dict vazio ou com erro para nao travar o pipeline
        return {}


def _chamar_llm(prompt: str, label: str) -> dict:
    """
    Roteador de LLMs por tamanho de contexto:
      <= 120k chars → Opus 4.6        (precisão jurídica máxima — extração crítica)
      >  120k chars → Gemini 2.5 Flash (contexto 1M tokens — processos grandes)
    """
    if len(prompt) <= SONNET_MAX_CHARS:
        return _chamar_sonnet(prompt, label)
    else:
        print(f"  Contexto grande ({len(prompt):,} chars) — usando Gemini 2.5 Flash")
        return _chamar_gemini(prompt, label)


def extrair_dados(pasta: str) -> dict:
    """
    Pipeline 2-pass: PDFs -> tiers heuristicos -> Gemini refina secundarias
    -> Sonnet/Gemini pass 1 (criticas) -> Sonnet/Gemini pass 2 se necessario (secundarias).

    Nunca inventa dados. Campos nao encontrados ficam null.
    Campos criticos ainda nulos apos ambos os passes sao listados em
    _campos_ainda_nulos para revisao manual.

    Args:
        pasta: caminho da pasta com os PDFs do processo

    Returns:
        dict com todos os campos extraidos + metadados de auditoria
    """
    pasta_path = os.path.abspath(pasta)
    if not os.path.isdir(pasta_path):
        raise FileNotFoundError(f"Pasta nao encontrada: {pasta_path}")

    print(f"\n[EXTRATOR] Pipeline 2-pass iniciado: {pasta_path}")

    # ------------------------------------------------------------------ #
    # Etapa 1: Classificacao em tiers (heuristica + Sonnet secundarias)   #
    # ------------------------------------------------------------------ #
    tiers = _coletar_tiers_da_pasta(pasta_path)

    n_criticas = len(tiers["criticas"])
    n_secundarias = len(tiers["secundarias"])
    n_baixas = len(tiers["baixas"])
    print(f"\n  Tiers consolidados: criticas={n_criticas}, secundarias={n_secundarias}, baixas={n_baixas}")

    if n_criticas == 0:
        print("  AVISO: Nenhuma pagina critica encontrada. Usando todas as secundarias no pass 1.")
        contexto_pass1 = "\n\n".join(tiers["secundarias"].values()) if tiers["secundarias"] else ""
    else:
        contexto_pass1 = "\n\n".join(tiers["criticas"].values())

    if not contexto_pass1.strip():
        raise ValueError("Nenhum texto extraivel encontrado nos PDFs da pasta.")

    schema_json = json.dumps(SCHEMA, ensure_ascii=False, indent=2)

    # Numero do processo atual para validacao de pertinencia de documentos
    # Extrai da pasta ou sera preenchido apos pass 1
    _numero_processo_pasta = os.path.basename(pasta_path)

    regras_absolutas = f"""REGRAS ABSOLUTAS - LEIA COM ATENCAO:

1. JAMAIS invente, suponha ou deduza dados que nao estejam EXPLICITAMENTE escritos no processo.
2. Se um campo nao foi encontrado no texto, retorne null - nunca preencha com um valor estimado.
3. Se um campo foi encontrado mas ha AMBIGUIDADE (ex: duas datas diferentes para o mesmo evento, \
texto ilegivel, informacao contraditoria entre pecas), registre em "incertezas" e use null no campo.
4. Transcreva a "decisao_judicial_texto" de forma LITERAL, sem parafrasear ou resumir.
5. Se partes criticas do processo parecem estar ausentes (paginas faltando, decisao nao localizada), \
registre em "paginas_criticas_ausentes".
6. Em caso de duvida entre dois valores possiveis, use null e explique em "incertezas".

7. HIERARQUIA DE DECISOES JUDICIAIS (ordem decrescente de autoridade):
   (a) ACORDAO — decisao colegiada do Tribunal (TJ/TRF/STJ/STF). Hierarquicamente superior a sentenca.
       Se o acordao alterou qualquer parametro (indice, taxa, juros, prazo), o parametro do ACORDAO prevalece.
   (b) SENTENCA — encerra a 1a instancia; e o "manual de diretrizes" do perito quando nao ha acordao.
   (c) EMBARGOS DE DECLARACAO — esclarecem omissoes, contradicoes ou obscuridades da sentenca/acordao.
       Se os embargos complementaram um parametro faltante (ex: data de inicio de juros), o complemento vale.
   (d) DECISAO DE SANEAMENTO — fixa pontos controvertidos, nomeia perito, define objeto da pericia.
   (e) DECISAO INTERLOCUTORIA — resolve questoes incidentes (ex: tutela de urgencia, pericia de vistoria).
   (f) DESPACHO — impulso processual; NAO estabelece parametros tecnicos.
   (g) Documentos juntados pelas partes: contratos, extratos bancarios.
   (h) Peticoes e manifestacoes das partes.
   REGRA: sempre use o parametro da fonte de maior autoridade.
   NAO gere alerta de incerteza para divergencias entre niveis (g)/(h) e niveis (a)-(f).

8. FILTRO DE PERTINENCIA DE DOCUMENTOS:
   Antes de extrair qualquer parametro tecnico (indices, taxas, juros, prazos), verifique se o documento
   pertence a ESTE processo. O processo em analise e: {_numero_processo_pasta}
   - Se o cabecalho do documento tiver outro numero de processo ou outras partes, NAO extraia parametros dele.
   - Copias de acórdaos de outros processos juntadas como jurisprudencia DEVEM SER IGNORADAS para extracao de parametros.
   - Registre em "incertezas" se houver duvida sobre a pertinencia de um documento.

9. SINONIMOS DO PERITO IPC-MS:
   O Instituto de Perícias Científicas de MS (IPC-MS) pode aparecer nos documentos de formas diferentes:
   - "Instituto de Perícias Científicas de MS – IPC"
   - "IPC-MS" ou "IPCMS"
   - "HELDER PEREIRA DE FIGUEIREDO" (representante pessoal — em processos mais antigos)
   - e-mail: hpfigueiredo@ipcms.com.br
   Todas essas formas indicam nomeação do IPC-MS como perito. Trate-as como equivalentes.

10. OBJETO DA PERICIA:
   O campo "objeto_pericia" deve ser extraido EXCLUSIVAMENTE de:
   - Decisao de nomeacao do perito
   - Decisao de saneamento / fixacao de pontos controvertidos
   - Decisao que deferriu a prova pericial
   NUNCA extraia o objeto a partir de peticoes, contestacoes ou manifestacoes das partes.

11. TODAS AS DECISOES RELEVANTES:
    Extraia TODAS as decisoes relevantes, nao apenas a de nomeacao. Busque obrigatoriamente:
    - Decisao de saneamento (define pontos controvertidos e parametros tecnicos da pericia)
    - Decisao que deferiu a prova pericial
    - Decisao de nomeacao do perito
    - Acórdaos (e seu resultado: provido / negado provimento / parcialmente provido)
    Os campos "decisao_saneamento_texto" e "decisao_pontos_controvertidos" devem ser preenchidos
    mesmo que a decisao de saneamento esteja em paginas diferentes da nomeacao.

12. ACORDAO — DISTINCAO OBRIGATORIA:
    O Acordao e o OUTPUT de qualquer julgamento de Tribunal (TJ, TRF, STJ, STF).
    O recurso (Apelacao, Agravo, REsp, RE) ORIGINA o julgamento — o resultado e sempre um Acordao.
    "acordao_modifica_sentenca" = true SOMENTE se o acordao PROVEU o recurso e ALTEROU parametros.
    "Negado provimento" = acordao MANTEVE a sentenca = "acordao_modifica_sentenca": false.
    "anulado" = sentenca foi ANULADA pelo acordao — nesse caso a sentenca NAO tem valor para a pericia.
    Preencha "acordao_resultado" com: "provido", "parcialmente_provido", "negado_provimento" ou "anulado".
    Preencha "acordao_instancia" com: "TJ", "TRF", "STJ" ou "STF" (instancia que proferiu o acordao).
    SE HOUVER MULTIPLOS ACORDAOS (ex: TJ + STJ no mesmo processo): o de instancia SUPERIOR prevalece.
    Hierarquia de acordaos: STF > STJ > TRF > TJ.

13. EMBARGOS DE DECLARACAO:
    Embargos de declaracao nao mudam a decisao, mas COMPLEMENTAM omissoes ou esclarecem contradicoes.
    Se os embargos esclareceram um parametro que estava ausente na sentenca/acordao (ex: data de inicio
    de juros, indice nao especificado), extraia esse complemento e preencha o campo correspondente.
    Preencha "embargos_declaracao_texto" com a transcricao literal do trecho relevante dos embargos."""

    # ------------------------------------------------------------------ #
    # Etapa 2: Opus/Gemini pass 1 — extracao completa das paginas criticas #
    # ------------------------------------------------------------------ #
    # Chunking SEGURO para documentos juridicos:
    # - Divide SEMPRE por pagina completa (marcador "[nome_pdf - Pagina N]")
    # - Nunca quebra uma pagina no meio (risco de fracionar decisao judicial)
    # - Limite conservador: 500k chars (~125k tokens) com margem de seguranca
    MAX_CHARS_CHUNK = 500_000

    def _dividir_em_chunks_por_pagina(texto_completo: str) -> list[str]:
        """
        Divide o texto em chunks respeitando limites de pagina.
        Cada pagina inicia com '[' e contem o marcador de numero.
        Nunca fraciona uma pagina entre dois chunks.
        """
        if len(texto_completo) <= MAX_CHARS_CHUNK:
            return [texto_completo]

        # Divide nas quebras de pagina (marcador "[nome - Pagina N]" ou "[Pagina N]")
        # Lookahead split produz elemento vazio no inicio — filtrar com strip
        import re as _re
        partes = [p for p in _re.split(r'(?=\[[^\]]*[Pp]ag[^\]]*\d+[^\]]*\])', texto_completo) if p.strip()]
        # Fallback: marcador simples
        if len(partes) <= 1:
            partes = [p for p in _re.split(r'(?=\[Página \d+\])', texto_completo) if p.strip()]
        if len(partes) <= 1:
            # Ultimo recurso: divide em blocos de MAX_CHARS_CHUNK sem quebrar linha
            partes = []
            inicio = 0
            while inicio < len(texto_completo):
                fim = inicio + MAX_CHARS_CHUNK
                if fim < len(texto_completo):
                    # Recua ate a ultima quebra de linha
                    quebra = texto_completo.rfind('\n', inicio, fim)
                    fim = quebra if quebra > inicio else fim
                partes.append(texto_completo[inicio:fim])
                inicio = fim

        chunks = []
        atual = []
        len_atual = 0
        for parte in partes:
            if len_atual + len(parte) > MAX_CHARS_CHUNK and atual:
                chunks.append("".join(atual))
                atual = [parte]
                len_atual = len(parte)
            else:
                atual.append(parte)
                len_atual += len(parte)
        if atual:
            chunks.append("".join(atual))

        return chunks

    def _extrair_com_chunking(texto_completo, schema_json_local, label_local):
        chunks_local = _dividir_em_chunks_por_pagina(texto_completo)
        if len(chunks_local) > 1:
            print(f"  Contexto dividido em {len(chunks_local)} chunks (preservando integridade de paginas)")

        dados_consolidados_local = {}
        for i, chunk in enumerate(chunks_local):
            chunk_label = f"{label_local} (parte {i+1}/{len(chunks_local)})" if len(chunks_local) > 1 else label_local
            prompt = f"""Voce e um assistente especializado em leitura de processos judiciais brasileiros \
para fins de pericia contabil. Voce ira extrair dados estruturados do processo para subsidiar \
a elaboracao de um laudo pericial.

{regras_absolutas}

ATENCAO ESPECIAL — busque TODAS as decisoes relevantes no texto:
- Decisao de saneamento (fixa pontos controvertidos e parametros tecnicos) → preencha "decisao_saneamento_texto" e "decisao_pontos_controvertidos"
- Decisao de nomeacao do perito → preencha "decisao_judicial_texto", "fls_nomeacao", datas de nomeacao
- Acordaos → preencha "acordao_resultado", "acordao_modifica_sentenca" e "acordao_instancia" (TJ/TRF/STJ/STF).
  Se ha multiplos acordaos de instancias diferentes, o de instancia SUPERIOR prevalece (STF>STJ>TRF>TJ).
  Se o acordao ANULOU a sentenca, "acordao_resultado"="anulado" e a sentenca nao tem valor para a pericia.
- O campo "objeto_pericia" deve vir EXCLUSIVAMENTE de decisoes judiciais, NUNCA de peticoes das partes.
- O campo "tipo_acao" deve vir da CAPA DO PROCESSO (autuacao/distribuicao do Tribunal), que contem a classe processual oficial (ex: "Procedimento Comum Civel", "Cumprimento de Sentenca", "Execucao de Titulo Extrajudicial"). NUNCA use o cabecalho de peticoes das partes para preencher tipo_acao.

Retorne APENAS um objeto JSON valido com os campos abaixo.
Para campos nao encontrados, use null.
Nao inclua texto fora do JSON.

CAMPOS ESPERADOS:
{schema_json_local}

DOCUMENTOS DO PROCESSO:
{chunk}

Retorne o JSON:"""

            res_chunk = _chamar_llm(prompt, chunk_label)

            # Detecta retorno vazio (ex: timeout Gemini que retornou {})
            campos_preenchidos = sum(1 for v in res_chunk.values() if v is not None)
            if campos_preenchidos == 0:
                print(f"  AVISO CRITICO: {chunk_label} retornou dados vazios — "
                      f"verificar conectividade/API. Chunk ignorado na consolidacao.")
                continue

            # Mescla inteligente: preenche nulls com dados novos
            if not dados_consolidados_local:
                dados_consolidados_local = res_chunk
            else:
                for k, v in res_chunk.items():
                    if v and not dados_consolidados_local.get(k):
                        dados_consolidados_local[k] = v
                    # Listas: estende sem duplicar (quesitos, incertezas)
                    elif isinstance(v, list) and isinstance(dados_consolidados_local.get(k), list):
                        for item in v:
                            if item not in dados_consolidados_local[k]:
                                dados_consolidados_local[k].append(item)

        if not dados_consolidados_local:
            raise ValueError(
                f"ERRO CRITICO: Nenhum chunk de '{label_local}' retornou dados validos. "
                "Verifique a API e tente novamente."
            )

        return dados_consolidados_local

    print(f"\n  [Pass 1] Inicio da extracao ({len(contexto_pass1):,} chars de paginas criticas)")
    dados = _extrair_com_chunking(contexto_pass1, schema_json, "pass 1")
    print(f"  Pass 1 concluido: {len(dados)} campos retornados")

    # ------------------------------------------------------------------ #
    # Etapa 3: Verificar campos criticos nulos                            #
    # ------------------------------------------------------------------ #
    campos_criticos_efetivos = _campos_criticos_efetivos(dados)
    campos_nulos_pass1 = [c for c in campos_criticos_efetivos if not dados.get(c)]
    print(f"  Campos criticos nulos apos pass 1: {len(campos_nulos_pass1)}")
    if campos_nulos_pass1:
        print(f"    Campos: {', '.join(campos_nulos_pass1)}")

    # ------------------------------------------------------------------ #
    # Etapa 4: Pass 2 — busca focada nas paginas secundarias (Sonnet ou Gemini) #
    # ------------------------------------------------------------------ #
    if campos_nulos_pass1 and tiers["secundarias"]:
        contexto_pass2 = "\n\n".join(tiers["secundarias"].values())
        print(f"\n  [Pass 2] busca focada ({len(contexto_pass2):,} chars de paginas secundarias)")
        print(f"    Campos alvo: {', '.join(campos_nulos_pass1)}")

        schema_focado = {c: SCHEMA[c] for c in campos_nulos_pass1 if c in SCHEMA}
        schema_focado_json = json.dumps(schema_focado, ensure_ascii=False, indent=2)
        campos_lista = ", ".join(f'"{c}"' for c in campos_nulos_pass1)

        prompt_pass2 = f"""Voce e um assistente especializado em leitura de processos judiciais brasileiros.

Uma extracao anterior nao encontrou os campos abaixo nas paginas principais do processo.
Analise as paginas de suporte e tente localizar APENAS estes campos especificos:
{campos_lista}

{regras_absolutas}

IMPORTANTE: Retorne null para qualquer campo que nao esteja claramente presente nestas paginas.
Nao tente inferir ou completar informacoes ausentes.
Retorne APENAS um objeto JSON com os campos solicitados. Nao inclua outros campos.

CAMPOS A LOCALIZAR:
{schema_focado_json}

DOCUMENTOS DO PROCESSO (paginas secundarias):
{contexto_pass2}

Retorne o JSON:"""

        dados_pass2 = _chamar_llm(prompt_pass2, "pass 2 (paginas secundarias)")
        print(f"  Pass 2 concluido.")

        # Mescla: preenche apenas os campos que ainda sao nulos (nunca sobrescreve)
        campos_preenchidos_pass2 = []
        for campo in campos_nulos_pass1:
            valor_pass2 = dados_pass2.get(campo)
            if valor_pass2 is not None and not dados.get(campo):
                dados[campo] = valor_pass2
                campos_preenchidos_pass2.append(campo)

        if campos_preenchidos_pass2:
            print(f"  Pass 2 preencheu: {', '.join(campos_preenchidos_pass2)}")
        else:
            print(f"  Pass 2 nao encontrou campos adicionais.")
    elif campos_nulos_pass1:
        print(f"\n  Nenhuma pagina secundaria disponivel para pass 2.")

    # ------------------------------------------------------------------ #
    # Etapa 5: OCR de tabelas em imagem (extratos bancários escaneados)   #
    # Ativa quando operacoes_extrato ainda está vazio após ambos os passes #
    # ------------------------------------------------------------------ #
    if not dados.get("operacoes_extrato"):
        try:
            operacoes_ocr = extrair_tabelas_imagem(pasta_path, dados)
            if operacoes_ocr:
                dados["operacoes_extrato"] = operacoes_ocr
        except Exception as e:
            print(f"  AVISO: OCR de tabelas falhou (nao critico): {e}")

    # ------------------------------------------------------------------ #
    # Etapa 6: Metadados de auditoria                                     #
    # ------------------------------------------------------------------ #
    campos_ainda_nulos = [c for c in campos_criticos_efetivos if not dados.get(c)]

    dados["_paginas_nao_analisadas"] = [
        {"chave": chave, "score": score, "arquivo": nome_pdf}
        for chave, score, nome_pdf in tiers["baixas"]
    ]

    dados["_campos_ainda_nulos"] = campos_ainda_nulos

    # ------------------------------------------------------------------ #
    # Validacao pos-extracao: contradicoes logicas                        #
    # ------------------------------------------------------------------ #
    resultado_acordao = dados.get("acordao_resultado")
    modifica = dados.get("acordao_modifica_sentenca")
    instancia_acordao = dados.get("acordao_instancia")

    if resultado_acordao == "provido" and modifica is False:
        incertezas = dados.get("incertezas") or []
        incertezas.append({
            "campo": "acordao_modifica_sentenca",
            "problema": (
                "Contradicao: acordao_resultado='provido' mas acordao_modifica_sentenca=False. "
                "Verificar manualmente o acordao — pode haver multiplos acordaos no processo "
                "ou o provimento pode ser parcial."
            )
        })
        dados["incertezas"] = incertezas
        print("  AVISO: Contradicao detectada — acordao_resultado='provido' mas "
              "acordao_modifica_sentenca=False. Registrado em incertezas.")

    if resultado_acordao == "anulado":
        print("  AVISO: Acordao ANULOU a sentenca — parametros da sentenca nao valem para a pericia. "
              f"Instancia: {instancia_acordao or 'nao identificada'}.")

    # ------------------------------------------------------------------ #
    # Sumario final                                                       #
    # ------------------------------------------------------------------ #
    print(f"\n  === SUMARIO DA EXTRACAO ===")
    for nome_pdf, res in tiers["resumo"].items():
        print(f"  {nome_pdf}: total={res['total']}, criticas={res['criticas']}, "
              f"secundarias={res['secundarias']}, baixas={res['baixas']}")
    if campos_ainda_nulos:
        print(f"  ATENCAO: {len(campos_ainda_nulos)} campo(s) critico(s) ainda nulos apos ambos os passes:")
        for c in campos_ainda_nulos:
            print(f"    - {c}")
        print(f"  Verifique manualmente as paginas de score baixo listadas em _paginas_nao_analisadas.")
    else:
        print(f"  Todos os campos criticos foram preenchidos.")
    print(f"  ===========================")

    return dados
