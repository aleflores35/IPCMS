"""
calculador_m6.py — Cálculos para Contrato Bancário (M6a / M6b / M6c).

Lógica:
  Para cada parcela do contrato, compara:
    A — parcela contratada (banco cobrou, com taxa contratual)
    B — parcela recalculada (com taxa determinada judicialmente)

  Considera atrasos: dias entre vencimento e pagamento real.
  Acumula diferença parcela a parcela.

  Usa amortização pela Tabela Price (sistema francês).
"""

from datetime import date, datetime
import math


def _parse_pct(valor) -> float | None:
    if valor is None:
        return None
    if isinstance(valor, float):
        return valor if valor < 1 else valor / 100
    import re
    s = str(valor).lower()
    m = re.search(r"([\d]+[.,]?[\d]*)", s)
    if not m:
        return None
    num = float(m.group(1).replace(",", "."))
    if "a.a" in s or "ao ano" in s:
        num = num / 100
        return (1 + num) ** (1/12) - 1
    return num / 100 if num > 1 else num


def _parse_float(valor) -> float | None:
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    s = str(valor).replace("R$", "").replace(".", "").replace(",", ".").strip()
    try:
        return float(s)
    except ValueError:
        return None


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


def _dias_entre(d1: date, d2: date) -> int:
    return max(0, (d2 - d1).days)


def _parcela_price(pv: float, taxa: float, n: int) -> float:
    """Calcula parcela pelo sistema Price (PMT)."""
    if taxa == 0:
        return pv / n
    return pv * (taxa * (1 + taxa) ** n) / ((1 + taxa) ** n - 1)


def calcular_m6a(dados: dict) -> dict:
    """
    M6a — Auditoria de Conformidade Contratual.

    Não há recálculo de parcelas: o perito audita se o banco aplicou
    os parâmetros do próprio contrato e compara com a taxa BACEN.
    Retorna os dados organizados para preencher o template M6a.
    """
    avisos = []

    saldo = _parse_float(dados.get("saldo_devedor"))
    if saldo is None:
        avisos.append("Saldo devedor não identificado. Informe manualmente.")
        saldo = 0.0

    taxa_banco  = _parse_pct(dados.get("juros_remuneratorios"))
    taxa_mora   = _parse_pct(dados.get("juros_moratorios"))
    taxa_bacen  = dados.get("taxa_mercado_bacen")  # texto livre (ex: "34,56% ao ano")

    if taxa_banco is None:
        avisos.append("Taxa de juros remuneratórios contratual não identificada.")

    return {
        "modelo":              "M6a",
        "saldo_devedor":       saldo,
        "taxa_banco":          taxa_banco,
        "taxa_mora":           taxa_mora,
        "taxa_bacen":          taxa_bacen,
        "numero_contrato":     dados.get("numero_contrato"),
        "tipo_contrato":       dados.get("tipo_contrato"),
        "data_emissao":        dados.get("data_emissao_contrato"),
        "data_saldo":          dados.get("data_saldo"),
        "conclusao_texto":     dados.get("conclusao_texto"),
        "analise_saldo":       dados.get("analise_saldo_devedor"),
        "avisos":              avisos,
        # M6a não gera planilha de parcelas — perito usa Demonstrativo do banco
        "planilha":            [],
    }


