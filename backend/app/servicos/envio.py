"""Worker de envio: primeira abordagem e follow-ups (PRD RF04, RF05, RF13; AGENT.md, seções 6 e 8).

A cada rodada, para cada campanha ativa:
- só envia em dia útil, dentro da janela e fora do almoço;
- respeita o limite diário e um intervalo aleatório entre envios;
- no modo de teste, pula quem não está na lista de números permitidos;
- pausa a campanha se a taxa de resposta ficar abaixo de 3% depois de 50 abordagens;
- para de abordar quando os números juntos chegam ao teto do dia (Configurações);
- a cada 5 minutos confere se os números estão conectados (avisa o Marcos pelo outro número);
- a cada 15 minutos confere o gasto do mês com IA contra o alerta das Configurações.

Só a cópia do backend que é líder (trava no Redis) roda o worker. O próximo envio liberado de
cada campanha e a hora da última rodada ficam no estado compartilhado: reiniciar não encurta o
intervalo entre envios, e a tela de Verificações vê a rodada de qualquer cópia.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from app.agente.nucleo import Agente
from app.estado import Estado, EstadoMemoria, Lider
from app.horario import agora, dentro_da_janela
from app.limites import limite_do_dia
from app.repo import Repo
from app.servicos.atendimento import Atendimento
from app.servicos.campanhas import NOMES_PRODUTO

log = logging.getLogger(__name__)

MIN_ABORDAGENS_PARA_PAUSA = 50
TAXA_MINIMA_RESPOSTA = 0.03
DIAS_PARA_SEM_RESPOSTA = 3
RESPONDERAM = {"respondeu", "qualificado", "agendado", "perdido", "optout"}
VIGIA_CONEXAO_SEG = 300
VIGIA_GASTO_SEG = 900
ULTIMA_RODADA = "ultima_rodada_envio"


def _reais(valor: float) -> str:
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@dataclass
class Envio:
    repo: Repo
    atendimento: Atendimento
    agente: Agente
    fuso: str
    intervalo_rodada_seg: float = 30.0
    estado: Estado = field(default_factory=EstadoMemoria)
    lider: Lider | None = None  # None: roda sempre (testes); com líder, só a cópia que segura a trava
    ultima_rodada: datetime | None = None  # desta cópia; a tela de Verificações usa ultima_rodada_geral()
    _conexao: dict[str, str] = field(default_factory=dict)  # instância -> "ok" ou "fora"
    _vigiou_conexao: float | None = None
    _vigiou_gasto: float | None = None

    async def rodar_sempre(self) -> None:
        log.info("Worker de envio iniciado")
        while True:
            if self.lider is None or self.lider.ativo:
                try:
                    await self.rodada()
                except Exception:
                    log.exception("Erro na rodada do worker de envio")
            await asyncio.sleep(self.intervalo_rodada_seg)

    async def rodada(self, momento: datetime | None = None) -> list[str]:
        """Uma passada por todas as campanhas. Devolve o que fez (para testes)."""
        momento = momento or agora(self.fuso)
        await self._vigiar(momento)
        feito = []
        for campanha in await self.repo.campanhas_ativas():
            feito.append(await self._campanha(campanha, momento))
        self.ultima_rodada = datetime.now(timezone.utc)
        await self.estado.guardar(ULTIMA_RODADA, self.ultima_rodada.isoformat(), 24 * 3600)
        return feito

    async def ultima_rodada_geral(self) -> datetime | None:
        """Última rodada de qualquer cópia do backend (para a tela de Verificações)."""
        try:
            valor = await self.estado.ler(ULTIMA_RODADA)
        except Exception:  # noqa: BLE001 - sem Redis, mostra a desta cópia
            return self.ultima_rodada
        return datetime.fromisoformat(valor) if valor else self.ultima_rodada

    async def _liberado(self, campanha: dict, momento: datetime) -> bool:
        proximo = await self.estado.ler(f"proximo_envio:{campanha['id']}")
        return proximo is None or momento >= datetime.fromisoformat(proximo)

    async def _marcar_envio(self, campanha: dict, momento: datetime) -> None:
        espera = random.randint(campanha["intervalo_min_seg"], campanha["intervalo_max_seg"])
        await self.estado.guardar(f"proximo_envio:{campanha['id']}",
                                  (momento + timedelta(seconds=espera)).isoformat(), espera + 3600)

    async def _campanha(self, campanha: dict, momento: datetime) -> str:
        nome = campanha["nome"]
        if await self._pausar_se_preciso(campanha):
            return f"{nome}: pausada por baixa resposta"
        if not dentro_da_janela(momento, campanha):
            return f"{nome}: fora da janela"
        if self._conexao.get(campanha["instancia_evolution"]) == "fora":
            return f"{nome}: número desconectado"
        if not await self._liberado(campanha, momento):
            return f"{nome}: aguardando intervalo"

        # follow-ups primeiro: quem já foi abordado tem prioridade sobre lead novo
        if await self._followup(campanha, momento):
            await self._marcar_envio(campanha, momento)
            return f"{nome}: follow-up enviado"

        inicio_do_dia = momento.replace(hour=0, minute=0, second=0, microsecond=0)
        limite = limite_do_dia(campanha, momento.date())  # com o aquecimento, sobe por semana
        if await self.repo.abordados_hoje(campanha["id"], inicio_do_dia.astimezone(timezone.utc)) >= limite:
            return f"{nome}: limite diário atingido"
        teto = (await self.atendimento.configuracoes())["teto_envios_dia"]
        if await self.repo.abordados_hoje_total(inicio_do_dia.astimezone(timezone.utc)) >= teto:
            return f"{nome}: teto do dia atingido (todos os números)"

        lead = await self._proximo_lead(campanha)
        if lead is None:
            return f"{nome}: fila vazia"
        if await self.abordar(campanha, lead, momento):
            await self._marcar_envio(campanha, momento)
            return f"{nome}: abordou {lead['telefone']}"
        return f"{nome}: falha ao abordar {lead['telefone']}"

    async def _proximo_lead(self, campanha: dict) -> dict | None:
        # No modo de teste, quem não está na lista de permitidos fica na fila, sem envio.
        lead = await self.repo.proximo_na_fila(campanha["id"])
        if lead is None:
            return None
        if await self.repo.em_optout(lead["telefone"]):
            await self.repo.atualizar_lead(lead["id"], status="optout")
            return None
        if not self.atendimento.whatsapp.pode_enviar(lead["telefone"]):
            return None
        return lead

    async def abordar(self, campanha: dict, lead: dict, momento: datetime) -> bool:
        resultado = await self.agente.primeira_mensagem(campanha, lead, momento, "abertura")
        conversa = await self.repo.obter_ou_criar_conversa(lead["id"])
        if resultado.uso:  # a abertura sorteada não chama o modelo
            await self.repo.registrar_uso(conversa["id"], self.atendimento.agente_modelo, resultado.uso,
                                          resultado.custo_usd)
        if not resultado.texto:
            await self.repo.registrar_evento(lead["id"], "erro",
                                             {"etapa": "abertura", "motivo": resultado.motivo_parada})
            return False
        if not await self.atendimento.enviar(campanha, lead, conversa, resultado.texto):
            return False
        await self.repo.atualizar_lead(lead["id"], status="abordado", abordado_em=datetime.now(timezone.utc))
        await self.repo.registrar_evento(lead["id"], "abordado", {})
        return True

    async def _followup(self, campanha: dict, momento: datetime) -> bool:
        dias = list(campanha.get("followup_dias") or [])
        agora_utc = momento.astimezone(timezone.utc)
        for lead, conversa in await self.repo.leads_aguardando_resposta(campanha["id"]):
            feitos = conversa["followups_enviados"]
            ultima_saida = conversa.get("ultima_saida_em") or lead.get("abordado_em")
            if not lead.get("abordado_em") or not ultima_saida:
                continue
            if feitos >= len(dias):
                if agora_utc - ultima_saida >= timedelta(days=DIAS_PARA_SEM_RESPOSTA):
                    await self.repo.atualizar_lead(lead["id"], status="sem_resposta")
                    await self.repo.registrar_evento(lead["id"], "sem_resposta", {})
                continue
            if agora_utc - lead["abordado_em"] < timedelta(days=dias[feitos]):
                continue
            if not self.atendimento.whatsapp.pode_enviar(lead["telefone"]):
                continue
            tipo = "followup1" if feitos == 0 else "followup2"
            historico = await self.repo.historico(conversa["id"], 10, conversa.get("reiniciada_em"))
            resultado = await self.agente.primeira_mensagem(campanha, lead, momento, tipo, historico)
            await self.repo.registrar_uso(conversa["id"], self.atendimento.agente_modelo, resultado.uso,
                                          resultado.custo_usd)
            if resultado.texto and await self.atendimento.enviar(campanha, lead, conversa, resultado.texto):
                await self.repo.atualizar_conversa(conversa["id"], followups_enviados=feitos + 1)
                await self.repo.registrar_evento(lead["id"], "followup", {"numero": feitos + 1})
                return True
        return False

    async def _pausar_se_preciso(self, campanha: dict) -> bool:
        contagem = await self.repo.contagem_status(campanha["id"])
        abordados = sum(v for k, v in contagem.items() if k not in ("novo", "na_fila"))
        if abordados < MIN_ABORDAGENS_PARA_PAUSA:
            return False
        responderam = sum(v for k, v in contagem.items() if k in RESPONDERAM)
        if responderam / abordados >= TAXA_MINIMA_RESPOSTA:
            return False
        await self.repo.atualizar_campanha(campanha["id"], ativa=False)
        await self.repo.registrar_evento(None, "campanha_pausada",
                                         {"campanha_id": campanha["id"], "abordados": abordados,
                                          "responderam": responderam})
        await self.atendimento.avisar(
            f"Campanha {campanha['nome']} pausada: só {responderam} de {abordados} responderam. "
            "Revise o roteiro antes de religar.", campanha["instancia_evolution"], "campanha_pausada")
        return True

    # --- vigias (conexão dos números e gasto do mês) ---------------------------
    async def _vigiar(self, momento: datetime) -> None:
        agora_mono = time.monotonic()
        if self._vigiou_conexao is None or agora_mono - self._vigiou_conexao >= VIGIA_CONEXAO_SEG:
            self._vigiou_conexao = agora_mono
            try:
                await self.vigiar_conexoes()
            except Exception:
                log.exception("Erro ao conferir a conexão dos números")
        if self._vigiou_gasto is None or agora_mono - self._vigiou_gasto >= VIGIA_GASTO_SEG:
            self._vigiou_gasto = agora_mono
            try:
                await self.vigiar_gasto(momento)
            except Exception:
                log.exception("Erro ao conferir o gasto do mês")

    def anotar_conexao(self, instancia: str, estado: str) -> None:
        """A tela de Configurações viu o número conectado: volta a enviar sem esperar a próxima vigia."""
        if estado == "open":
            self._conexao[instancia] = "ok"

    async def vigiar_conexoes(self) -> list[str]:
        """Confere as instâncias das campanhas ativas. Avisa uma vez quando um número cai."""
        campanhas = {c["instancia_evolution"]: c for c in await self.repo.campanhas_ativas()}
        estados: dict[str, str] = {}
        for instancia in campanhas:
            try:
                estados[instancia] = await asyncio.wait_for(self.atendimento.whatsapp.estado_conexao(instancia), 10)
            except Exception as erro:  # sem resposta da Evolution não dá para dizer que caiu
                log.warning("Não consegui conferir a instância %s: %s", instancia, erro)
        conectadas = [i for i, e in estados.items() if e == "open"]
        avisadas = []
        for instancia, estado in estados.items():
            if estado == "open":
                self._conexao[instancia] = "ok"
                continue
            if estado == "connecting":  # pode ser só uma oscilação: decide na próxima vigia
                continue
            ja_estava_fora = self._conexao.get(instancia) == "fora"
            self._conexao[instancia] = "fora"
            if ja_estava_fora:
                continue
            c = campanhas[instancia]
            await self.repo.registrar_evento(None, "numero_desconectado",
                                             {"instancia": instancia, "estado": estado, "campanha_id": c["id"]})
            texto = (f"O número do {NOMES_PRODUTO.get(c['produto'], c['produto'])} (instância {instancia}) está "
                     f"desconectado do WhatsApp. A campanha {c['nome']} não envia até reconectar em Configurações.")
            if conectadas:
                await self.atendimento.avisar(texto, conectadas[0], "desconectado")
            else:
                log.warning("Nenhum número conectado para avisar: %s", texto)
            avisadas.append(instancia)
        return avisadas

    async def vigiar_gasto(self, momento: datetime) -> bool:
        """Avisa uma vez por mês quando o gasto com IA passa do alerta das Configurações."""
        cfg = await self.atendimento.configuracoes()
        alerta, cotacao = cfg.get("alerta_gasto_reais"), cfg.get("alerta_cotacao")
        if not alerta or not cotacao:
            return False
        hoje = momento.date()
        avisado = cfg.get("alerta_gasto_avisado_em")
        if avisado and (avisado.year, avisado.month) == (hoje.year, hoje.month):
            return False
        inicio_mes = momento.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        gasto = await self.repo.custo_desde(inicio_mes) * cotacao
        if gasto < alerta:
            return False
        await self.repo.salvar_configuracoes({"alerta_gasto_avisado_em": hoje})
        self.atendimento.esquecer_configuracoes()
        campanhas = await self.repo.campanhas_ativas() or await self.repo.campanhas_todas()
        conectadas = [c for c in campanhas if self._conexao.get(c["instancia_evolution"]) != "fora"]
        if not conectadas:
            log.warning("Gasto do mês passou do alerta, mas não há número para avisar.")
            return True
        await self.atendimento.avisar(
            f"O gasto com IA deste mês chegou a {_reais(gasto)} e passou do alerta de {_reais(alerta)} "
            f"(convertido a {_reais(cotacao)} por dólar). Nada foi pausado.",
            conectadas[0]["instancia_evolution"], "gasto")
        return True
