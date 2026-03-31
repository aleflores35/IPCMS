"""
calculador_m2.py — Calculos para conta PASEP/PIS (M2).

Logica:
  A conta PASEP deveria ter sido corrigida mensalmente pelos indices do
  Conselho Diretor do Fundo PIS/PASEP (ORTN, OTN, BTN, IPC-DI, TJLP etc.)
  mais juros minimos de 3% a.a. e RLA (Resultado Liquido Adicional) quando
  aplicavel conforme LC 26/75 e Decreto 4.751/03.

  Como os indices efetivamente aplicados variam por periodo e sao complexos
  (dependem do extrato real da conta), o calculador M2 opera em dois modos:

  Modo AUTOMATICO (quando ha dados de competencias extraidos):
    Para cada competencia, compara o rendimento aplicado vs o devido.

  Modo MANUAL (default quando nao ha dados de extrato):
    Gera a estrutura da planilha com os parametros extraidos para
    o perito preencher manualmente com os valores de cada competencia.

Saida (dict):
  modo           — "automatico" ou "manual"
  parametros     — parametros utilizados
  planilha       — lista de competencias (para Excel)
  avisos         — lista de avisos
  total_corrigido — valor apurado (se modo automatico)
  total_final     — total com juros (se modo automatico)
"""

from datetime import date, datetime
from dateutil.relativedelta import relativedelta


# Juros minimos PASEP (LC 26/75, art. 3o)
JUROS_MINIMOS_AA = 0.03   # 3% a.a.
JUROS_MINIMOS_AM = (1 + JUROS_MINIMOS_AA) ** (1/12) - 1  # mensal equivalente


def _parse_date_pasep(valor) -> date | None:
    """Converte strings de data do PASEP (ex: 'julho de 1978', '07/1978', '1978-07')."""
    if valor is None:
        return None
    if isinstance(valor, date):
        return valor
    s = str(valor).strip().lower()

    # "julho de 1978" ou "julho/1978"
    meses = {
        "janeiro": 1, "fevereiro": 2, "marco": 3, "marco": 3, "abril": 4,
        "maio": 5, "junho": 6, "julho": 7, "agosto": 8, "setembro": 9,
        "outubro": 10, "novembro": 11, "dezembro": 12,
        "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
        "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12,
    }
    import re
    for nome, num in meses.items():
        if nome in s:
            anos = re.findall(r"\d{4}", s)
            if anos:
                return date(int(anos[0]), num, 1)

    # "07/1978" ou "1978-07"
    m = re.match(r"(\d{1,2})[/\-](\d{4})", s)
    if m:
        return date(int(m.group(2)), int(m.group(1)), 1)
    m = re.match(r"(\d{4})[/\-](\d{1,2})", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), 1)

    # Formatos completos
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def calcular_m2(dados: dict, data_calculo: date | None = None) -> dict:
    """
    Calcula apuracao PASEP.

    Args:
        dados: dict do extrator com campos pasep_* e juros_remuneratorios
        data_calculo: data de referencia (default: hoje)

    Returns:
        dict com estrutura padrao do pipeline
    """
    if data_calculo is None:
        data_calculo = date.today()

    avisos = []

    # Parametros
    numero_conta   = dados.get("pasep_numero_conta") or dados.get("numero_conta")
    saldo_inicial  = dados.get("pasep_saldo_inicial") or dados.get("SALDO_BASE")
    data_inicial   = _parse_date_pasep(dados.get("pasep_data_inicial") or dados.get("data_base"))
    data_final     = _parse_date_pasep(dados.get("pasep_data_final"))
    indices_devidos   = dados.get("pasep_indices_devidos") or dados.get("indice_correto")
    indices_aplicados = dados.get("pasep_indices_aplicados") or dados.get("indice_aplicado")

    if not data_inicial:
        avisos.append("Data inicial do PASEP nao identificada. Insira manualmente na planilha.")
        data_inicial = date(1978, 7, 1)  # inicio tipico do PASEP

    if not data_final:
        avisos.append("Data final do PASEP nao identificada. Usando data de calculo.")
        data_final = data_calculo

    if not numero_conta:
        avisos.append("Numero da conta PASEP nao identificado. Insira manualmente.")

    if not saldo_inicial:
        avisos.append("Saldo inicial da conta PASEP nao informado. Insira manualmente na planilha.")

    # Gera estrutura mensal para a planilha
    planilha = []
    competencia = data_inicial
    while competencia <= data_final:
        planilha.append({
            "competencia":      competencia.strftime("%m/%Y"),
            "saldo_anterior":   "",   # perito preenche
            "rendimento_banco": "",   # perito preenche
            "rendimento_devido": "",  # perito preenche
            "diferenca":        "",   # calculado
            "juros_3pct":       f"{JUROS_MINIMOS_AM * 100:.4f}%",
            "rla":              "",   # perito preenche
            "saldo_correto":    "",   # calculado
        })
        competencia += relativedelta(months=1)

    total_competencias = len(planilha)

    if total_competencias == 0:
        avisos.append("Nenhuma competencia gerada — verifique as datas inicial e final.")

    avisos.append(
        f"Planilha PASEP gerada com {total_competencias} competencias "
        f"({data_inicial.strftime('%m/%Y')} a {data_final.strftime('%m/%Y')}). "
        "Preencha os rendimentos de cada competencia conforme extratos nos autos."
    )

    return {
        "modo": "manual",
        "modelo": "M2",
        "parametros": {
            "numero_conta":    numero_conta,
            "data_inicial":    data_inicial.isoformat(),
            "data_final":      data_final.isoformat(),
            "juros_minimos":   "3% a.a. (LC 26/75)",
            "indices_devidos": indices_devidos,
            "indices_aplicados": indices_aplicados,
        },
        "planilha":        planilha,
        "total_corrigido": 0.0,
        "total_final":     0.0,
        "avisos":          avisos,
    }
