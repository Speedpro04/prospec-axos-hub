"""Atendimento de mensagens recebidas (AGENT.md, seção 5; PRD RF06, RF07, RF09, RF10).

1. O webhook grava a mensagem (idempotente pelo id da Evolution).
2. Eco do próprio sistema: ignora. Mensagem `fromMe` que não saiu do sistema:
   o Marcos respondeu pelo celular, a conversa vira `humano`.
3. Opt-out por palavra-chave é tratado sem chamar o modelo.
4. Espera alguns segundos para juntar mensagens seguidas e chama o agente.
5. Se a IA escolheu um arquivo da campanha (enviar_midia), ele sai logo depois do texto.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone

from app.agente.ferramentas import Contexto
from app.agente.nucleo import Agente
from app.avisos import TIPOS_AVISO
from app.horario import agora
from app.midia_info import LINK_ENVIO_SEG, nome_para_o_lead, texto_da_mensagem
from app.repo import CONFIG_PADRAO, Repo
from app.whatsapp.base import EnvioBloqueado, MensagemRecebida, ProviderProtegido

log = logging.getLogger(__name__)

PALAVRAS_OPTOUT = {"sair", "parar", "pare", "stop", "cancelar", "descadastrar", "remover"}
CONFIRMACAO_OPTOUT = "Tudo certo, não vou mais te enviar mensagens. Obrigado pela atenção."
STATUS_SEM_IA = {"optout", "perdido"}


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return "".join(c for c in sem_acento.lower() if c.isalnum() or c == " ").strip()


def eh_optout(texto: str) -> bool:
    return _normalizar(texto) in PALAVRAS_OPTOUT


def tempo_digitando_ms(texto: str) -> int:
    """De 2 a 6 segundos, proporcional ao tamanho."""
    return int(min(6000, max(2000, len(texto) * 45)))


def _agora_utc() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Atendimento:
    repo: Repo
    whatsapp: ProviderProtegido
    agente: Agente
    fuso: str
    numero_aviso: str = ""
    espera_seg: float = 8.0
    max_historico: int = 30
    max_respostas_ia: int = 20

    def __post_init__(self) -> None:
        self._timers: dict[str, asyncio.Task] = {}
        self._travas: dict[str, asyncio.Lock] = {}
        self._config: dict | None = None
        self._config_em = 0.0

    # --- configurações do painel (public.configuracoes) ------------------
    async def configuracoes(self, validade_seg: float = 30.0) -> dict:
        """Lê as configurações com um cache curto. Se o banco falhar, segue com a última lida ou o padrão."""
        if self._config is not None and time.monotonic() - self._config_em < validade_seg:
            return self._config
        try:
            self._config = await self.repo.configuracoes()
            self._config_em = time.monotonic()
        except Exception:
            log.exception("Falha ao ler as configurações; seguindo com as últimas conhecidas")
            if self._config is None:
                return dict(CONFIG_PADRAO)
        return self._config

    def esquecer_configuracoes(self) -> None:
        """Depois de salvar pelo painel: a próxima leitura vai ao banco."""
        self._config = None

    # --- avisos ao Marcos -------------------------------------------------
    async def avisar(self, texto: str, instancia: str, tipo: str = "handoff") -> None:
        """Manda o aviso para o número das Configurações (ou NUMERO_AVISO_MARCOS, se a tela não tiver número)."""
        cfg = await self.configuracoes()
        chave = TIPOS_AVISO.get(tipo)
        if chave and not cfg.get(chave, True):
            log.info("Aviso desligado nas Configurações (%s): %s", tipo, texto)
            return
        numero = cfg.get("numero_aviso") or self.numero_aviso
        if not numero:
            log.info("Aviso (sem número configurado): %s", texto)
            return
        try:
            await self.whatsapp.enviar_texto(instancia, numero, texto)
        except Exception:  # aviso nunca derruba o atendimento
            log.exception("Falha ao avisar o Marcos")

    # --- envio com registro ----------------------------------------------
    async def enviar(self, campanha: dict, lead: dict, conversa: dict, texto: str, autor: str = "ia") -> bool:
        try:
            msg_id = await self.whatsapp.enviar_texto(
                campanha["instancia_evolution"], lead["telefone"], texto, tempo_digitando_ms(texto))
        except EnvioBloqueado:
            await self.repo.registrar_evento(lead["id"], "envio_bloqueado_modo_teste", {"texto": texto})
            return False
        except Exception as erro:
            log.exception("Falha ao enviar para %s", lead["telefone"])
            await self.repo.registrar_evento(lead["id"], "erro", {"etapa": "envio", "erro": str(erro)[:500]})
            return False
        await self.repo.inserir_mensagem(conversa["id"], "saida", autor, texto, evolution_id=msg_id)
        momento = _agora_utc()
        await self.repo.atualizar_conversa(conversa["id"], ultima_mensagem_em=momento, ultima_saida_em=momento)
        return True

    async def enviar_midia(self, campanha: dict, lead: dict, conversa: dict, midia: dict) -> bool:
        """Envia um arquivo da campanha. A Evolution baixa por um link assinado que dura poucos minutos."""
        try:
            url = await self.repo.link_arquivo(midia["caminho"], LINK_ENVIO_SEG)
            msg_id = await self.whatsapp.enviar_midia(campanha["instancia_evolution"], lead["telefone"],
                                                      midia["tipo"], url, nome_para_o_lead(midia), midia["mime"])
        except EnvioBloqueado:
            await self.repo.registrar_evento(lead["id"], "envio_bloqueado_modo_teste", {"midia": midia["nome"]})
            return False
        except Exception as erro:
            log.exception("Falha ao enviar o arquivo %s para %s", midia["id"], lead["telefone"])
            await self.repo.registrar_evento(lead["id"], "erro", {"etapa": "envio_midia", "midia": midia["nome"],
                                                                  "erro": type(erro).__name__})
            return False
        await self.repo.inserir_mensagem(conversa["id"], "saida", "ia", texto_da_mensagem(midia),
                                         evolution_id=msg_id, midia_id=midia["id"])
        momento = _agora_utc()
        await self.repo.atualizar_conversa(conversa["id"], ultima_mensagem_em=momento, ultima_saida_em=momento)
        return True

    # --- webhook ---------------------------------------------------------
    async def receber(self, msg: MensagemRecebida) -> str:
        """Processa uma mensagem do webhook. Devolve o que foi feito (para log e testes)."""
        if msg.de_mim and self.whatsapp.eh_eco(msg):
            return "eco"

        lead = await self.repo.lead_por_telefone(msg.telefone)
        if lead is None:
            if not msg.de_mim:
                log.info("Mensagem de número fora da base: %s", msg.telefone)
                await self.repo.registrar_evento(None, "contato_desconhecido",
                                                 {"telefone": msg.telefone, "texto": msg.texto[:500],
                                                  "nome": msg.nome_contato})
                await self.avisar(f"Mensagem de um número fora da base ({msg.telefone}): {msg.texto[:200]}",
                                  msg.instancia, "fora_do_esperado")
            return "desconhecido"

        conversa = await self.repo.obter_ou_criar_conversa(lead["id"])
        momento = _agora_utc()

        if msg.de_mim:  # o Marcos respondeu pelo celular
            gravada = await self.repo.inserir_mensagem(conversa["id"], "saida", "humano", msg.texto,
                                                       evolution_id=msg.evolution_id)
            if gravada is None:
                return "duplicada"
            await self.repo.atualizar_conversa(conversa["id"], modo="humano",
                                               ultima_mensagem_em=momento, ultima_saida_em=momento)
            if conversa["modo"] != "humano":
                await self.repo.registrar_evento(lead["id"], "handoff", {"motivo": "Marcos respondeu pelo celular"})
            self._cancelar(conversa["id"])
            return "humano_assumiu"

        gravada = await self.repo.inserir_mensagem(conversa["id"], "entrada", "lead", msg.texto,
                                                   evolution_id=msg.evolution_id, processada=False)
        if gravada is None:
            return "duplicada"
        await self.repo.atualizar_conversa(conversa["id"], ultima_mensagem_em=momento, ultima_entrada_em=momento)
        if lead["status"] in ("na_fila", "abordado", "sem_resposta"):
            await self.repo.atualizar_lead(lead["id"], status="respondeu")
            await self.repo.registrar_evento(lead["id"], "respondeu", {})

        if await self.repo.em_optout(lead["telefone"]) or lead["status"] in STATUS_SEM_IA:
            await self.repo.marcar_processadas([gravada["id"]])
            return "sem_ia"

        if eh_optout(msg.texto):
            await self._optout_direto(lead, conversa, gravada["id"])
            return "optout"

        if conversa["modo"] != "ia":
            return "modo_" + conversa["modo"]

        # Um número por produto: a IA só responde se a mensagem chegou no número da campanha do lead.
        campanha = await self.repo.campanha(lead["campanha_id"])
        if campanha and msg.instancia and msg.instancia != campanha["instancia_evolution"]:
            await self.repo.marcar_processadas([gravada["id"]])
            await self.repo.registrar_evento(lead["id"], "instancia_divergente",
                                             {"recebida_em": msg.instancia,
                                              "campanha": campanha["instancia_evolution"]})
            await self.avisar(f"O lead {lead['telefone']} escreveu no número {msg.instancia}, que não é o da "
                              f"campanha dele. A IA não respondeu. Mensagem: {msg.texto[:200]}",
                              campanha["instancia_evolution"], "fora_do_esperado")
            return "instancia_divergente"

        self._agendar(conversa["id"])
        return "agendado"

    async def _optout_direto(self, lead: dict, conversa: dict, mensagem_id: str) -> None:
        await self.repo.registrar_optout(lead["telefone"], "palavra-chave")
        await self.repo.atualizar_lead(lead["id"], status="optout")
        await self.repo.registrar_evento(lead["id"], "optout", {"motivo": "palavra-chave"})
        await self.repo.marcar_processadas([mensagem_id])
        self._cancelar(conversa["id"])
        campanha = await self.repo.campanha(lead["campanha_id"])
        await self.enviar(campanha, lead, conversa, CONFIRMACAO_OPTOUT, autor="ia")

    # --- agrupamento -----------------------------------------------------
    def cancelar(self, conversa_id: str) -> None:
        """Desiste da resposta da IA que estava para sair (o Marcos assumiu ou pausou)."""
        self._cancelar(conversa_id)

    def agendar(self, conversa_id: str) -> None:
        """Pede à IA para responder o que ficou pendente (conversa devolvida à IA)."""
        self._agendar(conversa_id)

    def _cancelar(self, conversa_id: str) -> None:
        tarefa = self._timers.pop(conversa_id, None)
        if tarefa and not tarefa.done() and tarefa is not asyncio.current_task():
            tarefa.cancel()

    def _agendar(self, conversa_id: str) -> None:
        self._cancelar(conversa_id)
        self._timers[conversa_id] = asyncio.create_task(self._esperar_e_processar(conversa_id))

    async def _esperar_e_processar(self, conversa_id: str) -> None:
        try:
            await asyncio.sleep(self.espera_seg)
        except asyncio.CancelledError:
            return
        self._timers.pop(conversa_id, None)
        try:
            await self.processar_conversa(conversa_id)
        except Exception:
            log.exception("Erro ao processar a conversa %s", conversa_id)

    async def aguardar_pendentes(self) -> None:
        """Usado nos testes e no desligamento: espera as respostas agendadas."""
        while self._timers:
            await asyncio.gather(*list(self._timers.values()), return_exceptions=True)

    # --- resposta do agente ---------------------------------------------
    async def processar_conversa(self, conversa_id: str) -> None:
        trava = self._travas.setdefault(conversa_id, asyncio.Lock())
        async with trava:
            pendentes = await self.repo.pendentes(conversa_id)
            if not pendentes:
                return
            conversa = await self.repo.conversa(conversa_id)
            lead = await self.repo.lead(conversa["lead_id"])
            campanha = await self.repo.campanha(lead["campanha_id"])
            ids = [m["id"] for m in pendentes]

            if conversa["modo"] != "ia" or lead["status"] in STATUS_SEM_IA:
                await self.repo.marcar_processadas(ids)
                return

            instancia = campanha["instancia_evolution"]

            async def avisar(texto: str, tipo: str = "handoff") -> None:
                await self.avisar(texto, instancia, tipo)

            if conversa["respostas_ia"] >= self.max_respostas_ia:
                await self.repo.atualizar_conversa(conversa_id, modo="humano")
                await self.repo.registrar_evento(lead["id"], "handoff", {"motivo": "limite de respostas da IA"})
                await avisar(f"Conversa com {lead['telefone']} passou do limite de respostas da IA e está com você.")
                await self.repo.marcar_processadas(ids)
                return

            historico = await self.repo.historico(conversa_id, self.max_historico)
            midias = await self.repo.midias(campanha["id"])
            ctx = Contexto(repo=self.repo, campanha=campanha, lead=lead, conversa=conversa, avisar=avisar,
                           midias=midias, midias_enviadas={m["midia_id"] for m in historico if m.get("midia_id")})
            try:
                resultado = await self.agente.responder(ctx, historico, agora(self.fuso))
            except Exception as erro:
                log.exception("Erro na chamada ao modelo")
                await self.repo.registrar_evento(lead["id"], "erro", {"etapa": "agente", "erro": str(erro)[:500]})
                return  # as mensagens ficam pendentes para nova tentativa

            await self.repo.registrar_uso(conversa_id, self.agente_modelo, resultado.uso, resultado.custo_usd)
            await self.repo.marcar_processadas(ids)

            if resultado.motivo_parada:
                await self.repo.atualizar_conversa(conversa_id, modo="humano")
                await self.repo.registrar_evento(lead["id"], "handoff", {"motivo": resultado.motivo_parada})
                await avisar(f"A IA parou ({resultado.motivo_parada}) na conversa com {lead['telefone']}. "
                             "Ela está com você agora.")
                return

            if resultado.texto:
                await asyncio.sleep(random.uniform(0.5, 1.5))
                if not await self.enviar(campanha, lead, conversa, resultado.texto, autor="ia"):
                    return  # o texto não saiu: o arquivo também não vai
                await self.repo.atualizar_conversa(conversa_id, respostas_ia=conversa["respostas_ia"] + 1)
            for midia in ctx.midias_para_enviar:
                await asyncio.sleep(random.uniform(1.0, 2.5))
                await self.enviar_midia(campanha, lead, conversa, midia)

    @property
    def agente_modelo(self) -> str:
        return getattr(self.agente, "_modelo", "desconhecido")
