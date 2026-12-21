"""Camada de WhatsApp trocável (WHATSAPP_PROVIDER)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Protocol

log = logging.getLogger(__name__)


@dataclass
class MensagemRecebida:
    telefone: str          # E.164
    texto: str
    evolution_id: str
    de_mim: bool           # enviada pelo próprio número (sistema ou Marcos pelo celular)
    instancia: str
    nome_contato: str | None = None


# O que o webhook devolve no eco de um arquivo enviado sem legenda (ver evolution._texto).
ECO_MIDIA = {
    "imagem": "[o contato enviou um(a) imagem]",
    "video": "[o contato enviou um(a) vídeo]",
    "documento": "[o contato enviou um(a) documento]",
    "audio": "[o contato enviou um áudio]",
}


class Provider(Protocol):
    async def enviar_texto(self, instancia: str, telefone: str, texto: str, digitando_ms: int = 0) -> str | None:
        """Envia e devolve o id da mensagem no provedor."""
        ...

    async def enviar_midia(self, instancia: str, telefone: str, tipo: str, url: str, nome_arquivo: str,
                           mime: str) -> str | None:
        """Envia um arquivo (imagem, vídeo, áudio ou documento) baixado de `url`. Devolve o id."""
        ...


class EnvioBloqueado(Exception):
    """Envio barrado pelo modo de teste."""


class ProviderProtegido:
    """Envolve o provider real com as travas de segurança.

    - Modo de teste: só envia para números da lista de permitidos.
    - Guarda o que acabou de enviar, para o webhook reconhecer o eco (`fromMe`)
      das mensagens do sistema e não confundir com o Marcos respondendo pelo celular.
    """

    def __init__(self, real: Provider, modo_teste: bool, permitidos: set[str], janela_eco_seg: int = 120) -> None:
        self._real = real
        self._modo_teste = modo_teste
        self._permitidos = permitidos
        self._janela = janela_eco_seg
        self._enviados: dict[tuple[str, str], float] = {}
        self._ids: dict[str, float] = {}

    async def estado_conexao(self, instancia: str) -> str:
        consulta = getattr(self._real, "estado_conexao", None)
        if consulta is None:
            raise RuntimeError("Este provider não informa o estado da conexão.")
        return await consulta(instancia)

    async def dados_instancia(self, instancia: str) -> dict:
        consulta = getattr(self._real, "dados_instancia", None)
        return await consulta(instancia) if consulta else {"numero": None, "perfil": None}

    async def conectar(self, instancia: str) -> dict:
        pedir = getattr(self._real, "conectar", None)
        if pedir is None:
            raise RuntimeError("Este provider não reconecta pelo painel.")
        return await pedir(instancia)

    async def com_whatsapp(self, instancia: str, telefones: list[str]) -> dict[str, bool] | None:
        """Quais números têm WhatsApp. Só consulta, não envia: o modo de teste não se aplica.
        Devolve None quando o provider não sabe conferir ou a consulta falhou."""
        consulta = getattr(self._real, "com_whatsapp", None)
        if consulta is None or not telefones:
            return None if consulta is None else {}
        try:
            return await consulta(instancia, telefones)
        except Exception as e:  # noqa: BLE001 - sem conferência, o garimpo segue e anota
            log.warning("Não deu para conferir o WhatsApp de %d números: %s", len(telefones), type(e).__name__)
            return None

    def pode_enviar(self, telefone: str) -> bool:
        return not self._modo_teste or telefone in self._permitidos

    async def enviar_texto(self, instancia: str, telefone: str, texto: str, digitando_ms: int = 0) -> str | None:
        if not self.pode_enviar(telefone):
            log.warning("Modo de teste: envio para %s bloqueado (fora da lista de permitidos).", telefone)
            raise EnvioBloqueado(telefone)
        self._limpar()
        agora = time.monotonic()
        self._enviados[(telefone, texto.strip())] = agora
        msg_id = await self._real.enviar_texto(instancia, telefone, texto, digitando_ms)
        if msg_id:
            self._ids[msg_id] = agora
        return msg_id

    async def enviar_midia(self, instancia: str, telefone: str, tipo: str, url: str, nome_arquivo: str,
                           mime: str) -> str | None:
        if not self.pode_enviar(telefone):
            log.warning("Modo de teste: envio de arquivo para %s bloqueado (fora da lista de permitidos).", telefone)
            raise EnvioBloqueado(telefone)
        self._limpar()
        agora = time.monotonic()
        # o eco pode chegar antes da resposta da Evolution: guarda o texto que o webhook vai mostrar
        self._enviados[(telefone, ECO_MIDIA[tipo])] = agora
        msg_id = await self._real.enviar_midia(instancia, telefone, tipo, url, nome_arquivo, mime)
        if msg_id:
            self._ids[msg_id] = agora
        return msg_id

    def eh_eco(self, msg: MensagemRecebida) -> bool:
        """True se a mensagem `fromMe` foi enviada pelo próprio sistema."""
        self._limpar()
        if msg.evolution_id in self._ids:
            return True
        return (msg.telefone, msg.texto.strip()) in self._enviados

    def _limpar(self) -> None:
        limite = time.monotonic() - self._janela
        self._enviados = {k: t for k, t in self._enviados.items() if t >= limite}
        self._ids = {k: t for k, t in self._ids.items() if t >= limite}
