"""Segunda mensagem depois do site: convite para os 15 minutos e o teste grátis (Marcos, 22/12/2026).

A IA manda o site; se a pessoa não escrever em 10 minutos, sai esta mensagem, uma vez só. O texto é o que o Marcos
aprovou: o código monta o nome e os horários, e o modelo só diz qual nome a pessoa deu na conversa.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime, timedelta

from app.agente.calendario import dia_sem_conversa, hora_falada, proximos_dias_uteis, sugestoes

ESPERA_SEG = 600.0
PRODUTOS = {"programa_atlas"}  # o Axos Relatórios entra quando o Marcos adaptar o texto para a inspeção
# A pessoa acabou de conversar: vale o dia todo. Tarde da noite, fica para as 9h do próximo dia útil.
HORA_INICIO, HORA_FIM, HORA_ADIADA = 7, 21, 9

_DIA_CURTO = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def hora_boa(momento: datetime) -> bool:
    return HORA_INICIO <= momento.hour < HORA_FIM


def proxima_manha(momento: datetime) -> datetime:
    """9h de hoje, se ainda for madrugada de dia útil; senão, 9h do próximo dia útil."""
    dia = momento.date()
    if momento.hour >= HORA_INICIO or dia_sem_conversa(dia):
        dia = proximos_dias_uteis(momento, 1)[0]
    return momento.replace(year=dia.year, month=dia.month, day=dia.day, hour=HORA_ADIADA, minute=0, second=0,
                           microsecond=0)


def horarios(momento: datetime, ocupados: Collection[datetime] = ()) -> str:
    """Dois horários livres nos próximos dias úteis: "amanhã às 10h ou segunda às 15h"."""
    amanha = momento.date() + timedelta(days=1)
    partes = []
    for inicio in sugestoes(momento, ocupados):
        dia = inicio.date()
        quando = "amanhã" if dia == amanha else _DIA_CURTO[dia.weekday()]
        if (dia - momento.date()).days > 6:  # "segunda" já seria a outra: leva a data
            quando += f", {dia:%d/%m},"
        partes.append(f"{quando} às {hora_falada(inicio)}")
    return " ou ".join(partes)


def texto(nome: str | None, momento: datetime, com_video: bool = True, outro_dia: bool = False,
          ocupados: Collection[datetime] = ()) -> str:
    pergunta = f"onseguiu ver o {'vídeo' if com_video else 'site'}?"
    if outro_dia:
        inicio = f"Bom dia{', ' + nome if nome else ''}! C{pergunta}"
    else:
        inicio = f"{nome}, c{pergunta}" if nome else f"C{pergunta}"
    return (f"{inicio} Uma coisa boa: a sua Marina pode começar com 30 dias de teste grátis! Eu te mostro como "
            f"funciona em 15 minutos, com a frota de vocês. Fica melhor {horarios(momento, ocupados)}?")
