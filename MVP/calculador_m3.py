"""
calculador_m3.py — Cálculos para Cédula Rural (M3 — Collor / M4 — Revisão).

Lógica (estrutura dois-colunas, idêntica às planilhas reais do IPC-MS):

  Para cada lançamento do extrato bancário, calculamos em paralelo:
    COLUNA A — o que o banco cobrou (conforme extratos nos autos)
    COLUNA B — o que deveria ter sido cobrado (parâmetros da decisão)

  Ao final, a diferença é:
    saldo_banco - saldo_recalculo

  Parâmetros-chave vindos da decisão judicial:
    - indice_correcao: qual índice de correção monetária (IRP, INPC, IGPM...)
    - taxa_juros_mensal: % de juros remuneratórios por mês
    - capitalizacao: "mensal" ou "simples"

Saída (dict):
  operacoes     — lista de operações calculadas
  total_banco   — saldo devedor conforme banco
  total_correto — saldo devedor conforme recálculo
  diferenca     — total_banco - total_correto (favorável ao requerente se > 0)
"""

from datetime import date, datetime
from indices_historicos import get_indice, listar_inpc


def _parse_pct(valor) -> float | None:
    """Converte '12% a.a.', '1,40% a.m.', 0.014 → decimal mensal."""
    if valor is None:
        return None
    if isinstance(valor, float):
        return valor if valor < 1 else valor / 100
    s = str(valor).lower()
    # Extrai número
    import re
    m = re.search(r"([\d]+[.,]?[\d]*)", s)
    if not m:
        return None
    num = float(m.group(1).replace(",", "."))
    # Verifica se é anual
    if "a.a" in s or "ao ano" in s or "% a.a" in s:
        num = num / 100
        return (1 + num) ** (1/12) - 1   # converte para mensal
    # Mensal
    return num / 100 if num > 1 else num


def _parse_date(valor) -> date | None:
    if valor is None:
        return None
    if isinstance(valor, date):
        return valor
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(str(valor).strip(), fmt).date()
        except ValueError:
            continue
    return None


def calcular_operacao(
    transacoes: list[dict],
    indice_correcao: str,
    taxa_juros_mensal: float,
    num_operacao: str = "?",
) -> dict:
    """
    Calcula uma única operação (cédula rural).

    Args:
        transacoes: lista de lançamentos do extrato, cada um com:
            {"data": date, "historico": str, "valor_banco": float, "saldo_banco": float}
        indice_correcao: "IRP", "INPC", "IGPM", "IPC", etc.
        taxa_juros_mensal: taxa % mensal do recálculo (decimal)
        num_operacao: número da operação para log

    Returns:
        dict com linhas comparadas e saldo final
    """
    linhas = []
    saldo_recalc = 0.0

    for lanc in transacoes:
        data    = _parse_date(lanc.get("data"))
        hist    = lanc.get("historico", "")
        val_b   = float(lanc.get("valor_banco", 0) or 0)
        saldo_b = float(lanc.get("saldo_banco", 0) or 0)

        if data is None:
            continue

        hist_upper = hist.upper()
        pct_aplicado_banco = float(lanc.get("percentual_banco", 0) or 0)

        # Recalcula o lançamento conforme o tipo
        if "CAPITAL" in hist_upper or "UTILIZACAO" in hist_upper:
            # Débito de capital: idêntico nos dois cenários
            val_recalc   = val_b
            saldo_recalc += val_recalc
            pct_recalc   = 0.0

        elif "CORRECAO" in hist_upper or "CORREÇÃO" in hist_upper:
            # Correção monetária: aplica índice determinado judicialmente
            indice_val = get_indice(indice_correcao, data.year, data.month)
            if indice_val is not None:
                val_recalc = saldo_recalc * indice_val
                pct_recalc = indice_val
            else:
                # fallback: usa o mesmo % do banco
                val_recalc = val_b
                pct_recalc = pct_aplicado_banco
            saldo_recalc += val_recalc

        elif "JUROS" in hist_upper:
            # Juros: aplica taxa determinada judicialmente
            # Calcula dias para taxa diária
            dias = int(lanc.get("dias_juros", 30) or 30)
            taxa_diaria = taxa_juros_mensal / 30
            val_recalc  = abs(saldo_recalc) * taxa_diaria * dias
            val_recalc  = -val_recalc   # é débito
            pct_recalc  = taxa_diaria * dias
            saldo_recalc += val_recalc

        elif "AMORTIZ" in hist_upper or "VALOR AMORTIZADO" in hist_upper:
            # Amortização: idêntica
            val_recalc   = val_b
            saldo_recalc += val_recalc
            pct_recalc   = 0.0

        else:
            # Outros lançamentos (seguros, PROAGRO, etc.): idênticos
            val_recalc   = val_b
            saldo_recalc += val_recalc
            pct_recalc   = 0.0

        linhas.append({
            "data":              data,
            "historico":         hist,
            "valor_banco":       round(val_b, 2),
            "saldo_banco":       round(saldo_b, 2),
            "pct_banco":         round(pct_aplicado_banco, 6),
            "valor_recalc":      round(val_recalc, 2),
            "saldo_recalc":      round(saldo_recalc, 2),
            "pct_recalc":        round(pct_recalc, 6),
            "diferenca_linha":   round(saldo_b - saldo_recalc, 2),
        })

    saldo_banco_final = linhas[-1]["saldo_banco"] if linhas else 0.0
    diferenca = round(saldo_banco_final - saldo_recalc, 2)

    return {
        "num_operacao":       num_operacao,
        "linhas":             linhas,
        "saldo_banco_final":  round(saldo_banco_final, 2),
        "saldo_recalc_final": round(saldo_recalc, 2),
        "diferenca":          diferenca,
        "favoravel_requerente": diferenca > 0,
    }


