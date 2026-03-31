"""
classificador.py — Árvore de decisão para selecionar o modelo de cálculo correto.

Modelos disponíveis:
  M1 — Poupança / Plano Verão (1989)
  M2 — PASEP
  M3 — Cédula Rural / Plano Collor (IPC vs BTNF)
  M4 — Cédula Rural / Revisão Contratual
  M5 — Securitização de Dívida Rural
  M6a — Contrato Bancário / Auditoria de Conformidade
  M6b — Contrato Bancário / Mora Descaracterizada
  M6c — Contrato Bancário / Revisão com Parâmetros Judiciais
  M8 — Ação de Exigir Contas / Prestação de Contas
"""

import re


# Templates disponíveis (mapeamento modelo → arquivo)
TEMPLATES = {
    "M1":  "TEMPLATE_M1_POUPANCA.docx",
    "M2":  "TEMPLATE_M2_PASEP.docx",
    "M3":  "TEMPLATE_M3_CEDULA_COLLOR.docx",
    "M4":  "TEMPLATE_M4_CEDULA_REVISAO.docx",
    "M5":  "TEMPLATE_M5_SECURITIZACAO.docx",
    "M6a": "TEMPLATE_M6a_CONTRATO_AUDITORIA.docx",
    "M6b": "TEMPLATE_M6b_CONTRATO_MORA.docx",
    "M6c": "TEMPLATE_M6c_CONTRATO_REVISAO.docx",
    "M8":  "TEMPLATE_M8_EXIGIR_CONTAS.docx",
}


def _texto_lower(dados: dict, *campos) -> str:
    """Concatena os valores de múltiplos campos em lowercase para busca de palavras-chave."""
    partes = []
    for campo in campos:
        v = dados.get(campo)
        if isinstance(v, list):
            partes.extend([str(x) for x in v])
        elif v:
            partes.append(str(v))
    return " ".join(partes).lower()


def _contem(texto: str, *termos) -> bool:
    """Retorna True se qualquer termo aparecer no texto."""
    return any(t in texto for t in termos)


def classificar(dados: dict) -> tuple[str, str]:
    """
    Aplica a árvore de decisão e retorna (código_modelo, arquivo_template).

    Args:
        dados: dict retornado pelo extrator.py

    Returns:
        (modelo, template_filename) — ex: ("M6b", "TEMPLATE_M6b_CONTRATO_MORA.docx")
    """
    # Campos relevantes para a classificação
    busca = _texto_lower(
        dados,
        "tipo_acao",
        "objeto_pericia",
        "produto_financeiro",
        "palavras_chave",
        "decisao_judicial_transcricao",
        "indices_aplicados",
    )

    mora_descaracterizada = _bool(dados.get("mora_descaracterizada"))
    acordao_modifica = _bool(dados.get("acordao_modifica_sentenca"))

    # ── NÍVEL 1: Produto financeiro explícito (prioridade máxima) ────────────

    # M2 — PASEP (verificar ANTES de "exigir contas" pois PASEP frequentemente
    # aparece em ações de "exigir contas / prestação de contas" como modalidade
    # de ação, mas o modelo de cálculo correto é sempre M2 quando há conta PASEP)
    if _contem(busca, "pasep", "pis-pasep", "pis pasep"):
        return _resultado("M2", dados)

    # ── NÍVEL 2: Tipo de ação ─────────────────────────────────────────────────
    if _contem(busca, "exigir contas", "prestação de contas", "prestacao de contas",
               "descontos não autorizados", "descontos nao autorizados"):
        return _resultado("M8", dados)

    # ── NÍVEL 3: Produto financeiro ───────────────────────────────────────────

    # M1 — Poupança / Plano Verão
    if _contem(busca, "caderneta de poupança", "caderneta de poupanca",
               "plano verão", "plano verao", "42,72", "janeiro de 1989",
               "fevereiro de 1989", "jan/1989", "fev/1989"):
        return _resultado("M1", dados)

    # Cédula Rural (branch 3A)
    if _contem(busca, "cédula rural", "cedula rural", "cédula de crédito rural",
               "cedula de credito rural", "cédula pignoratícia", "cedula pignoraticea"):

        # M3 — Plano Collor / BTNF
        if _contem(busca, "84,32", "41,28", "btnf", "btn-f", "btn fiscal",
                   "ipc março", "ipc marco", "março de 1990", "marco de 1990",
                   "plano collor"):
            return _resultado("M3", dados)

        # M5 — Securitização
        if _contem(busca, "securitizaç", "securitizac", "pesa", "recoop",
                   "dívida ativa da união", "divida ativa da uniao"):
            return _resultado("M5", dados)

        # M4 — Revisão contratual (default cédula rural sem Collor nem securitização)
        return _resultado("M4", dados)

    # Contrato bancário / crédito (branch 3B)
    if _contem(busca, "contrato bancário", "contrato bancario",
               "conta corrente", "crédito em conta", "credito em conta",
               "ccb", "cdc", "financiamento", "giro", "abertura de crédito",
               "abertura de credito", "contrato de empréstimo", "contrato de emprestimo"):

        # Mora descaracterizada tem prioridade máxima em contratos bancários
        if mora_descaracterizada:
            return _resultado("M6b", dados)

        # M6c — Parâmetros substitutivos fixados pelo acórdão
        if acordao_modifica and _contem(busca,
                "taxa média", "taxa media", "igp-m", "1% ao mês", "1% ao mes",
                "capitalização anual", "capitalizacao anual",
                "juros de 12", "12% a.a", "12 % a.a"):
            return _resultado("M6c", dados)

        # M6a — Apenas verificação de conformidade (sem parâmetros substitutivos)
        return _resultado("M6a", dados)

    # Fallback: se mora descaracterizada foi identificada mesmo sem produto claro
    if mora_descaracterizada:
        return _resultado("M6b", dados)

    # Fallback genérico: auditoria de conformidade
    print(f"  ⚠ Não foi possível classificar com certeza. Usando M6a como fallback.")
    return _resultado("M6a", dados)


def _bool(valor) -> bool:
    """Converte valor do JSON para bool Python."""
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, str):
        return valor.strip().lower() in ("true", "sim", "yes", "1")
    return False


def _resultado(modelo: str, dados: dict) -> tuple[str, str]:
    template = TEMPLATES.get(modelo, f"TEMPLATE_{modelo}.docx")
    print(f"  -> Modelo selecionado: {modelo} ({template})")

    # Razão da classificação para log
    _log_razao(modelo, dados)

    return modelo, template


def _log_razao(modelo: str, dados: dict):
    razoes = {
        "M1": "Poupança + Plano Verão/1989",
        "M2": "Conta PASEP",
        "M3": "Cédula Rural + IPC março/1990 vs BTNF (Plano Collor)",
        "M4": "Cédula Rural + revisão de encargos (sem Collor/securitização)",
        "M5": "Cédula Rural + securitização/PESA/RECOOP",
        "M6a": "Contrato bancário — verificação de conformidade",
        "M6b": "Contrato bancário — mora descaracterizada",
        "M6c": "Contrato bancário — parâmetros substitutivos fixados",
        "M8": "Ação de exigir contas / prestação de contas",
    }
    print(f"  Razão: {razoes.get(modelo, '?')}")
