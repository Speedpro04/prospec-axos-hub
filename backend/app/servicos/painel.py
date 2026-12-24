"""Ações da tela de Conversas que mexem na conversa ou no lead (PAINEL.md, seção 4.3).

O painel só lê o banco direto (RLS). Tudo o que grava ou envia passa por aqui, pelo backend:
- assumir, devolver à IA e pausar a conversa;
- responder como o Marcos (sai pelo WhatsApp, com as travas do modo de teste);
- mudar o status do lead e salvar a observação.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from app.funil import STATUS
from app.repo import Repo
from app.servicos.atendimento import Atendimento

ENCERRADOS = {"optout", "perdido"}

# Status escolhido no painel que conta no funil das Medições: grava o mesmo evento da IA.
EVENTO_DO_STATUS = {"respondeu": "respondeu", "qualificado": "qualificou", "agendado": "agendou",
                    "perdido": "perdido", "optout": "optout"}


class NaoEncontrado(Exception):
    """Conversa ou lead que não existe (404)."""


class AcaoNegada(Exception):
    """Ação que não vale para o estado atual (409). A mensagem vai para a tela."""


class FalhaEnvio(Exception):
    """O WhatsApp não aceitou a mensagem (424)."""


@dataclass
class AcoesPainel:
    repo: Repo
    atendimento: Atendimento

    async def _conversa_e_lead(self, conversa_id: str) -> tuple[dict, dict]:
        conversa = await self.repo.conversa(conversa_id)
        if conversa is None:
            raise NaoEncontrado("Conversa não encontrada.")
        lead = await self.repo.lead(conversa["lead_id"])
        if lead is None:
            raise NaoEncontrado("Lead da conversa não encontrado.")
        return conversa, lead

    async def assumir(self, conversa_id: str) -> None:
        conversa, lead = await self._conversa_e_lead(conversa_id)
        await self.atendimento.cancelar(conversa_id)
        if conversa["modo"] == "humano":
            return
        await self.repo.atualizar_conversa(conversa_id, modo="humano")
        await self.repo.registrar_evento(lead["id"], "handoff", {"motivo": "Marcos assumiu pelo painel"})

    async def devolver(self, conversa_id: str) -> None:
        conversa, lead = await self._conversa_e_lead(conversa_id)
        if lead["status"] in ENCERRADOS or await self.repo.em_optout(lead["telefone"]):
            raise AcaoNegada("A IA não conversa com quem saiu da prospecção (opt-out ou perdido).")
        if conversa["modo"] == "ia":
            return
        # a IA ganha de novo o limite de respostas: foi o Marcos quem decidiu devolver
        await self.repo.atualizar_conversa(conversa_id, modo="ia", respostas_ia=0)
        await self.repo.registrar_evento(lead["id"], "devolvida_ia", {})
        if await self.repo.pendentes(conversa_id):
            await self.atendimento.agendar(conversa_id)

    async def recomecar(self, conversa_id: str) -> None:
        """A IA começa a conversa do zero: esquece as mensagens até agora, sem apagar nada.

        Para testes (Marcos, 21/12/2026: "Não apague"). A tela do painel fica limpa e a conversa de
        antes abre em "Ver conversa anterior" (24/12/2026); a IA só lê o que chegar depois de
        `reiniciada_em` e volta para a entrada suave e a pergunta do nome.
        O resumo que a IA escreveu sai do lead (ele leva o nome da pessoa) e fica guardado no evento.
        Quem estava agendado volta a "respondeu": a ligação antiga libera o horário na agenda do Marcos.
        """
        conversa, lead = await self._conversa_e_lead(conversa_id)
        if lead["status"] in ENCERRADOS or await self.repo.em_optout(lead["telefone"]):
            raise AcaoNegada("A IA não conversa com quem saiu da prospecção (opt-out ou perdido).")
        dados = {"modo_anterior": conversa["modo"]}
        await self.atendimento.cancelar(conversa_id)
        pendentes = await self.repo.pendentes(conversa_id)
        if pendentes:
            await self.repo.marcar_processadas([m["id"] for m in pendentes])
        await self.repo.atualizar_conversa(conversa_id, modo="ia", respostas_ia=0,
                                           reiniciada_em=datetime.now(timezone.utc))
        if lead.get("resumo"):
            dados["resumo_anterior"] = lead["resumo"]
            await self.repo.atualizar_lead(lead["id"], resumo=None)
        if lead["status"] == "agendado":
            dados["status_anterior"] = "agendado"
            await self.repo.atualizar_lead(lead["id"], status="respondeu")
        await self.repo.registrar_evento(lead["id"], "recomecada_ia", dados)

    async def pausar(self, conversa_id: str) -> None:
        conversa, lead = await self._conversa_e_lead(conversa_id)
        await self.atendimento.cancelar(conversa_id)
        if conversa["modo"] == "pausada":
            return
        await self.repo.atualizar_conversa(conversa_id, modo="pausada")
        await self.repo.registrar_evento(lead["id"], "pausada", {})

    async def responder(self, conversa_id: str, texto: str) -> None:
        texto = texto.strip()
        if not texto:
            raise AcaoNegada("Escreva a mensagem antes de enviar.")
        conversa, lead = await self._conversa_e_lead(conversa_id)
        if conversa["modo"] != "humano":
            raise AcaoNegada("Assuma a conversa para escrever.")
        if lead["status"] == "optout" or await self.repo.em_optout(lead["telefone"]):
            raise AcaoNegada("Este contato pediu para não receber mensagens. Nada foi enviado.")
        if not self.atendimento.whatsapp.pode_enviar(lead["telefone"]):
            raise AcaoNegada("Modo de teste: este número não está na lista de permitidos. Nada foi enviado.")
        campanha = await self.repo.campanha(lead["campanha_id"])
        if campanha is None:
            raise NaoEncontrado("Campanha do lead não encontrada.")
        if not await self.atendimento.enviar(campanha, lead, conversa, texto, autor="humano"):
            raise FalhaEnvio("O WhatsApp não aceitou a mensagem. Confira a conexão do número em Verificações.")

    async def alterar_lead(self, lead_id: str, status: str | None = None, observacao: str | None = None) -> None:
        lead = await self.repo.lead(lead_id)
        if lead is None:
            raise NaoEncontrado("Lead não encontrado.")
        anterior = lead["status"]
        campos: dict = {}
        if observacao is not None:
            campos["observacao"] = observacao.strip()[:2000] or None

        if status is not None and status != anterior:
            if status not in STATUS:
                raise AcaoNegada("Status desconhecido.")
            if anterior == "optout":
                raise AcaoNegada("Opt-out não pode ser desfeito: o contato pediu para não receber mensagens.")
            campos["status"] = status
            if status == "optout":
                await self.repo.registrar_optout(lead["telefone"], "registrado pelo Marcos no painel")

        if campos:
            await self.repo.atualizar_lead(lead_id, **campos)
        if "status" in campos:
            tipo = EVENTO_DO_STATUS.get(campos["status"], "status_alterado")
            await self.repo.registrar_evento(lead_id, tipo, {
                "origem": "painel", "de": anterior, "para": campos["status"]})
