"""
calculador_m1.py — Cálculos para Poupança / Plano Verão (M1).

Lógica:
  1. Diferença na correção de janeiro/fevereiro de 1989:
       banco aplicou TR/IRP (~22,36%)
       deveria ter aplicado IPC (~42,72%)
       diferença = saldo_base × (pct_correto - pct_banco)

  2. Essa diferença é corrigida mês a mês pelo INPC desde a data-base
     até a data do laudo.

  3. Acrescenta juros remuneratórios de 0,50% ao mês (compostos) sobre
     o saldo corrigido.

  4. Juros moratórios de 1% ao mês (simples) calculados desde a data
     da citação até a data do laudo.

Saída (dict):
  diferenca_base       — diferença apurada na data-base (R$)
  planilha             — lista de linhas mensais para o Excel
  total_corrigido      — valor atualizado total na data do cálculo
  total_juros_mora     — juros moratórios acumulados
  total_final          — total_corrigido + total_juros_mora
"""

from datetime import date, datetime
from indices_historicos import listar_inpc

# Reformas monetárias brasileiras — divisores aplicados ao saldo
# Fonte: verificado nas planilhas reais do IPC-MS (L2019.277)
REFORMAS_MONETARIAS = {
    # (ano, mes): divisor aplicado NO mês, antes do cálculo do período
    (1993, 8): 1_000.0,       # Cruzeiro → Cruzeiro Real (ago/1993)
    (1994, 7): 2_750.0,       # Cruzeiro Real → Real via URV (jul/1994)
}


# Juros remuneratórios padrão (caso não venha da sentença)
JUROS_REMUNERATORIOS_DEFAULT = 0.005   # 0,50% a.m.
JUROS_MORATORIOS_DEFAULT     = 0.01    # 1% a.m. simples


def _parse_pct(valor) -> float | None:
    """
    Converte percentual para decimal.
    '42,72%' → 0.4272  |  '42.72' → 0.4272  |  '0.5%' → 0.005
    '0.4272' → 0.4272  |  0.005 → 0.005  |  0.5 → 0.005
    Regra: se o valor (já sem %) for > 1 OU a string original tinha '%', divide por 100.
    """
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        v = float(valor)
        return v / 100 if v > 1 else v
    s = str(valor).strip()
    tinha_pct = "%" in s
    s = s.replace("%", "").replace(",", ".").strip()
    try:
        v = float(s)
        # Divide por 100 se: tinha símbolo % OU valor é > 1 (ex: '42.72')
        return v / 100 if (tinha_pct or v > 1) else v
    except ValueError:
        return None


def _parse_date(valor) -> date | None:
    """Converte string de data para date."""
    if valor is None:
        return None
    if isinstance(valor, date):
        return valor
    formatos = ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%Y", "%Y/%m"]
    for fmt in formatos:
        try:
            return datetime.strptime(str(valor).strip(), fmt).date()
        except ValueError:
            continue
    return None


