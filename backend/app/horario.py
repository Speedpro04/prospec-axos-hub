"""Janela de envio: dias da semana da campanha, horário comercial e pausa de almoço (horário de Brasília)."""

from datetime import datetime, time
from zoneinfo import ZoneInfo


def agora(fuso: str) -> datetime:
    return datetime.now(ZoneInfo(fuso))


def _hora(valor) -> time | None:
    if valor is None or isinstance(valor, time):
        return valor
    return time.fromisoformat(str(valor))


def dentro_da_janela(momento: datetime, campanha: dict) -> bool:
    dias = campanha.get("dias_semana") or (1, 2, 3, 4, 5)  # 1 = segunda ... 7 = domingo
    if momento.isoweekday() not in dias:
        return False
    hora = momento.timetz().replace(tzinfo=None)
    inicio, fim = _hora(campanha["janela_inicio"]), _hora(campanha["janela_fim"])
    if not (inicio <= hora < fim):
        return False
    almoco_ini, almoco_fim = _hora(campanha.get("pausa_almoco_inicio")), _hora(campanha.get("pausa_almoco_fim"))
    if almoco_ini and almoco_fim and almoco_ini <= hora < almoco_fim:
        return False
    return True
