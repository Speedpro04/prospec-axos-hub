"""Segunda mensagem depois do site: convite para os 15 minutos e o teste grátis (Marcos, 22/12/2026).

A IA manda o site; se a pessoa não escrever em 10 minutos, sai esta mensagem, uma vez só. O texto é o que o Marcos
aprovou: o código monta o nome e os horários, e o modelo só diz qual nome a pessoa deu na conversa.

Retorno (Marcos, 22/12/2026: "dois dias é ideal, pq está quente ainda"): a pessoa viu o site chegar e se despediu
dizendo que ia ver ou que falava depois. Dois dias depois, às 10h de dia útil, sai uma mensagem, uma vez só.
"""

from __future__ import annotations

import random
from collections.abc import Collection
from datetime import datetime, timedelta

from app.agente.calendario import dia_sem_conversa, hora_falada, proximos_dias_uteis, sugestoes

ESPERA_SEG = 600.0
# O que muda no texto de cada produto (Atlas: Marcos, 22/12/2026; Axos: Marcos, 24/12/2026, com o Atlas de base).
FALA_DO_PRODUTO = {
    "programa_atlas": ("a sua Marina", "com a frota de vocês"),
    "axos_relatorios": ("a sua empresa", "com um ensaio de vocês"),
}
PRODUTOS = frozenset(FALA_DO_PRODUTO)
# A pessoa acabou de conversar: vale o dia todo. Tarde da noite, fica para as 9h do próximo dia útil.
HORA_INICIO, HORA_FIM, HORA_ADIADA = 7, 21, 9
RETORNO_DIAS, RETORNO_HORA, RETORNO_FIM = 2, 10, 18
RETORNO_FOLGA_MIN = 20  # sai entre 10h e 10h20: vários retornos do mesmo dia não saem no mesmo segundo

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
          ocupados: Collection[datetime] = (), produto: str = "programa_atlas") -> str:
    quem, com_o_que = FALA_DO_PRODUTO[produto]
    pergunta = f"onseguiu ver o {'vídeo' if com_video else 'site'}?"
    if outro_dia:
        inicio = f"Bom dia{', ' + nome if nome else ''}! C{pergunta}"
    else:
        inicio = f"{nome}, c{pergunta}" if nome else f"C{pergunta}"
    return (f"{inicio} Uma coisa boa: {quem} pode começar com 30 dias de teste grátis! Eu te mostro como "
            f"funciona em 15 minutos, {com_o_que}. Fica melhor {horarios(momento, ocupados)}?")


def dia_do_retorno(momento: datetime, dias: int = RETORNO_DIAS) -> datetime:
    """10h (e alguns minutos) daqui a `dias` dias; se não for dia útil, no próximo que for."""
    dia = momento.date() + timedelta(days=dias)
    while dia_sem_conversa(dia):
        dia += timedelta(days=1)
    return momento.replace(year=dia.year, month=dia.month, day=dia.day, hour=RETORNO_HORA,
                           minute=random.randint(0, RETORNO_FOLGA_MIN), second=random.randint(0, 59), microsecond=0)


def hora_do_retorno(momento: datetime) -> bool:
    return not dia_sem_conversa(momento.date()) and RETORNO_HORA <= momento.hour < RETORNO_FIM


def texto_retorno(nome: str | None, momento: datetime, com_video: bool, teste_citado: bool,
                  ocupados: Collection[datetime] = (), produto: str = "programa_atlas") -> str:
    """O texto do convite. Se a pessoa já ouviu falar do teste grátis, essa parte não se repete."""
    quem, com_o_que = FALA_DO_PRODUTO[produto]
    cumprimento = "Bom dia" if momento.hour < 12 else "Boa tarde"
    teste = "" if teste_citado else f"Uma coisa boa: {quem} pode começar com 30 dias de teste grátis! "
    return (f"{cumprimento}{', ' + nome if nome else ''}! Conseguiu ver o {'vídeo' if com_video else 'site'}? {teste}"
            f"Eu te mostro como funciona em 15 minutos, {com_o_que}. "
            f"Fica melhor {horarios(momento, ocupados)}?")


def ja_retornou(historico: list[dict]) -> bool:
    """Se esta conversa já teve uma retomada em outro dia ("Bom dia, Pedro! Conseguiu ver o site?")."""
    return any(m["autor"] == "ia" and m["texto"].startswith(("Bom dia", "Boa tarde")) and "! Conseguiu ver o " in m["texto"]
               for m in historico)