def calcular_m3(dados: dict) -> dict:
    """
    Orquestra os cálculos M3/M4 para todas as operações do processo.

    Espera em dados:
        "operacoes_extrato": lista de operações, cada uma com
            {"num_operacao": str, "transacoes": list[dict], ...}
        "indice_correto": str (ex: "IPC", "IRP", "INPC")
        "taxa_juros_determinada" ou "juros_remuneratorios": str

    Returns:
        dict com lista de operações calculadas + totais
    """
    avisos = []

    operacoes_raw = dados.get("operacoes_extrato") or []
    indice = (dados.get("indice_correto") or "IRP").upper().strip()
    taxa_str = dados.get("taxa_juros_determinada") or dados.get("juros_remuneratorios")
    taxa = _parse_pct(taxa_str)

    if taxa is None:
        taxa = 0.009489   # 12% a.a. = 0,9489% a.m. (limite comum em cédulas rurais)
        avisos.append(
            "Taxa de juros não identificada na sentença. "
            "Usando 12% a.a. (0,9489% a.m.) como default."
        )

    if not operacoes_raw:
        avisos.append(
            "Transações do extrato não foram extraídas automaticamente. "
            "É necessário digitar os lançamentos manualmente na planilha."
        )

    operacoes_calc = []
    total_banco  = 0.0
    total_correto = 0.0

    for op in operacoes_raw:
        resultado = calcular_operacao(
            transacoes=op.get("transacoes", []),
            indice_correcao=indice,
            taxa_juros_mensal=taxa,
            num_operacao=op.get("num_operacao", "?"),
        )
        operacoes_calc.append(resultado)
        total_banco   += resultado["saldo_banco_final"]
        total_correto += resultado["saldo_recalc_final"]

    diferenca_total = round(total_banco - total_correto, 2)

    return {
        "modelo":          "M3",
        "indice_correcao": indice,
        "taxa_juros":      taxa,
        "operacoes":       operacoes_calc,
        "total_banco":     round(total_banco, 2),
        "total_correto":   round(total_correto, 2),
        "diferenca_total": diferenca_total,
        "avisos":          avisos,
    }


# M4 usa a mesma lógica — apenas o nome muda para o documento
def calcular_m4(dados: dict) -> dict:
    resultado = calcular_m3(dados)
    resultado["modelo"] = "M4"
    return resultado
