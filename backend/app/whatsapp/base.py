"""Camada de WhatsApp trocável (WHATSAPP_PROVIDER)."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import Protocol

from app.estado import Estado, EstadoMemoria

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

    def __init__(self, real: Provider, modo_teste: bool, permitidos: set[str], janela_eco_seg: int = 120,
                 estado: Estado | None = None) -> None:
        self._real = real
        self._modo_teste = modo_teste
        self._permitidos = permitidos
        self._janela = janela_eco_seg
        # no estado compartilhado (Redis): o eco pode chegar em outra cópia do backend ou depois de reiniciar
        self._estado: Estado = estado or EstadoMemoria()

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
        await self._estado.guardar(_chave_texto(telefone, texto), "1", self._janela)
        msg_id = await self._real.enviar_texto(instancia, telefone, texto, digitando_ms)
        if msg_id:
            await self._estado.guardar(_chave_id(msg_id), "1", self._janela)
        return msg_id

    async def enviar_midia(self, instancia: str, telefone: str, tipo: str, url: str, nome_arquivo: str,
                           mime: str) -> str | None:
        if not self.pode_enviar(telefone):
            log.warning("Modo de teste: envio de arquivo para %s bloqueado (fora da lista de permitidos).", telefone)
            raise EnvioBloqueado(telefone)
        # o eco pode chegar antes da resposta da Evolution: guarda o texto que o webhook vai mostrar
        await self._estado.guardar(_chave_texto(telefone, ECO_MIDIA[tipo]), "1", self._janela)
        msg_id = await self._real.enviar_midia(instancia, telefone, tipo, url, nome_arquivo, mime)
        if msg_id:
            await self._estado.guardar(_chave_id(msg_id), "1", self._janela)
        return msg_id

    async def presenca(self, instancia: str, telefone: str, tipo: str, duracao_ms: int) -> None:
        """ "Digitando..." ou "gravando áudio...". No modo de teste, só para os números permitidos."""
        mostrar = getattr(self._real, "presenca", None)
        if mostrar is None or not self.pode_enviar(telefone):
            return
        await mostrar(instancia, telefone, tipo, duracao_ms)

    async def marcar_lidas(self, instancia: str, telefone: str, ids: list[str]) -> None:
        """Tracinhos azuis. No modo de teste, só para os números permitidos. Falha não atrapalha a resposta."""
        marcar = getattr(self._real, "marcar_lidas", None)
        if not ids or marcar is None or not self.pode_enviar(telefone):
            return
        try:
            await marcar(instancia, telefone, ids)
        except Exception:
            log.warning("Não deu para marcar como lidas as mensagens de %s.", telefone, exc_info=True)

    async def eh_eco(self, msg: MensagemRecebida) -> bool:
        """True se a mensagem `fromMe` foi enviada pelo próprio sistema."""
        if msg.evolution_id and await self._estado.ler(_chave_id(msg.evolution_id)):
            return True
        return await self._estado.ler(_chave_texto(msg.telefone, msg.texto)) is not None


def _chave_texto(telefone: str, texto: str) -> str:
    return "eco:" + telefone + ":" + hashlib.sha1(texto.strip().encode()).hexdigest()


def _chave_id(evolution_id: str) -> str:
    return "eco_id:" + evolution_id
