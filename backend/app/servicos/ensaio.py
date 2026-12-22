"""Ensaio do scheduler no número de teste (Marcos, 22/12/2026).

"5 antes do almoço e 5 depois do almoço, como se estivesse prospectando." Cada linha de `public.ensaios`
é uma abordagem: a conversa do lead de teste recomeça do zero e a IA manda a primeira mensagem, pelo mesmo
caminho da prospecção de verdade (`Envio.abordar`).

Travas: só roda com o modo de teste ligado e com o telefone na lista de permitidos. Não olha campanha ativa
nem fila, então nenhum outro lead é abordado, e por isso não depende de WORKER_ATIVO.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.horario import agora, dentro_da_janela
from app.servicos.envio import Envio
from app.servicos.painel import AcaoNegada, AcoesPainel

log = logging.getLogger(__name__)

FOLGA = timedelta(minutes=10)  # não corta uma conversa em andamento: espera 10 minutos sem mensagem


@dataclass
class Ensaio:
    envio: Envio
    painel: AcoesPainel
    modo_teste: bool
    intervalo_seg: float = 30.0

    async def rodar_sempre(self) -> None:
        while True:
            if self.envio.lider is None or self.envio.lider.ativo:
                try:
                    await self.rodada()
                except Exception:
                    log.exception("Erro no ensaio do scheduler")
            await asyncio.sleep(self.intervalo_seg)

    async def rodada(self, momento: datetime | None = None) -> str:
        """Faz no máximo uma abordagem. Devolve o que fez (para testes)."""
        if not self.modo_teste:
            return "modo_teste_desligado"
        repo, atendimento = self.envio.repo, self.envio.atendimento
        momento = momento or agora(self.envio.fuso)
        # só as linhas de hoje: o que ficou de um dia anterior não sai atrasado
        inicio_do_dia = momento.replace(hour=0, minute=0, second=0, microsecond=0)
        linha = await repo.ensaio_vencido(inicio_do_dia.astimezone(timezone.utc), momento.astimezone(timezone.utc))
        if linha is None:
            return "nada"
        lead = await repo.lead(linha["lead_id"])
        campanha = await repo.campanha(lead["campanha_id"])
        if not dentro_da_janela(momento, campanha):
            return "fora_da_janela"
        conversa = await repo.obter_ou_criar_conversa(lead["id"])
        ultima = conversa.get("ultima_mensagem_em")
        if ultima and momento - ultima < FOLGA:
            return "conversa_em_andamento"

        # marca antes de enviar: se algo falhar no meio, a mesma abordagem não sai duas vezes
        await repo.marcar_ensaio(linha["id"], feito_em=datetime.now(timezone.utc), resultado="iniciado")
        resultado = await self._abordar(campanha, lead, conversa, momento, atendimento)
        await repo.marcar_ensaio(linha["id"], resultado=resultado)
        log.info("Ensaio do scheduler: %s", resultado)
        return resultado

    async def _abordar(self, campanha: dict, lead: dict, conversa: dict, momento: datetime, atendimento) -> str:
        if not atendimento.whatsapp.pode_enviar(lead["telefone"]):
            return "numero_nao_permitido"
        try:
            await self.painel.recomecar(conversa["id"])
        except AcaoNegada:
            return "lead_encerrado"  # o teste terminou em opt-out ou perdido: respeita
        try:
            return "abordou" if await self.envio.abordar(campanha, await self.envio.repo.lead(lead["id"]),
                                                         momento) else "falhou"
        except Exception as erro:  # noqa: BLE001 - a próxima abordagem do dia segue
            log.exception("Falha na abordagem de ensaio")
            return f"erro: {type(erro).__name__}"
