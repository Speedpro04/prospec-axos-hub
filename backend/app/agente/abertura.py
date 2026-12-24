"""Primeira mensagem para quem ainda não falou com a gente (Marcos, 24/12/2026: "Pode fazer").

O modelo escrevia quase sempre "Bom dia! Aqui é o Marcos, da Axos Relatórios. Com quem eu falo?" (as 10 do ensaio de
23/12/2026 saíram iguais). Aqui o código sorteia as três partes do texto aprovado, no mesmo tom: cumprimento do
horário, apresentação e a pergunta do nome. Sem falar do produto, sem link e sem chamar ninguém pelo nome.
"""

from __future__ import annotations

import random
from collections.abc import Collection
from datetime import datetime
from itertools import product

from app.agente.guarda import saudacao
from app.agente.prompt import apresentacao

_CUMPRIMENTOS = ("{certa}!", "Olá, {baixa}!", "Oi, {baixa}!")
_APRESENTACOES = ("Aqui é o Marcos, {de}.", "Aqui quem fala é o Marcos, {de}.", "Sou o Marcos, {de}.")
_PERGUNTAS = ("Com quem eu falo?", "Com quem eu falo, por favor?", "Com quem eu estou falando?",
              "Posso saber com quem eu falo?", "Com quem eu tenho o prazer de falar?", "Com quem eu converso?")


def aberturas(produto: str | None, momento: datetime) -> list[str]:
    """Todas as aberturas possíveis para o produto neste horário."""
    certa = saudacao(momento)
    return [f"{c} {a} {p}".format(certa=certa, baixa=certa.lower(), de=apresentacao(produto))
            for c, a, p in product(_CUMPRIMENTOS, _APRESENTACOES, _PERGUNTAS)]


def sortear(produto: str | None, momento: datetime, recentes: Collection[str] = ()) -> str:
    """Uma abertura que não está entre as últimas enviadas."""
    todas = aberturas(produto, momento)
    return random.choice([t for t in todas if t not in recentes] or todas)
