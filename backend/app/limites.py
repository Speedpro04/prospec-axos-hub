"""Quantos envios novos a campanha pode fazer no dia (AGENT.md, seção 8).

Com o aquecimento ligado, o limite começa em 15 por dia e sobe 10 por semana até o
`limite_diario` da campanha, que vira o teto. Desligado, vale o `limite_diario` direto.
"""

from __future__ import annotations

from datetime import date, timedelta

AQUECIMENTO_INICIAL = 15
AQUECIMENTO_PASSO = 10  # por semana
TETO = 50


def _data(valor) -> date | None:
    if valor is None or isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor)[:10])


def limite_do_dia(campanha: dict, dia: date) -> int:
    teto = int(campanha["limite_diario"])
    if not campanha.get("aquecimento"):
        return teto
    desde = _data(campanha.get("aquecimento_desde")) or dia
    semanas = max(0, (dia - desde).days // 7)
    return min(teto, AQUECIMENTO_INICIAL + AQUECIMENTO_PASSO * semanas)


def dia_do_teto(campanha: dict, dia: date) -> date | None:
    """Quando o aquecimento chega ao teto (None se está desligado)."""
    if not campanha.get("aquecimento"):
        return None
    desde = _data(campanha.get("aquecimento_desde")) or dia
    falta = max(0, int(campanha["limite_diario"]) - AQUECIMENTO_INICIAL)
    semanas = -(-falta // AQUECIMENTO_PASSO)  # arredonda para cima
    return desde + timedelta(weeks=semanas)