def calcular_m1(dados: dict, data_calculo: date | None = None) -> dict:
    """
    Executa os cálculos para M1 — Poupança / Plano Verão.

    Args:
        dados:          dict do extrator com campos da sentença
        data_calculo:   data do laudo (default = hoje)

    Returns:
        dict com resultados e planilha linha a linha
    """
    if data_calculo is None:
        data_calculo = date.today()

    # ── Parâmetros da sentença ────────────────────────────────────────────────
    pct_banco    = _parse_pct(dados.get("indice_aplicado"))
    pct_correto  = _parse_pct(dados.get("indice_correto"))
    saldo_base   = _parse_saldo(dados.get("saldo_base") or dados.get("SALDO_BASE"))
    data_base_s  = dados.get("data_base") or dados.get("mes_referencia")
    data_cit_s   = dados.get("data_citacao")

    juros_rem  = _parse_pct(dados.get("juros_remuneratorios")) or JUROS_REMUNERATORIOS_DEFAULT
    juros_mora = _parse_pct(dados.get("juros_moratorios"))     or JUROS_MORATORIOS_DEFAULT

    # Data-base default: 14/02/1989 (Plano Verão)
    data_base = _parse_date(data_base_s) or date(1989, 2, 14)
    data_cit  = _parse_date(data_cit_s)

    avisos = []

    # ── Validações ────────────────────────────────────────────────────────────
    if saldo_base is None:
        avisos.append(
            "SALDO_BASE não informado — insira manualmente o saldo "
            "da conta poupança na data de referência."
        )
        saldo_base = 0.0

    if pct_banco is None:
        avisos.append(
            "Percentual aplicado pelo banco não identificado. "
            "Valor default: 22,36% (TR jan/fev 1989)."
        )
        pct_banco = 0.2236

    if pct_correto is None:
        avisos.append(
            "Percentual correto (IPC) não identificado. "
            "Valor default: 42,72% (IPC fev/1989)."
        )
        pct_correto = 0.4272

    # ── 1. Diferença na data-base ─────────────────────────────────────────────
    # Inclui tanto a diferença de correção quanto a diferença de juros
    # remuneratórios do 1º período. Fórmula verificada na planilha real:
    #   saldo_correto  = saldo × (1 + pct_correto) × (1 + juros_rem)
    #   saldo_banco    = saldo × (1 + pct_banco)   × (1 + juros_rem)
    #   diferença      = saldo × (pct_correto - pct_banco) × (1 + juros_rem)
    diferenca_base = saldo_base * (pct_correto - pct_banco) * (1 + juros_rem)

    # ── 2. Correção mensal pelo INPC + juros remuneratórios ──────────────────
    # Conforme planilhas reais do IPC-MS (L2019.277):
    #   - INPC proporcional pelos dias restantes no 1º mês
    #   - Juros remuneratórios: 0,5% a.m. proporcional pelos dias do período
    #   - A partir do 2º mês: INPC cheio + juros cheios mensais
    #   - Cada mês: saldo_novo = saldo_ant + correcao + juros
    import calendar

    inicio = date(data_base.year, data_base.month, 1)
    indices_mensais = listar_inpc(inicio, data_calculo)

    saldo_atual = diferenca_base
    planilha = []

    for i, (d, inpc) in enumerate(indices_mensais):
        dias_mes = calendar.monthrange(d.year, d.month)[1]

        if i == 0 and data_base.day > 1:
            # Primeiro período parcial: de data_base até o último dia do mês
            # INPC: proporcional pelos dias RESTANTES sem contar o dia-base
            #   Ex: fev/89 (28 dias), data_base=14 → (28-14)/28 = 14/28 = 0.5
            # Juros: proporcional pelos dias INCLUINDO o dia-base
            #   Ex: fev/89 → (28-14+1)/28 = 15/28  (verificado na planilha real L2019.277)
            inpc_proporcional  = inpc * (dias_mes - data_base.day) / dias_mes
            taxa_juros_periodo = juros_rem * (dias_mes - data_base.day + 1) / dias_mes
        else:
            inpc_proporcional  = inpc
            # Meses completos: exatamente 0,5% a.m. (independente dos dias)
            taxa_juros_periodo = juros_rem

        # Aplica reforma monetária antes do cálculo (se houver neste mês)
        divisor = REFORMAS_MONETARIAS.get((d.year, d.month))
        if divisor:
            saldo_atual /= divisor

        saldo_anterior = saldo_atual
        correcao = saldo_anterior * inpc_proporcional
        # Juros são calculados sobre o saldo JÁ corrigido neste mês
        juros_r  = (saldo_anterior + correcao) * taxa_juros_periodo
        saldo_atual = saldo_anterior + correcao + juros_r

        planilha.append({
            "data":                 d,
            "saldo_anterior":       round(saldo_anterior, 4),
            "inpc":                 round(inpc_proporcional, 6),
            "correcao":             round(correcao, 4),
            "juros_remuneratorios": round(juros_r, 4),
            "saldo_atualizado":     round(saldo_atual, 4),
        })

    total_corrigido = round(saldo_atual, 2)

    # ── 3. Juros moratórios ───────────────────────────────────────────────────
    total_juros_mora = 0.0
    if data_cit:
        meses_mora = (
            (data_calculo.year - data_cit.year) * 12
            + (data_calculo.month - data_cit.month)
        )
        meses_mora = max(0, meses_mora)
        total_juros_mora = round(total_corrigido * juros_mora * meses_mora, 2)

    total_final = round(total_corrigido + total_juros_mora, 2)

    return {
        # Parâmetros usados
        "saldo_base":         round(saldo_base, 4),
        "pct_banco":          round(pct_banco, 6),
        "pct_correto":        round(pct_correto, 6),
        "data_base":          data_base,
        "data_calculo":       data_calculo,
        "data_citacao":       data_cit,
        "juros_remuneratorios": juros_rem,
        "juros_moratorios":   juros_mora,
        # Resultados
        "diferenca_base":     round(diferenca_base, 4),
        "total_corrigido":    total_corrigido,
        "total_juros_mora":   total_juros_mora,
        "total_final":        total_final,
        # Planilha linha a linha
        "planilha":           planilha,
        # Meta
        "modelo":             "M1",
        "avisos":             avisos,
        "indices_disponiveis": len(planilha),
    }


def _parse_saldo(valor) -> float | None:
    """Converte string monetária para float."""
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    s = str(valor).replace("R$", "").replace(".", "").replace(",", ".").strip()
    try:
        return float(s)
    except ValueError:
        return None
