"""Dias úteis para a IA propor a conversa de 15 minutos.

O modelo erra dia da semana quando calcula sozinho (simulação de 21/12/2026: ofereceu "sexta, 26/12", que é
sábado). Por isso a lista pronta vai no prompt, já sem fim de semana, feriado nacional e véspera.
Os roteiros pedem: evitar véspera e feriado (24/12, 25/12, 31/12, 1/1, Carnaval e feriados nacionais).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]

# feriados nacionais de data fixa e as vésperas que os roteiros mandam evitar
_FIXOS = {(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 24), (12, 25), (12, 31)}


def pascoa(ano: int) -> date:
    """Domingo de Páscoa (algoritmo de Meeus para o calendário gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes, dia = divmod(h + l - 7 * m + 114, 31)
    return date(ano, mes, dia + 1)


def dia_sem_conversa(dia: date) -> bool:
    """Fim de semana, feriado nacional, véspera de Natal e de Ano Novo, Carnaval, Quarta de Cinzas,
    Sexta-feira Santa e Corpus Christi."""
    if dia.weekday() >= 5 or (dia.month, dia.day) in _FIXOS:
        return True
    p = pascoa(dia.year)
    moveis = {p - timedelta(days=48), p - timedelta(days=47), p - timedelta(days=46),  # Carnaval e Cinzas
              p - timedelta(days=2), p + timedelta(days=60)}  # Sexta-feira Santa e Corpus Christi
    return dia in moveis


def proximos_dias_uteis(momento: datetime, quantos: int = 6) -> list[date]:
    """Os próximos dias úteis a partir de amanhã (a conversa não é marcada para o mesmo dia)."""
    dias: list[date] = []
    dia = momento.date()
    while len(dias) < quantos:
        dia += timedelta(days=1)
        if not dia_sem_conversa(dia):
            dias.append(dia)
    return dias


def por_extenso(dia: date) -> str:
    return f"{DIAS_SEMANA[dia.weekday()]} {dia:%d/%m}"
