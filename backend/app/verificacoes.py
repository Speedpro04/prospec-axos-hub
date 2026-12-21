"""Verificações do painel (PAINEL.md, seção 4.2.1).

Monta a lista de checagens do sistema e de cada número de WhatsApp (um por produto).
Cada item tem um estado: "ok" (em ordem), "atencao" (pede atenção), "falha" (com falha)
ou "info" (informação). O painel mostra ícone e texto, nunca só a cor.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.limites import AQUECIMENTO_INICIAL, AQUECIMENTO_PASSO, dia_do_teto, limite_do_dia
from app.repo import Repo
from app.servicos.envio import MIN_ABORDAGENS_PARA_PAUSA, RESPONDERAM, TAXA_MINIMA_RESPOSTA

OK, ATENCAO, FALHA, INFO = "ok", "atencao", "falha", "info"
PRODUTOS = (("programa_atlas", "Programa Atlas"), ("axos_relatorios", "Axos Relatórios"))
LIMITE_AQUECIMENTO = AQUECIMENTO_INICIAL  # AGENT.md, seção 8: 10 a 15 envios por dia no início
WORKER_PARADO_APOS = timedelta(minutes=5)
TIPOS_EVENTO = ("erro", "instancia_divergente", "campanha_pausada")


@dataclass
class Ambiente:
    """O que as checagens precisam saber do processo do backend."""

    whatsapp: object                 # ProviderProtegido (precisa de estado_conexao)
    modelo: str
    modo_teste: bool
    total_permitidos: int
    worker_ativo: bool
    ultima_rodada: datetime | None   # última rodada do worker de envio
    ultimo_webhook: Mapping[str, datetime]  # por instância, desde que o backend ligou
    ligado_em: datetime
    fuso: str
    estado: str = "memoria"          # "redis" ou "memoria" (sem REDIS_URL)
    estado_erro: str | None = None   # o Redis não respondeu agora
    lider: bool = True               # esta cópia roda o worker


def _item(id_: str, titulo: str, estado: str, detalhe: str, acao: tuple[str, str] | None = None) -> dict:
    item = {"id": id_, "titulo": titulo, "estado": estado, "detalhe": detalhe}
    if acao:
        item["acao"] = {"rotulo": acao[0], "destino": acao[1]}
    return item


def _ha(delta: timedelta) -> str:
    seg = max(0, int(delta.total_seconds()))
    if seg < 60:
        return "agora há pouco"
    if seg < 3600:
        return f"há {seg // 60} min"
    if seg < 86400:
        return f"há {seg // 3600} h"
    dias = seg // 86400
    return f"há {dias} dia" if dias == 1 else f"há {dias} dias"


def _hora(momento: datetime, fuso: str) -> str:
    return momento.astimezone(ZoneInfo(fuso)).strftime("%H:%M")


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


async def verificar(repo: Repo, amb: Ambiente, agora: datetime | None = None) -> dict:
    agora = agora or datetime.now(timezone.utc)
    sistema = [
        _item("backend", "Backend", OK, f"Respondendo. Ligado às {_hora(amb.ligado_em, amb.fuso)}."),
        _redis(amb),
        _worker(amb, agora),
    ]
    try:
        campanhas = await repo.campanhas_todas()
        eventos = await repo.eventos_desde(agora - timedelta(hours=24), TIPOS_EVENTO)
        pausas = await repo.eventos_desde(agora - timedelta(days=7), ("campanha_pausada",))
        ultimo_uso = await repo.ultimo_uso_ia()
    except Exception as erro:  # sem banco não dá para checar mais nada
        sistema.append(_item("banco", "Banco de dados", FALHA, f"Não consegui consultar o Supabase: {str(erro)[:160]}"))
        return {"gerado_em": agora.isoformat(), "sistema": sistema, "numeros": []}

    sistema.append(_item("banco", "Banco de dados", OK, "Consultado agora."))
    sistema.append(_ia(amb, eventos, ultimo_uso, agora))
    sistema.append(_modo_teste(amb))

    numeros = []
    for produto, nome in PRODUTOS:
        numeros.append(await _numero(repo, amb, produto, nome, campanhas, eventos, pausas, agora))
    return {"gerado_em": agora.isoformat(), "sistema": sistema, "numeros": numeros}


def _redis(amb: Ambiente) -> dict:
    titulo = "Redis"
    if amb.estado != "redis":
        return _item("redis", titulo, ATENCAO,
                     "Sem REDIS_URL: a espera das mensagens, as travas e o eco ficam na memória. "
                     "Rode uma cópia só do backend e evite reiniciar com conversa em andamento.")
    if amb.estado_erro:
        return _item("redis", titulo, FALHA,
                     f"Sem conexão ({amb.estado_erro}). As respostas da IA e o worker ficam parados até voltar.")
    quem = "Esta cópia do backend roda o worker." if amb.lider else "Outra cópia do backend roda o worker."
    return _item("redis", titulo, OK, f"Conectado. {quem}")


def _worker(amb: Ambiente, agora: datetime) -> dict:
    titulo = "Worker de envio"
    if not amb.worker_ativo:
        return _item("worker", titulo, ATENCAO, "Desligado (WORKER_ATIVO=false): nenhuma abordagem sai.")
    if amb.ultima_rodada is None:
        return _item("worker", titulo, ATENCAO, "Ligado, mas ainda não completou uma rodada.")
    atraso = agora - amb.ultima_rodada
    if atraso > WORKER_PARADO_APOS:
        return _item("worker", titulo, FALHA, f"Parado: a última rodada foi {_ha(atraso)}.")
    return _item("worker", titulo, OK, f"Rodando. Última rodada {_ha(atraso)}.")


def _ia(amb: Ambiente, eventos: list[dict], ultimo_uso: datetime | None, agora: datetime) -> dict:
    erros = [e for e in eventos if e["tipo"] == "erro" and (e.get("dados") or {}).get("etapa") == "agente"]
    if erros:
        return _item("ia", "IA", ATENCAO,
                     f"{_plural(len(erros), 'erro', 'erros')} na chamada ao modelo em 24 h. "
                     "As mensagens ficam pendentes e são tentadas de novo.")
    if ultimo_uso:
        return _item("ia", "IA", OK, f"{amb.modelo}. Última resposta {_ha(agora - ultimo_uso)}.")
    return _item("ia", "IA", INFO, f"{amb.modelo}. Nenhuma chamada registrada ainda.")


def _modo_teste(amb: Ambiente) -> dict:
    if amb.modo_teste:
        return _item("modo_teste", "Modo de teste", OK,
                     f"Ligado: só envia para {_plural(amb.total_permitidos, 'número liberado', 'números liberados')}.")
    return _item("modo_teste", "Modo de teste", ATENCAO, "Desligado: as mensagens podem ir para leads reais.")


async def _numero(repo: Repo, amb: Ambiente, produto: str, nome: str, campanhas: list[dict],
                  eventos: list[dict], pausas: list[dict], agora: datetime) -> dict:
    do_produto = [c for c in campanhas if c["produto"] == produto]
    principal = next((c for c in do_produto if c["ativa"]), do_produto[0] if do_produto else None)
    instancia = principal["instancia_evolution"] if principal else None
    ids = {c["id"] for c in do_produto}
    conversas = f"/conversas?produto={produto.replace('_', '-')}"

    itens = [await _conexao(amb, instancia), _webhook(amb, instancia, agora)]

    if principal is None:
        sem = "Nenhuma campanha deste produto ainda."
        itens.append(_item("campanha", "Campanha ligada ao número", INFO, sem, ("Criar campanha", "/campanhas")))
        itens += [
            _item("ativa", "Campanha ativa", INFO, sem),
            _item("envios_hoje", "Envios de hoje", INFO, sem),
            _item("aquecimento", "Aquecimento do chip", INFO, sem),
        ]
    else:
        itens.append(_campanha_ligada(principal, do_produto, campanhas, produto))
        itens.append(_ativa(principal, pausas))
        itens.append(await _envios_hoje(repo, amb, principal, agora))
        itens.append(_aquecimento(principal, agora.astimezone(ZoneInfo(amb.fuso)).date()))

    itens.append(_item("bloqueios", "Bloqueios e denúncias", INFO,
                       "Ainda não medido: a Evolution não avisa quando um contato bloqueia ou denuncia."))
    itens.append(await _taxa_resposta(repo, do_produto))

    divergentes = [e for e in eventos if e["tipo"] == "instancia_divergente"
                   and instancia and (e.get("dados") or {}).get("recebida_em") == instancia]
    if divergentes:
        itens.append(_item("numero_errado", "Mensagens no número errado (24 h)", ATENCAO,
                           f"{_plural(len(divergentes), 'lead de outro produto escreveu', 'leads de outro produto escreveram')} "
                           "neste número. A IA não respondeu.", ("Abrir conversas", conversas)))
    else:
        itens.append(_item("numero_errado", "Mensagens no número errado (24 h)", OK, "Nenhuma."))

    erros = [e for e in eventos if e["tipo"] == "erro" and e.get("campanha_id") in ids
             and (e.get("dados") or {}).get("etapa") in ("envio", "abertura")]
    if erros:
        ultimo = erros[0].get("dados") or {}
        motivo = str(ultimo.get("erro") or ultimo.get("motivo") or "sem detalhe")[:120]
        itens.append(_item("erros_envio", "Erros de envio (24 h)", FALHA if len(erros) >= 3 else ATENCAO,
                           f"{_plural(len(erros), 'erro', 'erros')}. Último: {motivo}", ("Abrir conversas", conversas)))
    else:
        itens.append(_item("erros_envio", "Erros de envio (24 h)", OK, "Nenhum."))

    return {
        "produto": produto,
        "nome": nome,
        "instancia": instancia,
        "campanha": {"id": principal["id"], "nome": principal["nome"]} if principal else None,
        "itens": itens,
    }


async def _conexao(amb: Ambiente, instancia: str | None) -> dict:
    titulo = "Conexão com a Evolution"
    if not instancia:
        return _item("conexao", titulo, INFO, "Sem campanha, então não há instância para consultar.")
    try:
        estado = await amb.whatsapp.estado_conexao(instancia)
    except Exception as erro:
        return _item("conexao", titulo, FALHA, f"Não consegui consultar a instância {instancia}: {str(erro)[:120]}",
                     ("Ver WhatsApp", "/configuracoes"))
    if estado == "open":
        return _item("conexao", titulo, OK, f"Conectado (instância {instancia}).")
    if estado == "connecting":
        return _item("conexao", titulo, ATENCAO, f"Conectando (instância {instancia}).", ("Ver WhatsApp", "/configuracoes"))
    return _item("conexao", titulo, FALHA, f"Desconectado (instância {instancia}, estado {estado or 'desconhecido'}).",
                 ("Reconectar", "/configuracoes"))


def _webhook(amb: Ambiente, instancia: str | None, agora: datetime) -> dict:
    titulo = "Webhook recebendo"
    if not instancia:
        return _item("webhook", titulo, INFO, "Sem campanha, então não há instância para acompanhar.")
    ultimo = amb.ultimo_webhook.get(instancia)
    if ultimo:
        return _item("webhook", titulo, OK, f"Último evento {_ha(agora - ultimo)}.")
    return _item("webhook", titulo, INFO,
                 f"Nenhum evento desde que o backend ligou, às {_hora(amb.ligado_em, amb.fuso)}.")


def _campanha_ligada(principal: dict, do_produto: list[dict], todas: list[dict], produto: str) -> dict:
    titulo = "Campanha ligada ao número"
    instancia = principal["instancia_evolution"]
    distintas = {c["instancia_evolution"] for c in do_produto}
    if len(distintas) > 1:
        return _item("campanha", titulo, FALHA,
                     f"As campanhas deste produto usam instâncias diferentes: {', '.join(sorted(distintas))}.",
                     ("Abrir campanhas", "/campanhas"))
    outra = next((c for c in todas if c["produto"] != produto and c["instancia_evolution"] == instancia), None)
    if outra:
        return _item("campanha", titulo, FALHA,
                     f"A instância {instancia} também é usada pela campanha {outra['nome']}, de outro produto.",
                     ("Abrir campanha", f"/campanhas/{principal['id']}"))
    return _item("campanha", titulo, OK, f"{principal['nome']} usa a instância {instancia}.")


def _ativa(principal: dict, pausas: list[dict]) -> dict:
    if principal["ativa"]:
        return _item("ativa", "Campanha ativa", OK, "Ativa.")
    pausa = next((e for e in pausas if (e.get("dados") or {}).get("campanha_id") == principal["id"]), None)
    if pausa:
        d = pausa["dados"]
        detalhe = (f"Pausada automaticamente: {d.get('responderam', 0)} de {d.get('abordados', 0)} responderam. "
                   "Revise o roteiro antes de religar.")
    else:
        detalhe = "Pausada. Nenhuma abordagem nova sai deste número."
    return _item("ativa", "Campanha ativa", ATENCAO, detalhe, ("Abrir campanha", f"/campanhas/{principal['id']}"))


async def _envios_hoje(repo: Repo, amb: Ambiente, principal: dict, agora: datetime) -> dict:
    local = agora.astimezone(ZoneInfo(amb.fuso))
    inicio = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    feitos = await repo.abordados_hoje(principal["id"], inicio)
    limite = limite_do_dia(principal, local.date())
    if feitos >= limite:
        return _item("envios_hoje", "Envios de hoje", INFO, f"{feitos} de {limite}: limite do dia atingido.")
    return _item("envios_hoje", "Envios de hoje", OK, f"{feitos} de {limite}.")


def _aquecimento(principal: dict, hoje: date) -> dict:
    titulo = "Aquecimento do chip"
    teto = principal["limite_diario"]
    if principal.get("aquecimento"):
        hoje_ate = limite_do_dia(principal, hoje)
        if hoje_ate >= teto:
            return _item("aquecimento", titulo, OK, f"Ligado e já no limite de {teto} por dia.")
        chega = dia_do_teto(principal, hoje)
        return _item("aquecimento", titulo, OK,
                     f"Ligado: hoje até {hoje_ate} por dia, subindo {AQUECIMENTO_PASSO} por semana "
                     f"até {teto} (em {chega:%d/%m}).")
    if teto > LIMITE_AQUECIMENTO:
        return _item("aquecimento", titulo, ATENCAO,
                     f"Desligado, com limite de {teto} por dia, acima dos {LIMITE_AQUECIMENTO} recomendados "
                     "para o chip novo.", ("Abrir campanha", f"/campanhas/{principal['id']}"))
    return _item("aquecimento", titulo, INFO, f"Desligado: limite fixo de {teto} por dia.")


async def _taxa_resposta(repo: Repo, do_produto: list[dict]) -> dict:
    titulo = "Taxa de resposta"
    abordados = responderam = 0
    for c in do_produto:
        contagem = await repo.contagem_status(c["id"])
        abordados += sum(v for k, v in contagem.items() if k not in ("novo", "na_fila"))
        responderam += sum(v for k, v in contagem.items() if k in RESPONDERAM)
    if abordados < MIN_ABORDAGENS_PARA_PAUSA:
        return _item("taxa_resposta", titulo, INFO,
                     f"{responderam} de {abordados} responderam. A checagem vale a partir de "
                     f"{MIN_ABORDAGENS_PARA_PAUSA} abordagens.")
    taxa = responderam / abordados
    texto = f"{taxa:.0%}".replace(".", ",")
    if taxa < TAXA_MINIMA_RESPOSTA:
        return _item("taxa_resposta", titulo, FALHA,
                     f"{texto} ({responderam} de {abordados}): abaixo de 3%, o envio pausa sozinho.")
    return _item("taxa_resposta", titulo, OK, f"{texto} ({responderam} de {abordados}).")