def calcular_m6(dados: dict) -> dict:
    """
    Cálculos para contrato bancário (M6a/M6b/M6c).

    Campos esperados em dados:
      valor_financiado        — valor do empréstimo (R$)
      taxa_juros_contratual   — taxa contratada (% a.m. ou a.a.)
      taxa_juros_determinada  — taxa fixada na decisão judicial
      num_parcelas            — número de parcelas
      data_inicio_contrato    — data da 1ª parcela
      pagamentos              — lista [{data_pagamento, valor_pago}] (opcional)
      juros_moratorios        — taxa mora por atraso (default 0,033% a.d.)
    """
    avisos = []

    pv          = _parse_float(dados.get("valor_financiado"))
    taxa_banco  = _parse_pct(dados.get("taxa_juros_contratual"))
    taxa_det    = _parse_pct(dados.get("taxa_juros_determinada") or dados.get("juros_remuneratorios"))
    n           = _parse_float(dados.get("num_parcelas"))
    data_ini    = _parse_date(dados.get("data_inicio_contrato") or dados.get("data_base"))
    pagamentos  = dados.get("pagamentos") or []
    taxa_mora   = _parse_pct(dados.get("juros_moratorios")) or 0.00033   # 0,033% a.d. = 1% a.m.

    # Validações com defaults
    if pv is None:
        avisos.append("Valor financiado não identificado. Insira manualmente.")
        pv = 0.0
    if taxa_banco is None:
        avisos.append("Taxa contratual não identificada. Usando 3% a.m. como exemplo.")
        taxa_banco = 0.03
    if taxa_det is None:
        avisos.append("Taxa determinada judicialmente não identificada. Usando 12% a.a.")
        taxa_det = (1.12) ** (1/12) - 1
    if n is None:
        avisos.append("Número de parcelas não identificado. Insira manualmente.")
        n = 24
    else:
        n = int(n)
    if data_ini is None:
        avisos.append("Data de início do contrato não identificada.")
        data_ini = date.today()

    # Parcelas originais (banco) e recalculadas
    pmt_banco = _parcela_price(pv, taxa_banco, n)
    pmt_det   = _parcela_price(pv, taxa_det, n)

    # Gera tabela parcela a parcela
    from dateutil.relativedelta import relativedelta

    linhas = []
    saldo_banco  = pv
    saldo_det    = pv
    diferenca_acum = 0.0

    for i in range(1, n + 1):
        vencimento = data_ini + relativedelta(months=i - 1)

        # Pagamento real (se informado)
        pgto = pagamentos[i - 1] if i <= len(pagamentos) else {}
        data_pgto  = _parse_date(pgto.get("data_pagamento")) or vencimento
        valor_pago = _parse_float(pgto.get("valor_pago"))

        # Dias de atraso
        atraso = max(0, _dias_entre(vencimento, data_pgto))

        # Juros moratórios por atraso (sobre parcela banco)
        mora_banco = pmt_banco * taxa_mora * atraso

        # Parcela devida real (banco)
        parcela_devida_banco = pmt_banco + mora_banco

        # Juros moratórios (sobre parcela recalculada)
        mora_det = pmt_det * taxa_mora * atraso
        parcela_devida_det = pmt_det + mora_det

        # Saldos residuais (Price)
        juros_banco = saldo_banco * taxa_banco
        amort_banco = pmt_banco - juros_banco
        saldo_banco = max(0, saldo_banco - amort_banco)

        juros_det  = saldo_det * taxa_det
        amort_det  = pmt_det - juros_det
        saldo_det  = max(0, saldo_det - amort_det)

        # Diferença desta parcela
        dif_parcela = parcela_devida_banco - parcela_devida_det
        diferenca_acum += dif_parcela

        linhas.append({
            "num_parcela":          i,
            "vencimento":           vencimento,
            "data_pagamento":       data_pgto,
            "dias_atraso":          atraso,
            "pmt_banco":            round(pmt_banco, 2),
            "mora_banco":           round(mora_banco, 2),
            "parcela_devida_banco": round(parcela_devida_banco, 2),
            "valor_pago":           round(valor_pago, 2) if valor_pago else None,
            "pmt_det":              round(pmt_det, 2),
            "mora_det":             round(mora_det, 2),
            "parcela_devida_det":   round(parcela_devida_det, 2),
            "saldo_banco":          round(saldo_banco, 2),
            "saldo_det":            round(saldo_det, 2),
            "diferenca":            round(dif_parcela, 2),
            "diferenca_acum":       round(diferenca_acum, 2),
        })

    total_banco = sum(l["parcela_devida_banco"] for l in linhas)
    total_det   = sum(l["parcela_devida_det"]   for l in linhas)
    diferenca_total = round(total_banco - total_det, 2)

    return {
        "modelo":            "M6",
        "valor_financiado":  pv,
        "taxa_banco":        taxa_banco,
        "taxa_determinada":  taxa_det,
        "num_parcelas":      n,
        "pmt_banco":         round(pmt_banco, 2),
        "pmt_determinado":   round(pmt_det, 2),
        "linhas":            linhas,
        "total_banco":       round(total_banco, 2),
        "total_determinado": round(total_det, 2),
        "diferenca_total":   diferenca_total,
        "avisos":            avisos,
    }
