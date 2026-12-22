"""Cliente da Evolution API (v2)."""

from __future__ import annotations

import logging
import random
from urllib.parse import quote

import httpx

from app.telefone import normalizar, para_evolution
from app.whatsapp.base import MensagemRecebida


log = logging.getLogger(__name__)


def _caminho(instancia: str) -> str:
    """Nome da instância no endereço: espaço e "|" codificados (ex.: "Marcos | PROGRAMA ATLAS")."""
    return quote(instancia, safe="")


class Evolution:
    def __init__(self, url_base: str, api_key: str, timeout: float = 20.0) -> None:
        if not url_base or not api_key:
            raise RuntimeError("EVOLUTION_URL e EVOLUTION_API_KEY precisam estar no ambiente.")
        self._http = httpx.AsyncClient(base_url=url_base.rstrip("/"), headers={"apikey": api_key}, timeout=timeout)

    async def _presenca(self, instancia: str, numero: str, tipo: str, duracao_ms: int) -> None:
        corpo = {"number": numero, "presence": tipo, "delay": max(0, duracao_ms)}
        r = await self._http.post(f"/chat/sendPresence/{_caminho(instancia)}", json=corpo,
                                  timeout=20.0 + max(0, duracao_ms) / 1000)
        r.raise_for_status()

    async def presenca(self, instancia: str, telefone: str, tipo: str, duracao_ms: int) -> None:
        """Mostra no celular do contato "digitando..." (composing) ou "gravando áudio..." (recording).

        Vai para o número, nunca para o código LID do contato, e logo depois de marcar o número como offline:
        foi o único jeito que apareceu no celular no teste ao vivo de 21/12/2026 (para o LID e depois de
        "online" não apareceu). A Evolution segura a resposta durante `duracao_ms` e depois manda "paused".
        Falha aqui não impede o envio.
        """
        numero = para_evolution(telefone)
        try:
            if tipo in ("composing", "recording"):
                await self._presenca(instancia, numero, "unavailable", 0)
            await self._presenca(instancia, numero, tipo, duracao_ms)
        except Exception as erro:
            log.warning("Presença %s não apareceu para %s: %s", tipo, telefone, erro)

    async def enviar_texto(self, instancia: str, telefone: str, texto: str, digitando_ms: int = 0) -> str | None:
        # O "digitando..." vai por um pedido próprio de presença: só o `delay` do sendText não aparece no celular
        # (teste do Marcos, 21/12/2026).
        if digitando_ms > 0:
            await self.presenca(instancia, telefone, "composing", digitando_ms)
        corpo = {"number": para_evolution(telefone), "text": texto}
        r = await self._http.post(f"/message/sendText/{_caminho(instancia)}", json=corpo)
        r.raise_for_status()
        return (r.json().get("key") or {}).get("id")

    async def enviar_midia(self, instancia: str, telefone: str, tipo: str, url: str, nome_arquivo: str,
                           mime: str) -> str | None:
        """Arquivo por link (a Evolution baixa). Áudio vai como mensagem de voz; o resto, como mídia."""
        numero = para_evolution(telefone)
        if tipo == "audio":
            await self.presenca(instancia, telefone, "recording", random.randint(2000, 5000))
            r = await self._http.post(f"/message/sendWhatsAppAudio/{_caminho(instancia)}",
                                      json={"number": numero, "audio": url, "delay": 1500})
        else:
            corpo = {"number": numero, "mediatype": {"imagem": "image", "video": "video"}.get(tipo, "document"),
                     "mimetype": mime, "media": url, "fileName": nome_arquivo, "delay": 1500}
            r = await self._http.post(f"/message/sendMedia/{_caminho(instancia)}", json=corpo)
        r.raise_for_status()
        return (r.json().get("key") or {}).get("id")

    async def marcar_lidas(self, instancia: str, telefone: str, ids: list[str]) -> None:
        """Marca as mensagens do contato como lidas (os dois tracinhos azuis)."""
        jid = f"{para_evolution(telefone)}@s.whatsapp.net"
        corpo = {"readMessages": [{"remoteJid": jid, "fromMe": False, "id": i} for i in ids]}
        r = await self._http.post(f"/chat/markMessageAsRead/{_caminho(instancia)}", json=corpo)
        r.raise_for_status()

    async def estado_conexao(self, instancia: str) -> str:
        """Estado da instância na Evolution: "open", "connecting" ou "close"."""
        r = await self._http.get(f"/instance/connectionState/{_caminho(instancia)}")
        r.raise_for_status()
        return str((r.json().get("instance") or {}).get("state") or "")

    async def dados_instancia(self, instancia: str) -> dict:
        """Número e nome do perfil ligados à instância (para a tela de Configurações)."""
        r = await self._http.get("/instance/fetchInstances", params={"instanceName": instancia})
        r.raise_for_status()
        dados = r.json()
        item = (dados[0] if dados else {}) if isinstance(dados, list) else dados if isinstance(dados, dict) else {}
        item = item.get("instance") or item  # a v1 embrulha em "instance"
        dono = item.get("ownerJid") or item.get("owner") or item.get("number") or ""
        return {"numero": normalizar(str(dono)) if dono else None, "perfil": item.get("profileName") or None}

    async def conectar(self, instancia: str) -> dict:
        """Pede um QR code novo para reconectar o número. Já conectada, a Evolution devolve o estado."""
        r = await self._http.get(f"/instance/connect/{_caminho(instancia)}")
        r.raise_for_status()
        dados = r.json()
        return {
            "qr": dados.get("base64") or None,  # imagem em data URL
            "codigo": dados.get("pairingCode") or None,
            "estado": (dados.get("instance") or {}).get("state") or None,
        }

    async def com_whatsapp(self, instancia: str, telefones: list[str]) -> dict[str, bool]:
        """Pergunta à Evolution quais números têm WhatsApp (não envia nada). Devolve {e164: tem}."""
        saida: dict[str, bool] = {}
        for i in range(0, len(telefones), 50):
            parte = telefones[i:i + 50]
            r = await self._http.post(f"/chat/whatsappNumbers/{_caminho(instancia)}",
                                      json={"numbers": [para_evolution(t) for t in parte]})
            r.raise_for_status()
            itens = r.json() or []
            for posicao, item in enumerate(itens):
                numero = normalizar(str(item.get("number") or ""))
                if numero not in parte:  # a Evolution pode devolver o número sem o 9; vale a ordem do pedido
                    numero = parte[posicao] if posicao < len(parte) and len(itens) == len(parte) else None
                if numero:
                    saida[numero] = bool(item.get("exists"))
        return saida

    async def fechar(self) -> None:
        await self._http.aclose()


