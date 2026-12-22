"""Dublês do Claude e da Evolution para os testes (nenhuma chamada real)."""

from __future__ import annotations

import itertools
from types import SimpleNamespace


def texto(t: str):
    return SimpleNamespace(type="text", text=t)


def ferramenta(nome: str, entrada: dict, id_: str = "tu_1"):
    return SimpleNamespace(type="tool_use", name=nome, input=entrada, id=id_)


def resposta(*blocos, stop_reason: str | None = None):
    if stop_reason is None:
        stop_reason = "tool_use" if any(b.type == "tool_use" for b in blocos) else "end_turn"
    uso = SimpleNamespace(input_tokens=1000, output_tokens=50, cache_read_input_tokens=0,
                          cache_creation_input_tokens=0)
    return SimpleNamespace(content=list(blocos), stop_reason=stop_reason, usage=uso)


class ClaudeFalso:
    """Devolve as respostas roteirizadas em ordem e guarda cada requisição."""

    def __init__(self, *respostas) -> None:
        self._fila = list(respostas)
        self.chamadas: list[dict] = []
        self.messages = self

    async def create(self, **kwargs):
        self.chamadas.append(kwargs)
        if not self._fila:
            raise AssertionError("Chamada ao modelo não esperada")
        return self._fila.pop(0)


class EvolutionFalsa:
    def __init__(self) -> None:
        self.enviadas: list[dict] = []
        self.presencas: list[dict] = []
        self._ids = itertools.count(1)

    async def enviar_texto(self, instancia, telefone, texto, digitando_ms=0):
        msg_id = f"SAIDA{next(self._ids)}"
        self.enviadas.append({"instancia": instancia, "telefone": telefone, "texto": texto, "id": msg_id})
        return msg_id

    async def presenca(self, instancia, telefone, tipo, duracao_ms):
        self.presencas.append({"instancia": instancia, "telefone": telefone, "tipo": tipo, "ms": duracao_ms})

    async def enviar_midia(self, instancia, telefone, tipo, url, nome_arquivo, mime):
        msg_id = f"SAIDA{next(self._ids)}"
        self.enviadas.append({"instancia": instancia, "telefone": telefone, "midia": tipo, "url": url,
                              "nome_arquivo": nome_arquivo, "mime": mime, "id": msg_id})
        return msg_id
