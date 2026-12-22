"""Atendimento de mensagens recebidas (AGENT.md, seção 5; PRD RF06, RF07, RF09, RF10).

1. O webhook grava a mensagem (idempotente pelo id da Evolution).
2. Eco do próprio sistema: ignora. Mensagem `fromMe` que não saiu do sistema:
   o Marcos respondeu pelo celular, a conversa vira `humano`.
3. Opt-out por palavra-chave é tratado sem chamar o modelo.
4. Espera alguns segundos para juntar mensagens seguidas e chama o agente.
   A espera fica na agenda do estado compartilhado (Redis): se o backend reiniciar,
   a resposta sai do mesmo jeito, e só uma cópia do backend responde cada conversa.
5. Se a IA escolheu um arquivo da campanha (enviar_midia), ele sai logo depois do texto.
6. Mandou o site e a pessoa não escreveu em 10 minutos: sai o convite com o teste grátis, uma vez (`agente/convite.py`).
7. Respondeu depois do site e ficou de ver ou de falar depois: dois dias depois sai o retorno, uma vez.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.agente import convite, guarda
from app.agente.ferramentas import Contexto
from app.agente.nucleo import Agente
from app.avisos import TIPOS_AVISO
from app.estado import Estado, EstadoMemoria
from app.horario import agora
from app.midia_info import LINK_ENVIO_SEG, nome_para_o_lead, texto_da_mensagem
from app.repo import CONFIG_PADRAO, Repo
from app.whatsapp.base import EnvioBloqueado, MensagemRecebida, ProviderProtegido

log = logging.getLogger(__name__)

PALAVRAS_OPTOUT = {"sair", "parar", "pare", "stop", "cancelar", "descadastrar", "remover"}
CONFIRMACAO_OPTOUT = "Tudo certo, não vou mais te enviar mensagens. Obrigado pela atenção."
STATUS_SEM_IA = {"optout", "perdido"}
AGENDA = "respostas"           # conversas com resposta da IA para sair (membro = id da conversa)
AGENDA_CONVITE = "convites"     # conversas que receberam o site e esperam o convite (membro = id da conversa)
AGENDA_RETORNO = "retornos"     # conversas paradas depois do site, à espera do retorno de dois dias
TRAVA_CONVERSA_SEG = 300.0     # mais do que qualquer resposta leva; vence sozinha se a cópia cair


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return "".join(c for c in sem_acento.lower() if c.isalnum() or c == " ").strip()


def eh_optout(texto: str) -> bool:
    return _normalizar(texto) in PALAVRAS_OPTOUT


# "Digitando..." de 2 a 5 segundos (Marcos, 21/12/2026: "no máximo 5 segundos"). Na resposta a um lead ele começa
# junto com a IA escrevendo, então a espera total fica perto de agrupamento + 5 s.
DIGITANDO_MS_POR_CARACTERE = 45
DIGITANDO_MIN_MS = 2000
DIGITANDO_MAX_MS = 5000
DIGITANDO_RETOMADA_MS = 1500      # a IA passou dos 5 s: o "digitando..." volta rapidinho antes da mensagem


_PALAVRAS_DE_EMPRESA = {"marina", "nautica", "nautico", "iate", "clube", "ltda", "me", "eireli", "inspecao",
                        "inspecoes", "engenharia", "comercial", "loja", "oficial", "atendimento", "suporte",
                        "vendas", "empresa", "grupo", "servicos", "industria", "tecnologia", "consultoria"}


def nome_de_pessoa(perfil: str | None) -> str | None:
    """Primeiro nome do perfil do WhatsApp, ou None se o perfil não parecer de uma pessoa."""
    if not perfil:
        return None
    limpo = "".join(c if c.isalpha() or c in " '-" else " " for c in perfil).split()
    if not limpo or len(limpo) > 4:
        return None
    if any(_normalizar(p) in _PALAVRAS_DE_EMPRESA for p in limpo):
        return None
    primeiro = limpo[0]
    if len(primeiro) < 2 or primeiro.isupper() and len(primeiro) > 3:
        return None
    return primeiro.capitalize()


def tempo_digitando_ms(texto: str) -> int:
    """Quanto tempo o "digitando..." fica antes da mensagem: de 2 a 5 segundos, pelo tamanho, com variação."""
    base = len(texto) * DIGITANDO_MS_POR_CARACTERE * random.uniform(0.85, 1.15)
    return int(min(DIGITANDO_MAX_MS, max(DIGITANDO_MIN_MS, base)))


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
    estado: Estado = field(default_factory=EstadoMemoria)

    def __post_init__(self) -> None:
        self._rodando: dict[str, asyncio.Task] = {}  # conversas sendo respondidas por esta cópia
        self._presencas: set[asyncio.Task] = set()   # "digitando..." em andamento (guardadas até terminar)
        self._acordar = asyncio.Event()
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
            log.info("Aviso desligado nas Configurações (%s)", tipo)
            return
        numero = cfg.get("numero_aviso") or self.numero_aviso
        if not numero:
            log.info("Aviso sem número configurado (%s)", tipo)
            return
        try:
            await self.whatsapp.enviar_texto(instancia, numero, texto)
        except Exception:  # aviso nunca derruba o atendimento
            log.exception("Falha ao avisar o Marcos")

    # --- envio com registro ----------------------------------------------
    async def enviar(self, campanha: dict, lead: dict, conversa: dict, texto: str, autor: str = "ia",
                     digitando_ms: int | None = None) -> bool:
        """`digitando_ms` None: mostra "digitando..." pelo tamanho do texto. 0: o "digitando..." já foi mostrado."""
        if digitando_ms is None:
            digitando_ms = tempo_digitando_ms(texto)
        try:
            msg_id = await self.whatsapp.enviar_texto(
                campanha["instancia_evolution"], lead["telefone"], texto, digitando_ms)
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
        if msg.de_mim and await self.whatsapp.eh_eco(msg):
            return "eco"

        lead = await self.repo.lead_por_telefone(msg.telefone)
        if lead is None:
            if not msg.de_mim:
                log.info("Mensagem de número fora da base: %s", msg.telefone)
                # Pode ser conversa pessoal do chip: o texto não é guardado e o Marcos não é avisado.
                await self.repo.registrar_evento(None, "contato_desconhecido",
                                                 {"telefone": msg.telefone, "nome": msg.nome_contato})
            return "desconhecido"

        # Sem nome no cadastro: usa o nome do perfil do WhatsApp, se parecer nome de pessoa.
        if not msg.de_mim and not lead.get("nome"):
            nome_perfil = nome_de_pessoa(msg.nome_contato)
            if nome_perfil:
                await self.repo.atualizar_lead(lead["id"], nome=nome_perfil)
                lead["nome"] = nome_perfil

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
            await self.cancelar(conversa["id"])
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

        await self.agendar(conversa["id"])
        return "agendado"

    async def _optout_direto(self, lead: dict, conversa: dict, mensagem_id: str) -> None:
        await self.repo.registrar_optout(lead["telefone"], "palavra-chave")
        await self.repo.atualizar_lead(lead["id"], status="optout")
        await self.repo.registrar_evento(lead["id"], "optout", {"motivo": "palavra-chave"})
        await self.repo.marcar_processadas([mensagem_id])
        await self.cancelar(conversa["id"])
        campanha = await self.repo.campanha(lead["campanha_id"])
        await self.enviar(campanha, lead, conversa, CONFIRMACAO_OPTOUT, autor="ia")

    # --- agrupamento -----------------------------------------------------
    async def cancelar(self, conversa_id: str) -> None:
        """Desiste da resposta da IA que estava para sair (o Marcos assumiu, pausou ou o lead saiu)."""
        await self.estado.desagendar(AGENDA, conversa_id)
        await self.estado.desagendar(AGENDA_CONVITE, conversa_id)
        await self.estado.desagendar(AGENDA_RETORNO, conversa_id)

    async def agendar(self, conversa_id: str) -> None:
        """A IA responde daqui a `espera_seg`. Mensagem nova do lead empurra o horário (junta as seguidas)."""
        await self.estado.desagendar(AGENDA_CONVITE, conversa_id)  # a pessoa escreveu: a conversa segue sem o convite
        await self.estado.desagendar(AGENDA_RETORNO, conversa_id)
        await self.estado.agendar(AGENDA, conversa_id, time.time() + self.espera_seg)
        self._acordar.set()

    async def rodar_sempre(self) -> None:
        """Laço que dispara as respostas vencidas. Roda em todas as cópias do backend."""
        log.info("Atendimento iniciado (estado: %s)", self.estado.tipo)
        while True:
            try:
                espera = await self._passada()
            except Exception as e:  # noqa: BLE001 - sem Redis, tenta de novo daqui a pouco
                log.warning("Não deu para ler a agenda de respostas: %s", type(e).__name__)
                espera = 2.0
            try:
                await asyncio.wait_for(self._acordar.wait(), timeout=espera)
            except TimeoutError:
                pass
            self._acordar.clear()

    async def _passada(self) -> float:
        """Dispara as conversas vencidas e diz quantos segundos esperar até olhar de novo."""
        for agenda, fazer in ((AGENDA, self._responder_agendada), (AGENDA_CONVITE, self._convidar_agendada),
                              (AGENDA_RETORNO, self._retornar_agendada)):
            for conversa_id in await self.estado.vencidos(agenda, time.time()):
                if conversa_id in self._rodando:
                    continue
                tarefa = asyncio.create_task(fazer(conversa_id))
                self._rodando[conversa_id] = tarefa
                tarefa.add_done_callback(lambda _t, c=conversa_id: self._rodando.pop(c, None))
        proximo = await self.estado.proximo_horario(AGENDA)
        if proximo is None:
            return 5.0  # outra cópia pode agendar: olha de novo daqui a pouco
        falta = proximo - time.time()
        return 1.0 if falta <= 0 else min(5.0, falta)  # vencida e já em andamento: não fica girando

    async def _responder_agendada(self, conversa_id: str) -> None:
        inicio = time.time()
        chave = f"conversa:{conversa_id}"
        dono = await self.estado.travar(chave, TRAVA_CONVERSA_SEG)
        if dono is None:
            return  # outra cópia do backend está respondendo esta conversa; a agenda continua lá
        try:
            await self.processar_conversa(conversa_id)
        except Exception:
            log.exception("Erro ao processar a conversa %s", conversa_id)
        finally:
            try:
                # sai da agenda, a não ser que o lead tenha escrito de novo enquanto a IA respondia
                await self.estado.concluir(AGENDA, conversa_id, inicio)
            finally:
                await self.estado.soltar(chave, dono)

    # --- convite depois do site --------------------------------------------
    async def _agendar_convite(self, campanha: dict, lead: dict, ctx: Contexto, historico: list[dict],
                               texto: str) -> None:
        """A primeira vez que o site sai na conversa marca o convite para daqui a 10 minutos."""
        site = campanha.get("site_url")
        if (campanha.get("produto") not in convite.PRODUTOS or ctx.humano or ctx.encerrado or ctx.historico_cortado
                or lead["status"] == "agendado" or any(a.get("ferramenta") == "agendar_call" for a in ctx.acoes)
                or guarda.site_enviado(historico, site)
                or not guarda.site_enviado([{"autor": "ia", "texto": texto}], site)):
            return
        await self.estado.agendar(AGENDA_CONVITE, ctx.conversa["id"], time.time() + convite.ESPERA_SEG)

    async def _convidar_agendada(self, conversa_id: str) -> None:
        await self._disparar(AGENDA_CONVITE, conversa_id, self.convidar)

    async def _retornar_agendada(self, conversa_id: str) -> None:
        await self._disparar(AGENDA_RETORNO, conversa_id, self.retornar)

    async def _disparar(self, agenda: str, conversa_id: str, fazer: Callable[[str], Awaitable[str]]) -> None:
        inicio = time.time()
        chave = f"conversa:{conversa_id}"
        dono = await self.estado.travar(chave, TRAVA_CONVERSA_SEG)
        if dono is None:
            return
        try:
            # sai da agenda antes de enviar: se algo falhar no meio, a pessoa não recebe a mensagem duas vezes
            if await self.estado.concluir(agenda, conversa_id, inicio):
                await fazer(conversa_id)
        except Exception:
            log.exception("Erro na agenda %s, conversa %s", agenda, conversa_id)
        finally:
            await self.estado.soltar(chave, dono)

    async def _cabe_convite(self, conversa_id: str) -> tuple[dict, dict, dict, list[dict]] | None:
        """(conversa, lead, campanha, histórico) se a última palavra ainda é a mensagem com o site; senão, None."""
        aberta = await self._conversa_aberta(conversa_id)
        if aberta is None:
            return None
        _, _, campanha, historico = aberta
        for m in reversed(historico):
            if m["autor"] != "ia":
                return None
            if guarda.site_enviado([m], campanha.get("site_url")):
                return aberta
        return None

    async def _conversa_aberta(self, conversa_id: str) -> tuple[dict, dict, dict, list[dict]] | None:
        """(conversa, lead, campanha, histórico) se a IA ainda pode puxar a conversa; senão, None."""
        conversa = await self.repo.conversa(conversa_id)
        lead = await self.repo.lead(conversa["lead_id"])
        campanha = await self.repo.campanha(lead["campanha_id"])
        if (conversa["modo"] != "ia" or lead["status"] in STATUS_SEM_IA | {"agendado"}
                or await self.repo.em_optout(lead["telefone"]) or not self.whatsapp.pode_enviar(lead["telefone"])):
            return None
        return conversa, lead, campanha, await self.repo.historico(conversa_id, self.max_historico,
                                                                   conversa.get("reiniciada_em"))

    async def convidar(self, conversa_id: str, momento: datetime | None = None) -> str:
        """Manda o convite para os 15 minutos com o teste grátis. Devolve o que fez (para testes)."""
        momento = momento or agora(self.fuso)
        cabe = await self._cabe_convite(conversa_id)
        if cabe is None:
            return "nao_cabe"
        if not convite.hora_boa(momento):
            await self.estado.agendar(AGENDA_CONVITE, conversa_id, convite.proxima_manha(momento).timestamp())
            return "adiado"
        _, _, campanha, historico = cabe
        nome, uso, custo = await self.agente.nome_dito(historico)
        await self.repo.registrar_uso(conversa_id, self.agente_modelo, uso, custo)
        do_site = next(m for m in reversed(historico) if guarda.site_enviado([m], campanha.get("site_url")))
        outro_dia = do_site["criado_em"].astimezone(momento.tzinfo).date() != momento.date()
        texto = convite.texto(nome, momento, "vídeo" in do_site["texto"].lower(), outro_dia,
                              await self.repo.horarios_ocupados(momento))
        cabe = await self._cabe_convite(conversa_id)  # a pessoa pode ter escrito enquanto o nome era conferido
        if cabe is None:
            return "nao_cabe"
        conversa, lead, campanha, _ = cabe
        if not await self.enviar(campanha, lead, conversa, texto):
            return "nao_enviado"
        await self.repo.registrar_evento(lead["id"], "convite_site", {})
        return "enviado"

    # --- retorno de dois dias ----------------------------------------------
    async def _agendar_retorno(self, campanha: dict, lead: dict, ctx: Contexto, historico: list[dict]) -> None:
        """A pessoa respondeu depois do site: marca o retorno. Cada resposta nova empurra a data."""
        if (campanha.get("produto") not in convite.PRODUTOS or ctx.humano or ctx.encerrado or ctx.historico_cortado
                or lead["status"] == "agendado" or any(a.get("ferramenta") == "agendar_call" for a in ctx.acoes)
                or not guarda.site_enviado(historico, campanha.get("site_url")) or convite.ja_retornou(historico)):
            return
        await self.estado.agendar(AGENDA_RETORNO, ctx.conversa["id"],
                                  convite.dia_do_retorno(agora(self.fuso)).timestamp())

    async def _cabe_retorno(self, conversa_id: str) -> tuple[dict, dict, dict, list[dict]] | None:
        aberta = await self._conversa_aberta(conversa_id)
        if aberta is None:
            return None
        _, _, campanha, historico = aberta
        if (not historico or historico[-1]["autor"] != "ia" or convite.ja_retornou(historico)
                or not guarda.site_enviado(historico, campanha.get("site_url"))):
            return None
        return aberta

    async def retornar(self, conversa_id: str, momento: datetime | None = None) -> str:
        """Retoma com quem ficou de ver o site ou de falar depois. Devolve o que fez (para testes)."""
        momento = momento or agora(self.fuso)
        cabe = await self._cabe_retorno(conversa_id)
        if cabe is None:
            return "nao_cabe"
        if not convite.hora_do_retorno(momento):  # o servidor ficou fora do ar na hora marcada
            dias = 0 if momento.hour < convite.RETORNO_HORA else 1
            await self.estado.agendar(AGENDA_RETORNO, conversa_id, convite.dia_do_retorno(momento, dias).timestamp())
            return "adiado"
        _, lead, campanha, historico = cabe
        ficou, uso, custo = await self.agente.ficou_de_ver(historico)
        await self.repo.registrar_uso(conversa_id, self.agente_modelo, uso, custo)
        if not ficou:
            return "nao_ficou_de_ver"
        nome, uso, custo = await self.agente.nome_dito(historico)
        await self.repo.registrar_uso(conversa_id, self.agente_modelo, uso, custo)
        do_site = next(m for m in reversed(historico) if guarda.site_enviado([m], campanha.get("site_url")))
        texto = convite.texto_retorno(nome, momento, "vídeo" in do_site["texto"].lower(), guarda.teste_citado(historico),
                                      await self.repo.horarios_ocupados(momento))
        cabe = await self._cabe_retorno(conversa_id)  # a pessoa pode ter escrito enquanto a mensagem era montada
        if cabe is None:
            return "nao_cabe"
        conversa, lead, campanha, _ = cabe
        if not await self.enviar(campanha, lead, conversa, texto):
            return "nao_enviado"
        await self.repo.registrar_evento(lead["id"], "retorno_site", {})
        return "enviado"

    async def aguardar_pendentes(self) -> None:
        """Testes e desligamento sem Redis: responde tudo o que está agendado e espera terminar."""
        while True:
            await self._passada()
            if self._rodando:
                await asyncio.gather(*list(self._rodando.values()), return_exceptions=True)
                continue
            proximo = await self.estado.proximo_horario(AGENDA)
            if proximo is None:
                return
            await asyncio.sleep(max(0.0, proximo - time.time()))

    async def encerrar(self) -> None:
        """Desligamento: com Redis, o que está agendado espera a próxima cópia; sem Redis, sai agora."""
        if self.estado.tipo == "memoria":
            await self.aguardar_pendentes()
        elif self._rodando:
            await asyncio.gather(*list(self._rodando.values()), return_exceptions=True)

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

            # Como uma pessoa: lê (tracinhos azuis) e já aparece "digitando...", enquanto a IA escreve.
            marcar_lidas = getattr(self.whatsapp, "marcar_lidas", None)
            if marcar_lidas:
                await marcar_lidas(instancia, lead["telefone"],
                                   [m["evolution_id"] for m in pendentes if m.get("evolution_id")])
            inicio_digitando = asyncio.get_running_loop().time()
            self._digitar(instancia, lead["telefone"], DIGITANDO_MAX_MS)

            historico = await self.repo.historico(conversa_id, self.max_historico, conversa.get("reiniciada_em"))
            midias = await self.repo.midias(campanha["id"])
            ctx = Contexto(repo=self.repo, campanha=campanha, lead=lead, conversa=conversa, avisar=avisar,
                           midias=midias, midias_enviadas={m["midia_id"] for m in historico if m.get("midia_id")},
                           historico_cortado=len(historico) >= self.max_historico)
            try:
                momento = agora(self.fuso)
                ctx.ocupados = await self.repo.horarios_ocupados(momento, lead["id"])
                if lead["status"] == "agendado":
                    ctx.agendado = await self.repo.agendamento(lead["id"], conversa.get("reiniciada_em"))
                resultado = await self.agente.responder(ctx, historico, momento)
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
                await self._completar_digitacao(instancia, lead["telefone"], resultado.texto, inicio_digitando)
                if not await self.enviar(campanha, lead, conversa, resultado.texto, autor="ia", digitando_ms=0):
                    return  # o texto não saiu: o arquivo também não vai
                await self.repo.atualizar_conversa(conversa_id, respostas_ia=conversa["respostas_ia"] + 1)
                await self._agendar_convite(campanha, lead, ctx, historico, resultado.texto)
                await self._agendar_retorno(campanha, lead, ctx, historico)
            for midia in ctx.midias_para_enviar:
                await asyncio.sleep(random.uniform(1.0, 2.5))
                await self.enviar_midia(campanha, lead, conversa, midia)

    def _digitar(self, instancia: str, telefone: str, duracao_ms: int) -> None:
        """Mostra "digitando..." no celular do contato em segundo plano (a Evolution segura a chamada)."""
        presenca = getattr(self.whatsapp, "presenca", None)
        if presenca is None:
            return
        tarefa = asyncio.create_task(presenca(instancia, telefone, "composing", duracao_ms))
        self._presencas.add(tarefa)
        tarefa.add_done_callback(self._presencas.discard)

    async def _completar_digitacao(self, instancia: str, telefone: str, texto: str, inicio: float) -> None:
        """A mensagem sai quando o "digitando..." completou o tempo do tamanho dela (de 2 a 5 segundos)."""
        decorrido = asyncio.get_running_loop().time() - inicio
        alvo = tempo_digitando_ms(texto) / 1000
        if decorrido < alvo:
            await asyncio.sleep(alvo - decorrido)
        elif decorrido > DIGITANDO_MAX_MS / 1000:
            presenca = getattr(self.whatsapp, "presenca", None)
            if presenca is not None:
                await presenca(instancia, telefone, "composing", DIGITANDO_RETOMADA_MS)

    @property
    def agente_modelo(self) -> str:
        return getattr(self.agente, "_modelo", "desconhecido")
