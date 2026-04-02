"""
honorarios_cnj.py — Calculadora de honorários periciais CNJ Res. 232/2016.

Fonte: Referências/TABELA CNJ COM_API.xlsx e Res. CNJ 232 de 13/07/2016.

Regras:
- Valores base fixados em 13/07/2016 (Res. 232/CNJ).
- Reajuste anual em janeiro pelo IPCA-E.
- Juiz pode ultrapassar o limite em até 5× (fundamentadamente).
- Correção: Valor_base × (Fator_DataAtual / Fator_DataBase)  [usando IPCA-E]
"""

import datetime
from calculadora_monetaria import corrigir_valor

# ---------------------------------------------------------------------- #
# Tabela base — Res. CNJ 232/2016 — valores em 13/07/2016                #
# ---------------------------------------------------------------------- #
DATA_BASE_CNJ = "13/07/2016"

# Apenas especialidade Contábil/Econômica (área do IPC-MS)
# Chave: código CNJ (str) | valor: (descrição, valor_base_R$)
TABELA_CNJ_CONTABIL = {
    "1.1": (
        "Laudo em demanda proposta por servidor(es) contra União/Estado/Município",
        300.00,
    ),
    "1.2": (
        "Laudo revisional envolvendo negócios jurídicos bancários — até 4 contratos",
        370.00,
    ),
    "1.3": (
        "Laudo revisional envolvendo negócios jurídicos bancários — acima de 4 contratos",
        630.00,
    ),
    "1.4": (
        "Laudo em ação de dissolução e liquidação de sociedades civis e mercantis",
        830.00,
    ),
    "1.5": (
        "Outras (Ciências Econômicas/Contábeis)",
        370.00,
    ),
}

# Mapeamento de palavras-chave do tipo_acao → código CNJ mais provável
MAPA_TIPO_ACAO_CNJ = {
    "pasep":                     "1.1",
    "servidor":                  "1.1",
    "benefício previdenciário":  "1.1",
    "fgts":                      "1.1",
    "cumprimento de sentença":   "1.2",
    "execução":                  "1.2",
    "revisional":                "1.2",
    "contrato bancário":         "1.2",
    "cédula":                    "1.2",
    "poupança":                  "1.2",
    "financiamento":             "1.2",
    "leasing":                   "1.2",
    "dissolução":                "1.4",
    "liquidação":                "1.4",
    "prestação de contas":       "1.5",
    "auditoria":                 "1.5",
}


def inferir_codigo_cnj(tipo_acao: str, objeto_pericia: str = "") -> str:
    """
    Infere o código CNJ mais adequado com base no tipo da ação e objeto da perícia.
    Retorna '1.5' (outras) se não encontrar match mais específico.
    """
    texto = (tipo_acao + " " + objeto_pericia).lower()
    for chave, codigo in MAPA_TIPO_ACAO_CNJ.items():
        if chave in texto:
            return codigo
    return "1.5"


def calcular_honorarios(
    codigo_cnj: str | None = None,
    tipo_acao: str = "",
    objeto_pericia: str = "",
    data_calculo: str | None = None,
    multiplicador: float = 1.0,
) -> dict:
    """
    Calcula os honorários periciais atualizados pelo IPCA-E.

    Args:
        codigo_cnj:    Código da tabela (ex: '1.2'). Se None, infere do tipo_acao.
        tipo_acao:     Tipo da ação (usado para inferir código se não informado).
        objeto_pericia: Objeto da perícia (complementa a inferência).
        data_calculo:  Data de referência (DD/MM/AAAA). Padrão: hoje.
        multiplicador: 1.0 = base; 5.0 = limite máximo do juiz.

    Returns:
        dict com: codigo_cnj, descricao, valor_base, data_base, data_calculo,
                  variacao_ipca_e, valor_atualizado, valor_limite_5x.
    """
    if not codigo_cnj:
        codigo_cnj = inferir_codigo_cnj(tipo_acao, objeto_pericia)

    if codigo_cnj not in TABELA_CNJ_CONTABIL:
        raise ValueError(f"Código CNJ '{codigo_cnj}' não encontrado. Use: {list(TABELA_CNJ_CONTABIL)}")

    descricao, valor_base = TABELA_CNJ_CONTABIL[codigo_cnj]

    if not data_calculo:
        data_calculo = datetime.date.today().strftime("%d/%m/%Y")

    correcao = corrigir_valor(valor_base, DATA_BASE_CNJ, data_calculo, indice="IPCA-E")

    valor_atualizado = round(correcao["valor_corrigido"] * multiplicador, 2)
    valor_limite_5x  = round(correcao["valor_corrigido"] * 5, 2)

    return {
        "codigo_cnj":          codigo_cnj,
        "descricao":           descricao,
        "valor_base_2016":     valor_base,
        "data_base":           DATA_BASE_CNJ,
        "data_calculo":        data_calculo,
        "indice":              "IPCA-E",
        "variacao_percentual": correcao["variacao_percentual"],
        "valor_atualizado":    valor_atualizado,
        "valor_limite_5x":     valor_limite_5x,
        "multiplicador_usado": multiplicador,
    }


# ---------------------------------------------------------------------- #
# CLI rápido para consulta                                                #
# ---------------------------------------------------------------------- #

if __name__ == "__main__":
    import sys
    print("=== Tabela de Honorários CNJ — Res. 232/2016 (Contábil/Econômica) ===\n")
    data_ref = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().strftime("%d/%m/%Y")
    print(f"Data de referência: {data_ref}\n")
    for cod in TABELA_CNJ_CONTABIL:
        h = calcular_honorarios(codigo_cnj=cod, data_calculo=data_ref)
        print(f"  [{cod}] {h['descricao'][:65]}")
        print(f"        Base 2016: R$ {h['valor_base_2016']:.2f} | "
              f"Atualizado: R$ {h['valor_atualizado']:.2f} | "
              f"Limite 5×: R$ {h['valor_limite_5x']:.2f}")
        print()
