"""Os números de WhatsApp (instâncias da Evolution) que as campanhas usam: estado, número e reconexão."""

from __future__ import annotations

import asyncio
import logging

import httpx

from app.repo import Repo
from app.servicos.painel import AcaoNegada, NaoEncontrado
from app.whatsapp.base import ProviderProtegido

log = logging.getLogger(__name__)
ORDEM_PRODUTO = {"programa_atlas": 0, "axos_relatorios": 1}
VALIDADE_QR_SEG = 40  # a Evolution troca o QR code mais ou menos a cada 40 segundos


def explicar(erro: Exception, instancia: str) -> str:
    if isinstance(erro, httpx.HTTPStatusError) and erro.response.status_code == 404:
        return f"A Evolution não conhece a instância {instancia}. Confira o nome na campanha."
    if isinstance(erro, httpx.HTTPStatusError) and erro.response.status_code in (401, 403):
        return "A Evolution recusou a chave (EVOLUTION_API_KEY)."
    if isinstance(erro, (httpx.TransportError, asyncio.TimeoutError)):
        return "A Evolution não respondeu."
    return f"Erro ao consultar a Evolution: {erro}"[:200]


async def _instancias(repo: Repo) -> dict[str, dict]:
    saida: dict[str, dict] = {}
    for c in await repo.campanhas_todas():
        item = saida.setdefault(c["instancia_evolution"], {
            "instancia": c["instancia_evolution"], "produto": c["produto"], "campanhas": [], "ativa": False})
        item["campanhas"].append(c["nome"])
        item["ativa"] = item["ativa"] or bool(c["ativa"])
    return saida


async def listar(repo: Repo, whatsapp: ProviderProtegido, timeout: float = 8.0) -> list[dict]:
    """Um item por instância usada em alguma campanha, com o estado na Evolution."""
    itens = list((await _instancias(repo)).values())

    async def consultar(item: dict) -> None:
        item.update(estado=None, numero=None, perfil=None, erro=None)
        try:
            item["estado"] = await asyncio.wait_for(whatsapp.estado_conexao(item["instancia"]), timeout)
        except Exception as erro:
            item["estado"], item["erro"] = "erro", explicar(erro, item["instancia"])
            return
        try:
            item.update(await asyncio.wait_for(whatsapp.dados_instancia(item["instancia"]), timeout))
        except Exception as erro:  # sem número e perfil, a tela ainda mostra o estado
            log.warning("Sem dados da instância %s: %s", item["instancia"], erro)

    await asyncio.gather(*(consultar(i) for i in itens))
    return sorted(itens, key=lambda i: (ORDEM_PRODUTO.get(i["produto"], 9), i["instancia"]))


async def _conhecida(repo: Repo, instancia: str) -> None:
    # só instâncias de campanha: o nome vai para a URL da Evolution
    if instancia not in await _instancias(repo):
        raise NaoEncontrado(f"Nenhuma campanha usa a instância {instancia}.")


async def estado(repo: Repo, whatsapp: ProviderProtegido, instancia: str) -> dict:
    await _conhecida(repo, instancia)
    try:
        return {"estado": await asyncio.wait_for(whatsapp.estado_conexao(instancia), 8.0)}
    except Exception as erro:
        return {"estado": "erro", "erro": explicar(erro, instancia)}


async def conectar(repo: Repo, whatsapp: ProviderProtegido, instancia: str) -> dict:
    """Pede o QR code para reconectar. Recusa se o número já está conectado."""
    await _conhecida(repo, instancia)
    try:
        if await asyncio.wait_for(whatsapp.estado_conexao(instancia), 8.0) == "open":
            raise AcaoNegada("Este número já está conectado.")
        r = await asyncio.wait_for(whatsapp.conectar(instancia), 15.0)
    except AcaoNegada:
        raise
    except Exception as erro:
        raise AcaoNegada(explicar(erro, instancia)) from None
    if r.get("estado") == "open":
        raise AcaoNegada("Este número já está conectado.")
    if not r.get("qr") and not r.get("codigo"):
        raise AcaoNegada("A Evolution não devolveu o QR code. Tente de novo em alguns segundos.")
    await repo.registrar_evento(None, "reconexao_pedida", {"instancia": instancia})
    return {"qr": r.get("qr"), "codigo": r.get("codigo"), "validade_seg": VALIDADE_QR_SEG}
