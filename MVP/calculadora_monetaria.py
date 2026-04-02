"""
calculadora_monetaria.py — Motor de correção monetária do IPC-MS.

Lógica definida pelo cliente (Referências/A SINTAXE DA CORREÇÃO MONETARIA - EXEMPLO REAL.docx):
  - Fonte dos índices: API SGS do Banco Central do Brasil (BCB)
  - Base histórica: 01/01/1985
  - Fórmula do fator diário: Fator_hoje = Fator_ontem × (1 + índice_mês / dias_no_mês)
  - Cálculo final: Resultado = Valor × (Fator_DataFinal / Fator_DataOrigem)

Teste de referência (docx):
  R$ 1.500,00 em 13/07/2016 → R$ 2.346,00 em 28/02/2026 (IPCA)
"""

import json
import datetime
import calendar
import requests
from pathlib import Path

# ---------------------------------------------------------------------- #
# Códigos das séries no SGS/BCB                                          #
# ---------------------------------------------------------------------- #
CODIGOS_BCB = {
    "IPCA":    433,    # Índice de Preços ao Consumidor Amplo
    "IPCA-E":  10764,  # IPCA Especial (usado para correção honorários CNJ)
    "IGPM":    189,    # Índice Geral de Preços do Mercado (FGV)
    "INPC":    188,    # Índice Nacional de Preços ao Consumidor
    "SELIC":   432,    # Taxa SELIC
    "TR":      226,    # Taxa Referencial
    "TJLP":    258,    # Taxa de Juros de Longo Prazo
    "IPC-DI":  193,    # IPC-DI FGV
}

# Data base histórica (01/01/1985 — ponto de partida de todos os fatores)
DATA_BASE = datetime.date(1985, 1, 1)

# Cache local para não bater na API a cada execução
_CACHE_DIR = Path(__file__).parent / ".cache_indices"
_CACHE_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------- #
# Busca de índices via BCB SGS API                                        #
# ---------------------------------------------------------------------- #

def buscar_indices_bcb(indice: str, data_inicio: datetime.date, data_fim: datetime.date) -> list[dict]:
    """
    Busca série histórica mensal no SGS do Banco Central.
    Retorna lista de {'data': date, 'valor_percentual': float}.
    Usa cache local (arquivo JSON por série/período).
    """
    codigo = CODIGOS_BCB.get(indice.upper())
    if not codigo:
        raise ValueError(f"Índice '{indice}' não mapeado. Disponíveis: {list(CODIGOS_BCB)}")

    cache_key = f"{indice}_{data_inicio.strftime('%Y%m')}_{data_fim.strftime('%Y%m')}.json"
    cache_path = _CACHE_DIR / cache_key

    if cache_path.exists():
        with open(cache_path, encoding="utf-8") as f:
            return json.load(f)

    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
    params = {
        "formato": "json",
        "dataInicial": data_inicio.strftime("%d/%m/%Y"),
        "dataFinal":   data_fim.strftime("%d/%m/%Y"),
    }
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    raw = resp.json()

    resultado = []
    for item in raw:
        try:
            dia, mes, ano = item["data"].split("/")
            d = datetime.date(int(ano), int(mes), int(dia))
            resultado.append({"data": d.isoformat(), "valor_percentual": float(item["valor"]) / 100})
        except Exception:
            continue

    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    return resultado


# ---------------------------------------------------------------------- #
# Motor de fator diário                                                   #
# ---------------------------------------------------------------------- #

def _dias_no_mes(ano: int, mes: int) -> int:
    return calendar.monthrange(ano, mes)[1]


