"""
calculador_m5.py — Cálculos para Securitização de Dívida Rural (M5).

Legislação de referência:
  - Lei 9.138/95 — Programa de Securitização de Dívidas de Produtores Rurais (PESA)
  - Resolução BACEN 2.471/98 — normas operacionais PESA
  - MP 2.196-3/2001 — RECOOP (recuperação de cooperativas agropecuárias)
  - Lei 11.322/06 — renegociação adicional de dívidas securitizadas

Lógica:
  A dívida securitizada foi renegociada com a União/BNDES em condições especiais.
  O litígio geralmente envolve cobranças indevidas do banco agente após a
  securitização: encargos sobre a parcela ainda no banco vs parcela já securitizada,
  aplicação de índices incorretos (IPC-DI vs IGPM, etc.) ou capitalização indevida.

  Este calculador opera em MODO MANUAL: gera a estrutura da planilha com os
  parâmetros extraídos do processo para que o perito preencha as colunas
  de valores reais de cada parcela.

  Estrutura da planilha:
    ANEXO 01 — Parcelas conforme banco (valores cobrados)
    ANEXO 02 — Parcelas conforme PESA/RECOOP (valores devidos)
    ANEXO 03 — Diferença apurada (ANEXO 01 − ANEXO 02)

Saída (dict):
  modo           — "manual"
  modelo         — "M5"
  parametros     — dict com dados extraídos
  planilha       — lista de competências/parcelas
  avisos         — alertas para o perito
"""

from datetime import date, datetime
from dateutil.relativedelta import relativedelta
import re


# Índices admitidos pela legislação PESA para correção das parcelas securitizadas
INDICES_PESA_VALIDOS = ["IGPM", "IGP-M", "IPCA", "INPC", "TR", "IPC-DI"]

# Taxa de juros máxima permitida pelo PESA sobre dívidas securitizadas
# (Res. BACEN 2.471/98 e Lei 9.138/95 art. 5º)
TAXA_JUROS_MAXIMA_PESA_AA = 0.03   # 3% a.a. sobre parcela securitizada


def _parse_date(valor) -> date | None:
    if valor is None:
        return None
    if isinstance(valor, date):
        return valor
    s = str(valor).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%m/%Y", "%Y-%m"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    # "mm/aaaa" sem dia
    m = re.match(r"(\d{1,2})[/\-](\d{4})", s)
    if m:
        return date(int(m.group(2)), int(m.group(1)), 1)
    return None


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


def _parse_int(valor) -> int | None:
    if valor is None:
        return None
    if isinstance(valor, int):
        return valor
    try:
        return int(str(valor).strip())
    except (ValueError, TypeError):
        return None