def _texto(mensagem: dict) -> str | None:
    if not mensagem:
        return None
    if mensagem.get("conversation"):
        return mensagem["conversation"]
    estendida = mensagem.get("extendedTextMessage") or {}
    if estendida.get("text"):
        return estendida["text"]
    for tipo in ("imageMessage", "videoMessage", "documentMessage"):
        legenda = (mensagem.get(tipo) or {}).get("caption")
        if legenda:
            return legenda
    if "audioMessage" in mensagem:
        return "[o contato enviou um áudio]"
    for tipo, rotulo in (("imageMessage", "imagem"), ("videoMessage", "vídeo"),
                         ("documentMessage", "documento"), ("stickerMessage", "figurinha")):
        if tipo in mensagem:
            return f"[o contato enviou um(a) {rotulo}]"
    return None


def _jid_do_numero(chave: dict) -> str | None:
    """JID com o número do contato. Conversas no endereçamento novo do WhatsApp (LID) trazem em `remoteJid`
    um código "...@lid" e o número em `remoteJidAlt`; a Evolution 2.3.7 costuma trocar os dois antes do webhook,
    mas não em todos os casos."""
    principal = str(chave.get("remoteJid") or "")
    if principal.endswith("@s.whatsapp.net"):
        return principal
    if principal.endswith("@lid"):
        alternativo = str(chave.get("remoteJidAlt") or chave.get("senderPn") or "")
        if alternativo.endswith("@s.whatsapp.net"):
            return alternativo
        log.warning("Mensagem de contato LID sem o número (%s): ignorada.", principal)
    return None


def interpretar_webhook(payload: dict) -> list[MensagemRecebida]:
    """Converte o webhook `messages.upsert` em mensagens. Ignora grupos, status e eventos sem texto."""
    evento = str(payload.get("event", "")).lower().replace("_", ".")
    if evento != "messages.upsert":
        return []
    dados = payload.get("data")
    itens = dados if isinstance(dados, list) else [dados] if dados else []
    saida = []
    for item in itens:
        chave = item.get("key") or {}
        jid = _jid_do_numero(chave)
        if not jid:  # grupos (@g.us), status, newsletters ou LID sem o número
            continue
        telefone = normalizar(jid)
        texto = _texto(item.get("message") or {})
        if not telefone or not texto or not chave.get("id"):
            continue
        saida.append(MensagemRecebida(
            telefone=telefone, texto=texto.strip(), evolution_id=chave["id"],
            de_mim=bool(chave.get("fromMe")), instancia=str(payload.get("instance", "")),
            nome_contato=item.get("pushName"),
        ))
    return saida
