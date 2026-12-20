"""Acesso a dados.

`Repo` é a interface usada pelo resto do código. `RepoSupabase` (repo_supabase.py)
fala com o banco de verdade; `RepoMemoria` guarda tudo em memória e serve para os
testes e para o simulador.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Protocol

from app.funil import etapa


def _agora() -> datetime:
    return datetime.now(timezone.utc)


# O mesmo padrão da tabela public.configuracoes (migration 20261220030000_configuracoes.sql)
CONFIG_PADRAO: dict = {
    "numero_aviso": None,
    "aviso_handoff": True,
    "aviso_agendamento": True,
    "aviso_desconectado": True,
    "aviso_campanha_pausada": True,
    "aviso_fora_do_esperado": True,
    "teto_envios_dia": 100,
    "alerta_gasto_reais": None,
    "alerta_cotacao": None,
    "alerta_gasto_avisado_em": None,
    "atualizado_em": None,
    "atualizado_por": None,
}


# O mesmo padrão da tabela public.garimpo (migration 20261221000000_garimpo.sql)
GARIMPO_PADRAO: dict[str, dict] = {
    "programa_atlas": {"termos": ["marina", "clube náutico", "iate clube", "garagem náutica"]},
    "axos_relatorios": {"termos": ["ensaios não destrutivos", "inspeção de solda", "inspeção de equipamentos",
                                   "ultrassom industrial"]},
}


def garimpo_padrao(produto: str) -> dict:
    return {"produto": produto, "ativo": False, "campanha_id": None, "estados": [], "buscas_por_dia": 10,
            "atualizado_em": None, "atualizado_por": None, **GARIMPO_PADRAO[produto]}


class Repo(Protocol):
    async def campanha(self, campanha_id: str) -> dict | None: ...
    async def campanhas_ativas(self) -> list[dict]: ...
    async def atualizar_campanha(self, campanha_id: str, **campos) -> None: ...
    async def criar_campanha(self, campos: dict) -> dict: ...

    async def lead(self, lead_id: str) -> dict | None: ...
    async def lead_por_telefone(self, telefone: str) -> dict | None: ...
    async def atualizar_lead(self, lead_id: str, **campos) -> None: ...
    async def proximo_na_fila(self, campanha_id: str) -> dict | None: ...
    async def abordados_hoje(self, campanha_id: str, desde: datetime) -> int: ...
    async def ultimo_envio(self, campanha_id: str) -> datetime | None: ...
    async def contagem_status(self, campanha_id: str) -> dict[str, int]: ...
    async def leads_aguardando_resposta(self, campanha_id: str) -> list[tuple[dict, dict]]: ...

    async def conversa(self, conversa_id: str) -> dict | None: ...
    async def obter_ou_criar_conversa(self, lead_id: str) -> dict: ...
    async def atualizar_conversa(self, conversa_id: str, **campos) -> None: ...

    async def inserir_mensagem(
        self, conversa_id: str, direcao: str, autor: str, texto: str,
        evolution_id: str | None = None, processada: bool = True,
    ) -> dict | None: ...
    async def historico(self, conversa_id: str, limite: int) -> list[dict]: ...
    async def pendentes(self, conversa_id: str) -> list[dict]: ...
    async def marcar_processadas(self, ids: list[str]) -> None: ...

    async def registrar_evento(self, lead_id: str | None, tipo: str, dados: dict | None = None) -> None: ...
    async def em_optout(self, telefone: str) -> bool: ...
    async def registrar_optout(self, telefone: str, motivo: str) -> None: ...
    async def registrar_uso(self, conversa_id: str | None, modelo: str, uso: dict, custo_usd: float,
                            campanha_id: str | None = None) -> None: ...

    # --- painel (verificações) ---------------------------------------------
    async def campanhas_todas(self) -> list[dict]: ...
    async def eventos_desde(self, desde: datetime, tipos: tuple[str, ...]) -> list[dict]:
        """Eventos dos tipos pedidos, do mais novo ao mais antigo, com `campanha_id` do lead."""
        ...
    async def ultimo_uso_ia(self) -> datetime | None: ...
    async def eh_operador(self, user_id: str) -> bool: ...

    # --- painel (leads) ------------------------------------------------------
    async def telefones_na_base(self, telefones: list[str]) -> set[str]: ...
    async def telefones_em_optout(self, telefones: list[str]) -> set[str]: ...
    async def inserir_leads(self, linhas: list[dict]) -> int:
        """Grava leads novos; telefone que já existe é ignorado. Devolve quantos entraram."""
        ...
    async def atualizar_leads_lote(self, ids: list[str], campos: dict, status_permitidos: set[str]) -> int:
        """Atualiza só os leads cujo status está em `status_permitidos`. Devolve quantos mudaram."""
        ...

    # --- configurações ---------------------------------------------------------
    async def configuracoes(self) -> dict: ...
    async def salvar_configuracoes(self, campos: dict) -> dict: ...
    async def abordados_hoje_total(self, desde: datetime) -> int: ...
    async def custo_desde(self, desde: datetime) -> float: ...

    # garimpo
    async def garimpo_config(self) -> list[dict]: ...
    async def garimpo_produto(self, produto: str) -> dict | None: ...
    async def salvar_garimpo(self, produto: str, campos: dict) -> dict: ...
    async def rodadas_garimpo_desde(self, desde: datetime) -> list[dict]: ...
    async def ultima_rodada_garimpo(self, produto: str) -> dict | None: ...
    async def criar_rodada_garimpo(self, campos: dict) -> dict: ...
    async def atualizar_rodada_garimpo(self, rodada_id: str, campos: dict) -> None: ...
    async def garimpo_vistos(self, fonte: str, produto: str, ids: list[str]) -> set[str]: ...
    async def marcar_vistos_garimpo(self, linhas: list[dict]) -> None: ...


class RepoMemoria:
    """Implementação em memória, com o mesmo comportamento das restrições do banco."""

    def __init__(self) -> None:
        self.campanhas: dict[str, dict] = {}
        self.leads: dict[str, dict] = {}
        self.conversas: dict[str, dict] = {}
        self.mensagens: list[dict] = []
        self.eventos: list[dict] = []
        self.optouts: dict[str, dict] = {}
        self.usos: list[dict] = []
        self.operadores: set[str] = set()
        self.config: dict = dict(CONFIG_PADRAO)
        self.garimpo: dict[str, dict] = {p: garimpo_padrao(p) for p in GARIMPO_PADRAO}
        self.rodadas: list[dict] = []
        self.vistos: dict[tuple[str, str, str], str] = {}

    # --- carga para testes -------------------------------------------------
    def nova_campanha(self, **campos) -> dict:
        base = {
            "id": str(uuid.uuid4()), "nome": "Campanha", "produto": "programa_atlas",
            "nome_atendente": "assistente do Marcos", "site_url": None,
            "objetivo": "agendar uma call de 15 minutos", "roteiro": "",
            "limite_diario": 20, "janela_inicio": "09:00", "janela_fim": "18:00",
            "pausa_almoco_inicio": "12:00", "pausa_almoco_fim": "14:00",
            "intervalo_min_seg": 180, "intervalo_max_seg": 480, "followup_dias": [2, 5],
            "ativa": True, "instancia_evolution": "teste",
            # no banco o aquecimento nasce ligado; aqui desligado, para os testes antigos valerem com limite fixo
            "dias_semana": [1, 2, 3, 4, 5], "aquecimento": False, "aquecimento_desde": None,
        }
        base.update(campos)
        self.campanhas[base["id"]] = base
        return base

    def novo_lead(self, campanha_id: str, telefone: str, **campos) -> dict:
        base = {
            "id": str(uuid.uuid4()), "campanha_id": campanha_id, "nome": None, "telefone": telefone,
            "empresa": None, "cidade": None, "uf": None, "observacao": None, "status": "novo",
            "score": None, "qualificacao": {}, "resumo": None, "abordado_em": None,
            "criado_em": _agora(),
        }
        base.update(campos)
        self.leads[base["id"]] = base
        return base

    # --- campanhas ---------------------------------------------------------
    async def campanha(self, campanha_id):
        return self.campanhas.get(campanha_id)

    async def campanhas_ativas(self):
        return [c for c in self.campanhas.values() if c["ativa"]]

    async def atualizar_campanha(self, campanha_id, **campos):
        self.campanhas[campanha_id].update(campos)

    async def criar_campanha(self, campos):
        return self.nova_campanha(**campos)

    # --- leads -------------------------------------------------------------
    async def lead(self, lead_id):
        return self.leads.get(lead_id)

    async def lead_por_telefone(self, telefone):
        return next((l for l in self.leads.values() if l["telefone"] == telefone), None)

    async def atualizar_lead(self, lead_id, **campos):
        lead = self.leads[lead_id]
        # imita o gatilho leads_etapa_funil do banco
        if "status" in campos and etapa(campos["status"]) != etapa(lead["status"]):
            self.eventos.append({"lead_id": lead_id, "tipo": "etapa", "criado_em": _agora(), "dados": {
                "de": etapa(lead["status"]), "para": etapa(campos["status"]),
                "status_de": lead["status"], "status_para": campos["status"]}})
        lead.update(campos)

    async def proximo_na_fila(self, campanha_id):
        fila = [l for l in self.leads.values() if l["campanha_id"] == campanha_id and l["status"] == "na_fila"]
        fila.sort(key=lambda l: l["criado_em"])
        return fila[0] if fila else None

    async def abordados_hoje(self, campanha_id, desde):
        return sum(
            1 for l in self.leads.values()
            if l["campanha_id"] == campanha_id and l["abordado_em"] and l["abordado_em"] >= desde
        )

    async def ultimo_envio(self, campanha_id):
        datas = [l["abordado_em"] for l in self.leads.values()
                 if l["campanha_id"] == campanha_id and l["abordado_em"]]
        return max(datas) if datas else None

    async def contagem_status(self, campanha_id):
        contagem: dict[str, int] = {}
        for l in self.leads.values():
            if l["campanha_id"] == campanha_id:
                contagem[l["status"]] = contagem.get(l["status"], 0) + 1
        return contagem

    async def leads_aguardando_resposta(self, campanha_id):
        saida = []
        for l in self.leads.values():
            if l["campanha_id"] == campanha_id and l["status"] == "abordado":
                c = next((c for c in self.conversas.values() if c["lead_id"] == l["id"]), None)
                if c and c["modo"] == "ia":
                    saida.append((l, c))
        return saida

    # --- conversas ---------------------------------------------------------
    async def conversa(self, conversa_id):
        return self.conversas.get(conversa_id)

    async def obter_ou_criar_conversa(self, lead_id):
        existente = next((c for c in self.conversas.values() if c["lead_id"] == lead_id), None)
        if existente:
            return existente
        c = {
            "id": str(uuid.uuid4()), "lead_id": lead_id, "modo": "ia", "respostas_ia": 0,
            "followups_enviados": 0, "ultima_mensagem_em": None, "ultima_entrada_em": None,
            "ultima_saida_em": None,
        }
        self.conversas[c["id"]] = c
        return c

    async def atualizar_conversa(self, conversa_id, **campos):
        self.conversas[conversa_id].update(campos)

    # --- mensagens ---------------------------------------------------------
    async def inserir_mensagem(self, conversa_id, direcao, autor, texto, evolution_id=None, processada=True):
        if evolution_id and any(m["evolution_id"] == evolution_id for m in self.mensagens):
            return None  # idempotência (unique no banco)
        m = {
            "id": str(uuid.uuid4()), "conversa_id": conversa_id, "direcao": direcao, "autor": autor,
            "texto": texto, "evolution_id": evolution_id, "processada": processada, "criado_em": _agora(),
        }
        self.mensagens.append(m)
        return m

    async def historico(self, conversa_id, limite):
        ms = [m for m in self.mensagens if m["conversa_id"] == conversa_id]
        return ms[-limite:]

    async def pendentes(self, conversa_id):
        return [m for m in self.mensagens
                if m["conversa_id"] == conversa_id and m["direcao"] == "entrada" and not m["processada"]]

    async def marcar_processadas(self, ids):
        for m in self.mensagens:
            if m["id"] in ids:
                m["processada"] = True

    # --- eventos, opt-out, uso --------------------------------------------
    async def registrar_evento(self, lead_id, tipo, dados=None):
        self.eventos.append({"lead_id": lead_id, "tipo": tipo, "dados": dados or {}, "criado_em": _agora()})

    async def em_optout(self, telefone):
        return telefone in self.optouts

    async def registrar_optout(self, telefone, motivo):
        self.optouts.setdefault(telefone, {"motivo": motivo, "criado_em": _agora()})

    async def registrar_uso(self, conversa_id, modelo, uso, custo_usd, campanha_id=None):
        self.usos.append({"conversa_id": conversa_id, "campanha_id": campanha_id, "modelo": modelo, **uso,
                          "custo_usd": custo_usd, "criado_em": _agora()})

    # --- painel (verificações) ---------------------------------------------
    async def campanhas_todas(self):
        return list(self.campanhas.values())

    async def eventos_desde(self, desde, tipos):
        saida = []
        for e in reversed(self.eventos):
            if e["tipo"] in tipos and e["criado_em"] >= desde:
                lead = self.leads.get(e["lead_id"]) if e["lead_id"] else None
                saida.append({**e, "campanha_id": lead["campanha_id"] if lead else None})
        return saida

    async def ultimo_uso_ia(self):
        return max((u["criado_em"] for u in self.usos), default=None)

    async def eh_operador(self, user_id):
        return user_id in self.operadores

    # --- painel (leads) ------------------------------------------------------
    async def telefones_na_base(self, telefones):
        alvo = set(telefones)
        return {l["telefone"] for l in self.leads.values() if l["telefone"] in alvo}

    async def telefones_em_optout(self, telefones):
        return {t for t in telefones if t in self.optouts}

    async def inserir_leads(self, linhas):
        existentes = {l["telefone"] for l in self.leads.values()}
        entraram = 0
        for linha in linhas:
            if linha["telefone"] in existentes:  # unique no banco
                continue
            campos = {k: v for k, v in linha.items() if k not in ("campanha_id", "telefone")}
            self.novo_lead(linha["campanha_id"], linha["telefone"], **campos)
            existentes.add(linha["telefone"])
            entraram += 1
        return entraram

    async def atualizar_leads_lote(self, ids, campos, status_permitidos):
        mudaram = 0
        for lead_id in ids:
            lead = self.leads.get(lead_id)
            if lead and lead["status"] in status_permitidos:
                await self.atualizar_lead(lead_id, **campos)
                mudaram += 1
        return mudaram

    # --- configurações ---------------------------------------------------------
    async def configuracoes(self):
        return dict(self.config)

    async def salvar_configuracoes(self, campos):
        self.config.update(campos, atualizado_em=_agora())
        return dict(self.config)

    async def abordados_hoje_total(self, desde):
        return sum(1 for l in self.leads.values() if l["abordado_em"] and l["abordado_em"] >= desde)

    async def custo_desde(self, desde):
        return sum(float(u["custo_usd"]) for u in self.usos if u["criado_em"] >= desde)

    # --- garimpo ---------------------------------------------------------------
    async def garimpo_config(self):
        return [dict(g, estados=list(g["estados"]), termos=list(g["termos"])) for g in self.garimpo.values()]

    async def garimpo_produto(self, produto):
        g = self.garimpo.get(produto)
        return dict(g, estados=list(g["estados"]), termos=list(g["termos"])) if g else None

    async def salvar_garimpo(self, produto, campos):
        self.garimpo[produto].update(campos, atualizado_em=_agora())
        return await self.garimpo_produto(produto)

    async def rodadas_garimpo_desde(self, desde):
        return [dict(r) for r in self.rodadas if r["iniciada_em"] >= desde]

    async def ultima_rodada_garimpo(self, produto):
        doproduto = [r for r in self.rodadas if r["produto"] == produto]
        return dict(max(doproduto, key=lambda r: r["iniciada_em"])) if doproduto else None

    async def criar_rodada_garimpo(self, campos):
        rodada = {
            "id": str(uuid.uuid4()), "fonte": "google_maps", "origem": "agenda", "iniciada_em": _agora(),
            "terminada_em": None, "buscas": 0, "encontradas": 0, "novos": 0, "repetidos": 0,
            "sem_telefone": 0, "sem_whatsapp": 0, "optout": 0, "fora_do_perfil": 0, "custo_ia_usd": 0.0,
            "erro": None, **campos,
        }
        self.rodadas.append(rodada)
        return dict(rodada)

    async def atualizar_rodada_garimpo(self, rodada_id, campos):
        for r in self.rodadas:
            if r["id"] == rodada_id:
                r.update(campos)

    async def garimpo_vistos(self, fonte, produto, ids):
        return {i for i in ids if (fonte, i, produto) in self.vistos}

    async def marcar_vistos_garimpo(self, linhas):
        for l in linhas:
            self.vistos[(l["fonte"], l["id_externo"], l["produto"])] = l["resultado"]