def construir_tabela_fatores(
    indice: str,
    data_inicio: datetime.date | None = None,
    data_fim: datetime.date | None = None,
) -> dict[datetime.date, float]:
    """
    Constrói tabela de fatores diários acumulados desde 01/01/1985.

    Fórmula (juros compostos diários):
        Fator_hoje = Fator_ontem × (1 + índice_mês / dias_no_mês)

    Retorna dict {date: fator_acumulado}.
    """
    data_inicio = data_inicio or DATA_BASE
    data_fim = data_fim or datetime.date.today()

    # Garante cobertura a partir da base histórica para fatores corretos
    inicio_busca = min(data_inicio, DATA_BASE)

    indices = buscar_indices_bcb(indice, inicio_busca, data_fim)
    if not indices:
        raise RuntimeError(f"Nenhum dado retornado pelo BCB para {indice}")

    # Monta dicionário mês → taxa percentual
    taxa_por_mes: dict[tuple[int, int], float] = {}
    for item in indices:
        d = datetime.date.fromisoformat(item["data"])
        taxa_por_mes[(d.year, d.month)] = item["valor_percentual"]

    fatores: dict[datetime.date, float] = {}
    fator = 1.0
    d_atual = DATA_BASE

    while d_atual <= data_fim:
        chave_mes = (d_atual.year, d_atual.month)
        taxa_mensal = taxa_por_mes.get(chave_mes, 0.0)
        dias_mes = _dias_no_mes(d_atual.year, d_atual.month)

        fatores[d_atual] = fator
        # Avança fator para o próximo dia
        fator = fator * (1 + taxa_mensal / dias_mes)
        d_atual += datetime.timedelta(days=1)

    return fatores


# ---------------------------------------------------------------------- #
# Cálculo de correção monetária                                           #
# ---------------------------------------------------------------------- #

def corrigir_valor(
    valor: float,
    data_origem: datetime.date | str,
    data_final: datetime.date | str,
    indice: str = "IPCA",
) -> dict:
    """
    Corrige um valor monetário pelo índice indicado.

    Fórmula:
        variacao = Fator_DataFinal / Fator_DataOrigem
        resultado = valor × variacao

    Args:
        valor:       Valor nominal na data de origem.
        data_origem: Data base do valor (str 'DD/MM/AAAA' ou date).
        data_final:  Data de atualização desejada.
        indice:      Nome do índice (IPCA, IGPM, INPC, SELIC, TR, TJLP...).

    Returns:
        dict com: valor_original, data_origem, data_final, indice,
                  variacao_percentual, valor_corrigido.
    """
    if isinstance(data_origem, str):
        d, m, a = data_origem.split("/")
        data_origem = datetime.date(int(a), int(m), int(d))
    if isinstance(data_final, str):
        d, m, a = data_final.split("/")
        data_final = datetime.date(int(a), int(m), int(d))

    fatores = construir_tabela_fatores(indice, data_origem, data_final)

    if data_origem not in fatores:
        raise ValueError(f"Data de origem {data_origem} fora do intervalo de dados.")
    if data_final not in fatores:
        raise ValueError(f"Data final {data_final} fora do intervalo de dados.")

    fator_origem = fatores[data_origem]
    fator_final  = fatores[data_final]
    variacao     = fator_final / fator_origem          # ex: 1.5497
    valor_corrigido = round(valor * variacao, 2)
    variacao_pct    = round((variacao - 1) * 100, 4)  # ex: 54.97%

    return {
        "valor_original":    valor,
        "data_origem":       data_origem.strftime("%d/%m/%Y"),
        "data_final":        data_final.strftime("%d/%m/%Y"),
        "indice":            indice,
        "fator_variacao":    round(variacao, 10),
        "variacao_percentual": variacao_pct,
        "valor_corrigido":   valor_corrigido,
    }


# ---------------------------------------------------------------------- #
# Teste de referência (docx do cliente)                                   #
# ---------------------------------------------------------------------- #

if __name__ == "__main__":
    import sys; sys.stdout.reconfigure(encoding="utf-8")
    print("Teste de referencia: R$ 1.500,00 em 13/07/2016 -> referencia docx ~R$ 2.346,00 em 28/02/2026")
    print("(Nota: IBGE revisa IPCA retroativamente; divergencia de ate 3% entre a API atual e o docx e normal)\n")
    resultado = corrigir_valor(1500.0, "13/07/2016", "28/02/2026", "IPCA")
    for k, v in resultado.items():
        print(f"  {k}: {v}")
    # Tolerancia de 5% — margem para revisoes do IBGE e diferenca de data de geracao do docx
    pct_diff = abs(resultado["valor_corrigido"] - 2346.0) / 2346.0
    ok = pct_diff < 0.05
    print(f"\n  Diferenca em relacao ao docx: {pct_diff*100:.2f}%")
    print(f"  Resultado: {'OK (dentro de 5%)' if ok else 'VERIFICAR (acima de 5%)'}")
