"""Etapas do funil a partir do status do lead.

Mesma regra da função `public.etapa_funil` do banco (migration 20261220010000_etapa_funil.sql),
que grava um evento 'etapa' a cada mudança. Pedido do Marcos (20/12/2026): registrar as conversas
de meio e de final de funil.
"""

from __future__ import annotations

ETAPA_DO_STATUS = {
    "novo": "topo",
    "na_fila": "topo",
    "abordado": "topo",
    "sem_resposta": "topo",
    "respondeu": "meio",
    "qualificado": "final",
    "agendado": "final",
    "perdido": "encerrada",
    "optout": "encerrada",
}

STATUS = frozenset(ETAPA_DO_STATUS)


def etapa(status: str) -> str:
    return ETAPA_DO_STATUS.get(status, "topo")
