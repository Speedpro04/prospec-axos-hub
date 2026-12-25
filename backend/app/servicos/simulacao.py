"""Simulador de conversa (aba Testar da campanha): roda o agente numa conversa inventada.

Não grava conversa nem envia nada no WhatsApp. Só o custo da IA é registrado (em uso_ia, com a
campanha), para a conta do mês nas Medições bater com a fatura.
"""

from __future__ import annotations

from datetime import datetime

from app.agente import guarda
from app.agente.nucleo import Agente
from app.agente.ferramentas import Contexto
from app.midia_info import texto_da_mensagem
from app.repo import Repo, RepoMemoria

CAMPOS_LEAD = ("nome", "empresa", "cidade", "uf", "observacao")
# o que o Marcos pode testar sem salvar: o texto que vai para o prompt
CAMPOS_RASCUNHO = ("nome_atendente", "site_url", "objetivo", "roteiro")


async def simular(repo: Repo, agente: Agente, modelo: str, campanha: dict, lead: dict,
                  mensagens: list[dict], momento: datetime, rascunho: dict | None = None) -> dict:
    campanha = {**campanha, **{k: v for k, v in (rascunho or {}).items() if k in CAMPOS_RASCUNHO}}
    memoria = RepoMemoria()
    ficticio = memoria.novo_lead(campanha["id"], "+5500000000000", status="abordado",
                                 **{k: v for k, v in lead.items() if k in CAMPOS_LEAD and v})

    async def registrar(r) -> None:
        if r.uso:
            await repo.registrar_uso(None, modelo, r.uso, r.custo_usd, campanha_id=campanha["id"])

    if not mensagens:
        r = await agente.primeira_mensagem(campanha, ficticio, momento, "abertura")
        await registrar(r)
        return {"texto": r.texto, "acoes": [], "humano": False, "encerrado": False, "custo_usd": r.custo_usd}

    conversa = await memoria.obter_ou_criar_conversa(ficticio["id"])
    historico = [
        {"direcao": "entrada" if m["autor"] == "lead" else "saida", "autor": m["autor"], "texto": m["texto"],
         "midia_id": m.get("midia_id")}
        for m in mensagens
    ]

    async def sem_aviso(*_: str) -> None:
        return None

    # os arquivos são os da campanha salva (a aba Mídias grava na hora)
    ctx = Contexto(repo=memoria, campanha=campanha, lead=ficticio, conversa=conversa, avisar=sem_aviso, simulacao=True,
                   midias=await repo.midias(campanha["id"]),
                   midias_enviadas={m["midia_id"] for m in historico if m.get("midia_id")})
    ctx.ocupados = await repo.horarios_ocupados(momento)
    # como na conversa de verdade, a IA sabe quais dúvidas já ficaram de ser confirmadas
    ctx.duvidas = [antes["texto"] for antes, depois in zip(mensagens, mensagens[1:])
                   if antes["autor"] == "lead" and depois["autor"] != "lead" and guarda.prometeu_retorno(depois["texto"])]
    r = await agente.responder(ctx, historico, momento)
    await registrar(r)
    return {"texto": r.texto, "acoes": r.acoes, "humano": r.humano, "encerrado": r.encerrado,
            "motivo_parada": r.motivo_parada, "custo_usd": r.custo_usd,
            "midias": [{"id": m["id"], "nome": m["nome"], "tipo": m["tipo"], "texto": texto_da_mensagem(m)}
                       for m in ctx.midias_para_enviar]}