def calcular_m5(dados: dict, data_calculo: date | None = None) -> dict:
    """
    Monta estrutura de planilha M5 — Securitização PESA/RECOOP.

    Parâmetros esperados em dados:
        data_securitizacao      — data da securitização da dívida
        valor_securitizado      — saldo renegociado (R$)
        num_parcelas_pesa       — número de parcelas da securitização
        indice_pesa             — índice de correção pactuado (ex: "IGP-M")
        taxa_juros_pesa         — taxa de juros sobre parcela securitizada
        data_primeira_parcela   — vencimento da 1ª parcela
        programa                — "PESA" ou "RECOOP"
        numero_contrato         — número do contrato de securitização
        banco_agente            — banco responsável pela administração

    Returns:
        dict com modo="manual" e planilha de parcelas para preenchimento
    """
    if data_calculo is None:
        data_calculo = date.today()

    avisos = []

    # --- Extração de parâmetros ---
    programa         = dados.get("programa_securitizacao") or dados.get("programa") or "PESA"
    numero_contrato  = dados.get("numero_contrato_pesa") or dados.get("numero_contrato")
    banco_agente     = dados.get("banco_agente") or dados.get("banco") or dados.get("requerido_nome")
    valor_sec        = _parse_float(dados.get("valor_securitizado") or dados.get("SALDO_BASE"))
    data_sec         = _parse_date(dados.get("data_securitizacao") or dados.get("data_base"))
    data_prim        = _parse_date(dados.get("data_primeira_parcela") or dados.get("data_citacao"))
    num_parcelas     = _parse_int(dados.get("num_parcelas_pesa") or dados.get("num_parcelas"))
    indice           = (dados.get("indice_pesa") or dados.get("indice_correto") or "IGP-M").upper()
    taxa_juros_str   = dados.get("taxa_juros_pesa") or dados.get("juros_remuneratorios")
    indice_banco_str = dados.get("indice_aplicado") or dados.get("indice_incorreto")
    taxa_banco_str   = dados.get("taxa_juros_banco") or dados.get("taxa_juros_contratual")

    # Avisos por campo ausente
    if valor_sec is None:
        avisos.append("Valor securitizado nao identificado — preencha manualmente na planilha.")
        valor_sec = 0.0

    if data_sec is None:
        avisos.append("Data da securitizacao nao identificada — preencha manualmente.")
        data_sec = date(1995, 1, 1)   # PESA iniciou em 1995

    if data_prim is None:
        avisos.append(
            "Data da 1a parcela nao identificada — a data de inicio das parcelas "
            "consta no contrato de securitizacao. Insira manualmente."
        )
        data_prim = data_sec

    if num_parcelas is None:
        avisos.append(
            "Numero de parcelas PESA nao identificado. "
            "Conforme Lei 9.138/95 o prazo maximo e 20 anos (240 parcelas mensais). "
            "Verifique o contrato e insira manualmente."
        )
        num_parcelas = 240   # maximo legal

    if indice not in [i.upper() for i in INDICES_PESA_VALIDOS]:
        avisos.append(
            f"Indice '{indice}' pode nao ser admitido pelo PESA/RECOOP. "
            f"Indices validos: {', '.join(INDICES_PESA_VALIDOS)}. Confirme com o contrato."
        )

    if not taxa_juros_str:
        avisos.append(
            "Taxa de juros PESA nao identificada. "
            "Conforme Lei 9.138/95 art. 5o o maximo e 3% a.a. sobre parcela securitizada. "
            "Usando 3% a.a. como referencia."
        )

    if not indice_banco_str:
        avisos.append(
            "Indice aplicado pelo banco nao identificado nos autos — "
            "verifique extratos e insira manualmente."
        )

    # Gera estrutura mensal (uma linha por parcela)
    planilha = []
    competencia = data_prim
    for i in range(1, num_parcelas + 1):
        planilha.append({
            "parcela":              i,
            "vencimento":          competencia.strftime("%d/%m/%Y"),
            # COLUNA A — banco
            "valor_cobrado_banco":  "",     # perito insere do extrato
            "indice_banco":         indice_banco_str or "",
            "taxa_juros_banco":     taxa_banco_str or "",
            # COLUNA B — PESA/RECOOP correto
            "indice_pesa":          indice,
            "fator_correcao_pesa":  "",     # perito ou sistema calcula
            "juros_3pct_aa":        f"{TAXA_JUROS_MAXIMA_PESA_AA * 100:.2f}% a.a.",
            "valor_devido_pesa":    "",     # perito calcula
            # Diferença
            "diferenca":            "",     # cobrado - devido
        })
        competencia += relativedelta(months=1)

    total_competencias = len(planilha)

    avisos.append(
        f"Planilha PESA/RECOOP gerada com {total_competencias} parcelas "
        f"({data_prim.strftime('%m/%Y')} a {competencia.strftime('%m/%Y')}). "
        "Preencha os valores cobrados pelo banco (Coluna A) conforme extratos nos autos. "
        "Coluna B sera calculada com base nos parametros do programa."
    )
    avisos.append(
        "ATENCAO: Verifique se ha parcelas que foram pagas diretamente a Uniao "
        "(securitizacao direta) vs parcelas ainda geridas pelo banco agente — "
        "estas tem tratamentos contabeis diferentes."
    )

    return {
        "modo":   "manual",
        "modelo": "M5",
        "parametros": {
            "programa":          programa,
            "numero_contrato":   numero_contrato,
            "banco_agente":      banco_agente,
            "data_securitizacao": data_sec.isoformat() if data_sec else None,
            "valor_securitizado": valor_sec,
            "num_parcelas":      num_parcelas,
            "data_primeira_parcela": data_prim.isoformat() if data_prim else None,
            "indice_pesa":       indice,
            "taxa_juros_maxima_pesa": f"{TAXA_JUROS_MAXIMA_PESA_AA * 100:.0f}% a.a. (Lei 9.138/95)",
            "indice_banco":      indice_banco_str,
            "taxa_juros_banco":  taxa_banco_str,
        },
        "planilha":        planilha,
        "total_cobrado":   0.0,    # perito preenche
        "total_devido":    0.0,    # perito preenche
        "diferenca_total": 0.0,    # calculado após preenchimento
        "avisos":          avisos,
    }
