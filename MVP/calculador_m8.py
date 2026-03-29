"""
calculador_m8.py — Cálculos para Ação de Exigir Contas / Prestação de Contas (M8).

Lógica:
  Tabula os lançamentos bancários dos extratos por categoria:
    - ANEXO 01: Débitos gerais (cheques, retiradas, etc.)
    - ANEXO 02: Empréstimos / financiamentos
    - ANEXO 03: Lançamentos diversos questionados
    - etc.

  Para cada categoria: total, subtotais por período, saldo.
"""

from datetime import date, datetime
from collections import defaultdict


CATEGORIAS_PADRAO = {
    "CHEQUE":       "Cheques Compensados",
    "RETIRADA":     "Retiradas / Saques",
    "EMPRESTIMO":   "Empréstimos / Financiamentos",
    "DEBITO":       "Outros Débitos",
    "CREDITO":      "Créditos",
    "TARIFA":       "Tarifas / Encargos",
    "PARCELA":      "Parcelas de Crédito",
    "IOF":          "IOF",
    "SEGURO":       "Seguros",
    "OUTROS":       "Outros",
}


def _classificar_lancamento(historico: str) -> str:
    """Classifica o tipo do lançamento pelo histórico."""
    h = historico.upper()
    if any(p in h for p in ["CHEQUE", "CHQ", "COMPENSADO"]):
        return "CHEQUE"
    if any(p in h for p in ["RETIRADA", "SAQUE", "RECIBO DE RETIRADA"]):
        return "RETIRADA"
    if any(p in h for p in ["LIBERACAO", "LIBERAÇÃO", "FINANCIAMENTO", "EMPRESTIMO", "EMPRÉSTIMO"]):
        return "EMPRESTIMO"
    if any(p in h for p in ["PARCELA", "PARC ", "PARC."]):
        return "PARCELA"
    if any(p in h for p in ["TARIFA", "TAXA", "SERVIÇO", "SERVICO"]):
        return "TARIFA"
    if any(p in h for p in ["IOF"]):
        return "IOF"
    if any(p in h for p in ["SEGURO"]):
        return "SEGURO"
    if any(p in h for p in ["CREDITO", "CRÉDITO", "DEP ", "DEPOSITO"]):
        return "CREDITO"
    if any(p in h for p in ["DEBITO", "DÉBITO"]):
        return "DEBITO"
    return "OUTROS"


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


def _parse_float(valor) -> float:
    if valor is None or str(valor).strip() in ("-", ""):
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    s = str(valor).replace("R$", "").replace(".", "").replace(",", ".").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


def calcular_m8(dados: dict) -> dict:
    """
    Tabula os lançamentos para prestação de contas (M8).

    Espera em dados:
        "lancamentos": lista de lançamentos com campos:
            data, historico, documento (opcional), debito, credito
        "categorias_extras": dict personalizado (opcional)

    Returns:
        dict com categorias, totais e planilha
    """
    avisos = []
    lancamentos_raw = dados.get("lancamentos") or dados.get("lancamentos_extrato") or []

    if not lancamentos_raw:
        avisos.append(
            "Lançamentos do extrato não foram extraídos automaticamente. "
            "Digite os lançamentos manualmente na planilha."
        )
        return {
            "modelo": "M8",
            "categorias": {},
            "total_debitos": 0.0,
            "total_creditos": 0.0,
            "saldo": 0.0,
            "linhas": [],
            "avisos": avisos,
        }

    linhas = []
    por_categoria = defaultdict(list)

    for raw in lancamentos_raw:
        data     = _parse_date(raw.get("data"))
        hist     = str(raw.get("historico") or "").strip()
        doc_num  = str(raw.get("documento") or "").strip()
        debito   = _parse_float(raw.get("debito"))
        credito  = _parse_float(raw.get("credito"))

        categoria = _classificar_lancamento(hist)

        linha = {
            "data":      data,
            "historico": hist,
            "documento": doc_num,
            "debito":    round(debito, 2),
            "credito":   round(credito, 2),
            "categoria": categoria,
        }
        linhas.append(linha)
        por_categoria[categoria].append(linha)

    # Totais por categoria
    categorias_totais = {}
    for cat, itens in sorted(por_categoria.items()):
        categorias_totais[cat] = {
            "descricao":     CATEGORIAS_PADRAO.get(cat, cat),
            "total_debitos": round(sum(i["debito"] for i in itens), 2),
            "total_creditos":round(sum(i["credito"] for i in itens), 2),
            "qtd":           len(itens),
            "itens":         itens,
        }

    total_debitos  = round(sum(l["debito"]  for l in linhas), 2)
    total_creditos = round(sum(l["credito"] for l in linhas), 2)
    saldo = round(total_creditos - total_debitos, 2)

    return {
        "modelo":         "M8",
        "categorias":     categorias_totais,
        "total_debitos":  total_debitos,
        "total_creditos": total_creditos,
        "saldo":          saldo,
        "linhas":         linhas,
        "avisos":         avisos,
    }
