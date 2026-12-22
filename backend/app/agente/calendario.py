"""Dias úteis para a IA propor a conversa de 15 minutos.

O modelo erra dia da semana quando calcula sozinho (simulação de 21/12/2026: ofereceu "sexta, 26/12", que é
sábado). Por isso a lista pronta vai no prompt, já sem fim de semana, feriado nacional e véspera.
Os roteiros pedem: evitar véspera e feriado (24/12, 25/12, 31/12, 1/1, Carnaval e feriados nacionais).
"""

from __future__ import annotations

import re
from collections.abc import Collection
from datetime import date, datetime, time, timedelta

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


# --- agenda do Marcos (22/12/2026: "das 8:00 às 18:00 estou disponível") ---------------------------------------------
# Uma só para os dois produtos. Os horários são de Brasília, sem fuso no objeto. Cada conversa ocupa meia hora
# (15 minutos e uma folga), então a última começa às 17h30.
ABRE, FECHA = time(8), time(18)
DURACAO = timedelta(minutes=30)
ULTIMO_INICIO = (datetime.combine(date.min, FECHA) - DURACAO).time()
_PREFERIDAS = (time(10), time(15))  # o que a IA oferece quando está livre


def hora_falada(hora: time | datetime) -> str:
    return f"{hora.hour}h{hora.minute:02d}" if hora.minute else f"{hora.hour}h"


def quando_por_extenso(inicio: datetime) -> str:
    return f"{DIAS_SEMANA[inicio.weekday()]}, {inicio:%d/%m/%Y}, às {hora_falada(inicio)}"


def ler_inicio(valor) -> datetime | None:
    """Data e hora em ISO, no horário de Brasília (um fuso escrito junto é ignorado), ou None."""
    if not isinstance(valor, str) or len(valor.strip()) < 13:  # só a data não serve
        return None
    try:
        return datetime.fromisoformat(valor.strip()).replace(tzinfo=None, second=0, microsecond=0)
    except ValueError:
        return None


# números que não são hora: datas, durações, medidas e valores ("28/12", "15 minutos", "30 dias", "45 pés", "R$ 10")
_NAO_E_HORA = re.compile(r"\d+/\d+(?:/\d+)?|r\$\s*[\d.,]+|\bdia \d+|\d+\s*(?:min|dia|pés|pes|embarca|barco|iate|laudo|inspetor|%)", re.I)


def hora_citada(inicio: datetime, falas: Collection[str]) -> bool:
    """Se a hora já apareceu na conversa (na fala do contato ou numa oferta anterior do Marcos).

    Hora por extenso ("três da tarde") não conta: a IA repete em número, e na resposta seguinte ela já apareceu.
    """
    horas = {inicio.hour, inicio.hour - 12} if inicio.hour > 12 else {inicio.hour}
    return any(int(n) in horas for fala in falas for n in re.findall(r"(?<!\d)\d{1,2}(?!\d)", _NAO_E_HORA.sub(" ", fala)))


def livre(inicio: datetime, ocupados: Collection[datetime]) -> bool:
    return all(abs(inicio - o) >= DURACAO for o in ocupados)


def recusa(inicio: datetime, momento: datetime, ocupados: Collection[datetime]) -> str | None:
    """Por que esse horário não pode ser marcado, ou None se pode."""
    if inicio.date() <= momento.date():
        return "a conversa só pode ser marcada a partir de amanhã"
    if dia_sem_conversa(inicio.date()):
        return f"{por_extenso(inicio.date())} não é dia de conversa (fim de semana, feriado ou véspera)"
    if not ABRE <= inicio.time() <= ULTIMO_INICIO:
        return f"o horário é das {hora_falada(ABRE)} às {hora_falada(FECHA)}, com início até as {hora_falada(ULTIMO_INICIO)}"
    if not livre(inicio, ocupados):
        return f"{por_extenso(inicio.date())} às {hora_falada(inicio)} já está ocupado"
    return None


def sugestoes(momento: datetime, ocupados: Collection[datetime] = (), quantas: int = 2) -> list[datetime]:
    """Horários livres para oferecer, um por dia útil: 10h num dia, 15h no outro, ou o livre mais perto disso."""
    saida: list[datetime] = []
    for dia in proximos_dias_uteis(momento, 30):
        preferido = datetime.combine(dia, _PREFERIDAS[len(saida) % len(_PREFERIDAS)])
        vagas, vaga = [], datetime.combine(dia, ABRE)
        while vaga.time() <= ULTIMO_INICIO:
            if livre(vaga, ocupados):
                vagas.append(vaga)
            vaga += DURACAO
        if vagas:
            saida.append(min(vagas, key=lambda v: abs(v - preferido)))
        if len(saida) == quantas:
            break
    return saida


def agenda_para_o_prompt(momento: datetime, ocupados: Collection[datetime] = ()) -> str:
    dias = set(proximos_dias_uteis(momento))
    cheios = [f"{por_extenso(o.date())} às {hora_falada(o)}" for o in sorted(ocupados) if o.date() in dias]
    texto = (f"das {hora_falada(ABRE)} às {hora_falada(FECHA)} (a conversa começa no máximo às "
             f"{hora_falada(ULTIMO_INICIO)}). Para oferecer: "
             + " ou ".join(f"{por_extenso(s.date())} às {hora_falada(s)}" for s in sugestoes(momento, ocupados)))
    return texto + (f". Já ocupados, meia hora cada: {', '.join(cheios)}" if cheios else "")
