"""API do Prospector Axos.

Rotas:
- GET  /saude                         verificação do EasyPanel
- GET  /                               telas do painel (com PAINEL_DIR, no Docker da raiz)
- POST /webhook/evolution/{token}     mensagens da Evolution API
- POST /simular                       conversa de teste com o agente, sem WhatsApp e sem gravar nada
- GET  /api/verificacoes              checagens do sistema e dos números (painel, usuário operador)
- POST /api/conversas/{id}/assumir    a conversa passa para o Marcos (painel)
- POST /api/conversas/{id}/devolver   a conversa volta para a IA (painel)
- POST /api/conversas/{id}/pausar     ninguém responde até alguém retomar (painel)
- POST /api/conversas/{id}/recomecar  a IA começa a conversa do zero, sem apagar nada (painel)
- POST /api/conversas/{id}/mensagens  o Marcos responde pelo painel (sai pelo WhatsApp)
- PATCH /api/leads/{id}               status e observação do lead (painel)
- POST /api/leads/importar            confere e grava a planilha de leads (painel)
- POST /api/leads/lote                mover de campanha, tirar da fila, colocar na fila (painel)
- POST /api/campanhas                 cria campanha, sempre desligada (painel)
- PATCH /api/campanhas/{id}           edita, liga ou desliga a campanha (painel)
- POST /api/campanhas/{id}/simular    aba Testar: o agente responde sem WhatsApp, com o roteiro da tela (painel)
- POST /api/campanhas/{id}/midias     aba Mídias: guarda um arquivo que a IA pode enviar na conversa (painel)
- PATCH /api/midias/{id}              muda o nome ou o "quando usar" de um arquivo (painel)
- DELETE /api/midias/{id}             tira o arquivo da campanha (painel)
- GET  /api/configuracoes/servidor    modo de teste, números liberados e modelo, que só o servidor muda (painel)
- PATCH /api/configuracoes            número e tipos de aviso, teto do dia, alerta de gasto (painel)
- GET  /api/whatsapp                  estado, número e perfil de cada instância usada nas campanhas (painel)
- GET  /api/whatsapp/{inst}/estado    estado de uma instância (o painel consulta enquanto mostra o QR code)
- POST /api/whatsapp/{inst}/conectar  QR code para reconectar um número desconectado (painel)
- GET  /api/garimpo/servidor         chave do Google, base da Receita, próximo estado de cada produto (painel)
- POST /api/garimpo/cnpj/atualizar   baixa a base de CNPJ da Receita de novo, em segundo plano (painel)
- PATCH /api/garimpo/{produto}       liga, desliga e ajusta o garimpo do produto (painel)
- POST /api/garimpo/{produto}/rodar  roda o garimpo agora, em segundo plano (painel)
"""

from __future__ import annotations

import asyncio
import hmac
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import unquote

from anthropic import AsyncAnthropic
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.agente.nucleo import Agente
from app.auth_painel import exigir_operador
from app.config import Config, config
from app.estado import Estado, Lider, criar_estado
from app.garimpo import painel as servico_garimpo
from app.garimpo.avaliacao import Avaliador
from app.garimpo.cnpj import BaseCnpj
from app.garimpo.receita import Receita
from app.garimpo.servico import Garimpeiro
from app.horario import agora
from app.logs import proteger_log_de_acesso
from app.servicos.atendimento import Atendimento
from app.servicos import campanhas as servico_campanhas
from app.servicos import configuracoes as servico_config
from app.servicos import numeros as servico_numeros
from app.servicos import leads as servico_leads
from app.servicos import midias as servico_midias
from app.servicos.simulacao import simular as simular_conversa
from app.servicos.ensaio import Ensaio
from app.servicos.envio import Envio
from app.servicos.painel import AcaoNegada, AcoesPainel, FalhaEnvio, NaoEncontrado
from app.verificacoes import Ambiente, verificar
from app.whatsapp.base import ProviderProtegido
from app.whatsapp.evolution import interpretar_webhook

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("prospector")
proteger_log_de_acesso()


def _criar_whatsapp(cfg: Config, estado: Estado) -> ProviderProtegido:
    if cfg.whatsapp_provider != "evolution":
        raise RuntimeError(f"WHATSAPP_PROVIDER desconhecido: {cfg.whatsapp_provider}")
    from app.whatsapp.evolution import Evolution

    return ProviderProtegido(Evolution(cfg.evolution_url, cfg.evolution_api_key), cfg.modo_teste, cfg.permitidos,
                             estado=estado)


async def _conectar_estado(cfg: Config) -> Estado:
    estado = criar_estado(cfg.redis_url)
    if estado.tipo == "memoria":
        log.warning("Sem REDIS_URL: agenda, travas e eco ficam na memória. Rode uma cópia só do backend.")
        return estado
    try:
        await estado.ping()
        log.info("Redis conectado")
    except Exception as e:  # noqa: BLE001 - sobe assim mesmo: o cliente reconecta quando o Redis voltar
        log.error("Redis não respondeu (%s). Respostas da IA e worker parados até ele voltar.", type(e).__name__)
    return estado


def _criar_garimpeiro(cfg: Config, repo, cliente_ia, whatsapp) -> Garimpeiro:
    google = None
    if cfg.google_places_api_key:
        from app.garimpo.google import GooglePlaces

        google = GooglePlaces(cfg.google_places_api_key)
    cnpj = BaseCnpj(repo, Receita(cfg.receita_cnpj_token, cfg.receita_cnpj_url), cfg.garimpo_cnpj_automatico)
    return Garimpeiro(repo, google, Avaliador(cliente_ia, cfg.modelo), whatsapp, cfg.fuso,
                      teto_mes=cfg.garimpo_teto_buscas_mes, hora=cfg.garimpo_hora, cnpj=cnpj)


@asynccontextmanager
async def ciclo(app: FastAPI):
    cfg = config()
    from app.repo_supabase import RepoSupabase

    repo = RepoSupabase(cfg.supabase_url, cfg.supabase_secret_key)
    estado = await _conectar_estado(cfg)
    lider = Lider(estado)
    await lider.tentar()
    cliente_ia = AsyncAnthropic()
    agente = Agente(cliente_ia, cfg.modelo, cfg.effort, cfg.max_voltas_ferramenta)
    atendimento = Atendimento(
        repo=repo, whatsapp=_criar_whatsapp(cfg, estado), agente=agente, fuso=cfg.fuso,
        numero_aviso=cfg.numero_aviso_marcos, espera_seg=cfg.espera_agrupamento_seg,
        max_historico=cfg.max_historico, max_respostas_ia=cfg.max_respostas_ia, estado=estado,
    )
    app.state.repo, app.state.agente, app.state.atendimento = repo, agente, atendimento
    app.state.estado, app.state.lider = estado, lider
    app.state.ligado_em = datetime.now(timezone.utc)
    app.state.ultimo_webhook = {}  # instância -> hora do último evento recebido
    app.state.envio = Envio(repo, atendimento, agente, cfg.fuso, estado=estado, lider=lider)
    app.state.painel = AcoesPainel(repo, atendimento)
    if cfg.modo_teste:
        log.warning("MODO DE TESTE ligado: mensagens só saem para %s", sorted(cfg.permitidos) or "ninguém")
    app.state.garimpeiro = _criar_garimpeiro(cfg, repo, cliente_ia, atendimento.whatsapp)
    app.state.garimpeiro.lider = lider
    tarefas = [asyncio.create_task(lider.rodar_sempre()), asyncio.create_task(atendimento.rodar_sempre())]
    if cfg.modo_teste:
        tarefas.append(asyncio.create_task(Ensaio(app.state.envio, app.state.painel, cfg.modo_teste).rodar_sempre()))
    if cfg.worker_ativo:
        tarefas.append(asyncio.create_task(app.state.envio.rodar_sempre()))
    tarefas.append(asyncio.create_task(app.state.garimpeiro.rodar_sempre()))
    if app.state.garimpeiro.google is None:
        log.info("Garimpo pelo Google Maps parado: falta GOOGLE_PLACES_API_KEY. A Receita Federal funciona.")
    yield
    for tarefa in tarefas:
        tarefa.cancel()
    await atendimento.encerrar()
    await lider.soltar()
    await estado.fechar()


app = FastAPI(title="Prospector Axos", lifespan=ciclo)

CABECALHOS_SEGURANCA = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


@app.middleware("http")
async def cabecalhos_de_seguranca(request: Request, call_next):
    resposta = await call_next(request)
    for nome, valor in CABECALHOS_SEGURANCA.items():
        resposta.headers.setdefault(nome, valor)
    return resposta


def _exigir_admin(x_admin_token: str = Header(default="")) -> None:
    esperado = config().admin_token
    if not esperado or not hmac.compare_digest(x_admin_token, esperado):
        raise HTTPException(status_code=401, detail="Token de administrador inválido.")


@app.get("/saude")
async def saude(request: Request) -> dict:
    estado = getattr(request.app.state, "estado", None)
    return {"ok": True, "modo_teste": config().modo_teste, "estado": estado.tipo if estado else "desconhecido"}


@app.post("/webhook/evolution/{token}")
async def webhook_evolution(token: str, request: Request) -> dict:
    esperado = config().webhook_token
    if not esperado or not hmac.compare_digest(token, esperado):
        raise HTTPException(status_code=401, detail="Token inválido.")
    payload = await request.json()
    instancia = str(payload.get("instance", "") or "")
    if instancia:
        request.app.state.ultimo_webhook[instancia] = datetime.now(timezone.utc)
    resultados = []
    for msg in interpretar_webhook(payload):
        resultados.append(await request.app.state.atendimento.receber(msg))
    return {"ok": True, "resultados": resultados}


class MensagemSimulada(BaseModel):
    autor: str = Field(pattern="^(lead|ia|humano)$")
    texto: str = Field(min_length=1, max_length=4000)
    midia_id: str | None = Field(default=None, max_length=64)  # arquivo que a IA já "enviou" no teste


class PedidoSimulacao(BaseModel):
    campanha_id: str
    lead: dict = Field(default_factory=dict, description="nome, empresa, cidade, uf, observacao")
    mensagens: list[MensagemSimulada] = Field(default_factory=list)


@app.post("/simular", dependencies=[Depends(_exigir_admin)])
async def simular(pedido: PedidoSimulacao, request: Request) -> dict:
    """Roda o agente numa conversa inventada (aba "Testar" do painel). Não grava e não envia nada."""
    campanha = await request.app.state.repo.campanha(pedido.campanha_id)
    if campanha is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada.")
    estado = request.app.state
    return await simular_conversa(estado.repo, estado.agente, estado.atendimento.agente_modelo, campanha,
                                  pedido.lead, [m.model_dump() for m in pedido.mensagens], agora(config().fuso))


@app.get("/api/verificacoes", dependencies=[Depends(exigir_operador)])
async def verificacoes(request: Request) -> dict:
    """Checagens da tela Verificações (PAINEL.md, seção 4.2.1)."""
    cfg = config()
    estado = request.app.state
    erro_estado = None
    try:
        await estado.estado.ping()
    except Exception as e:  # noqa: BLE001 - a tela mostra o Redis fora
        erro_estado = type(e).__name__
    amb = Ambiente(
        whatsapp=estado.atendimento.whatsapp, modelo=cfg.modelo, modo_teste=cfg.modo_teste,
        total_permitidos=len(cfg.permitidos), worker_ativo=cfg.worker_ativo,
        ultima_rodada=await estado.envio.ultima_rodada_geral(), ultimo_webhook=estado.ultimo_webhook,
        ligado_em=estado.ligado_em, fuso=cfg.fuso,
        estado=estado.estado.tipo, estado_erro=erro_estado, lider=estado.lider.ativo,
    )
    return await verificar(estado.repo, amb)


# --- ações da tela de Conversas -------------------------------------------------
StatusLead = Literal["novo", "na_fila", "abordado", "respondeu", "qualificado", "agendado",
                     "sem_resposta", "perdido", "optout"]


class PedidoMensagem(BaseModel):
    texto: str = Field(min_length=1, max_length=4000)


class PedidoLead(BaseModel):
    status: StatusLead | None = None
    observacao: str | None = Field(default=None, max_length=2000)


async def _acao(coro) -> dict:
    try:
        resultado = await coro
    except NaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=str(erro)) from None
    except AcaoNegada as erro:
        raise HTTPException(status_code=409, detail=str(erro)) from None
    except FalhaEnvio as erro:
        raise HTTPException(status_code=424, detail=str(erro)) from None
    return resultado if isinstance(resultado, dict) else {"ok": True}


@app.post("/api/conversas/{conversa_id}/assumir", dependencies=[Depends(exigir_operador)])
async def assumir(conversa_id: str, request: Request) -> dict:
    return await _acao(request.app.state.painel.assumir(conversa_id))


@app.post("/api/conversas/{conversa_id}/devolver", dependencies=[Depends(exigir_operador)])
async def devolver(conversa_id: str, request: Request) -> dict:
    return await _acao(request.app.state.painel.devolver(conversa_id))


@app.post("/api/conversas/{conversa_id}/recomecar", dependencies=[Depends(exigir_operador)])
async def recomecar(conversa_id: str, request: Request) -> dict:
    return await _acao(request.app.state.painel.recomecar(conversa_id))


@app.post("/api/conversas/{conversa_id}/pausar", dependencies=[Depends(exigir_operador)])
async def pausar(conversa_id: str, request: Request) -> dict:
    return await _acao(request.app.state.painel.pausar(conversa_id))


@app.post("/api/conversas/{conversa_id}/mensagens", dependencies=[Depends(exigir_operador)])
async def responder(conversa_id: str, pedido: PedidoMensagem, request: Request) -> dict:
    return await _acao(request.app.state.painel.responder(conversa_id, pedido.texto))


class LinhaImportacao(BaseModel):
    nome: str | None = Field(default=None, max_length=2000)
    telefone: str | None = Field(default=None, max_length=2000)
    empresa: str | None = Field(default=None, max_length=2000)
    cidade: str | None = Field(default=None, max_length=2000)
    uf: str | None = Field(default=None, max_length=2000)
    observacao: str | None = Field(default=None, max_length=5000)


class PedidoImportacao(BaseModel):
    campanha_id: str
    linhas: list[LinhaImportacao] = Field(max_length=servico_leads.LIMITE_LINHAS)
    gravar: bool = False   # False: só confere e devolve o resumo
    na_fila: bool = False  # True: entram na fila do worker; False: só cadastra


class PedidoLote(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=1000)
    acao: Literal["mover", "tirar_da_fila", "colocar_na_fila"]
    campanha_id: str | None = None


# rotas fixas antes de /api/leads/{lead_id}
@app.post("/api/leads/importar", dependencies=[Depends(exigir_operador)])
async def importar_leads(pedido: PedidoImportacao, request: Request) -> dict:
    linhas = [l.model_dump() for l in pedido.linhas]
    return await _acao(servico_leads.importar(request.app.state.repo, pedido.campanha_id, linhas,
                                              pedido.gravar, pedido.na_fila))


@app.post("/api/leads/lote", dependencies=[Depends(exigir_operador)])
async def leads_em_lote(pedido: PedidoLote, request: Request) -> dict:
    return await _acao(servico_leads.acao_em_lote(request.app.state.repo, pedido.ids, pedido.acao,
                                                  pedido.campanha_id))


@app.patch("/api/leads/{lead_id}", dependencies=[Depends(exigir_operador)])
async def alterar_lead(lead_id: str, pedido: PedidoLead, request: Request) -> dict:
    return await _acao(request.app.state.painel.alterar_lead(lead_id, pedido.status, pedido.observacao))


# --- Campanhas (painel) ----------------------------------------------------------------

Hora = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$")]


class CamposCampanha(BaseModel):
    nome: str | None = Field(default=None, max_length=200)
    nome_atendente: str | None = Field(default=None, max_length=200)
    site_url: str | None = Field(default=None, max_length=400)
    objetivo: str | None = Field(default=None, max_length=1000)
    roteiro: str | None = Field(default=None, max_length=30000)
    instancia_evolution: str | None = Field(default=None, max_length=200)
    limite_diario: int | None = Field(default=None, ge=1, le=50)
    janela_inicio: Hora | None = None
    janela_fim: Hora | None = None
    pausa_almoco_inicio: Hora | None = None
    pausa_almoco_fim: Hora | None = None
    intervalo_min_seg: int | None = Field(default=None, ge=60, le=3600)
    intervalo_max_seg: int | None = Field(default=None, ge=60, le=3600)
    followup_dias: list[int] | None = Field(default=None, max_length=2)
    dias_semana: list[int] | None = Field(default=None, min_length=1, max_length=7)
    aquecimento: bool | None = None


class NovaCampanha(CamposCampanha):
    nome: str = Field(min_length=1, max_length=200)
    produto: Literal["programa_atlas", "axos_relatorios"]
    objetivo: str = Field(min_length=1, max_length=1000)
    instancia_evolution: str = Field(min_length=1, max_length=200)


class EdicaoCampanha(CamposCampanha):
    produto: Literal["programa_atlas", "axos_relatorios"] | None = None
    ativa: bool | None = None


class PedidoSimulacaoPainel(BaseModel):
    lead: dict = Field(default_factory=dict)
    mensagens: list[MensagemSimulada] = Field(default_factory=list, max_length=60)
    rascunho: dict | None = Field(default=None, description="nome_atendente, site_url, objetivo, roteiro ainda sem salvar")


def _hoje():
    return agora(config().fuso).date()


@app.post("/api/campanhas", dependencies=[Depends(exigir_operador)])
async def criar_campanha(pedido: NovaCampanha, request: Request) -> dict:
    campos = pedido.model_dump(exclude_unset=True)
    return await _acao(servico_campanhas.criar(request.app.state.repo, campos, _hoje()))


@app.patch("/api/campanhas/{campanha_id}", dependencies=[Depends(exigir_operador)])
async def editar_campanha(campanha_id: str, pedido: EdicaoCampanha, request: Request) -> dict:
    campos = pedido.model_dump(exclude_unset=True)
    return await _acao(servico_campanhas.editar(request.app.state.repo, campanha_id, campos, _hoje()))


@app.post("/api/campanhas/{campanha_id}/simular", dependencies=[Depends(exigir_operador)])
async def simular_no_painel(campanha_id: str, pedido: PedidoSimulacaoPainel, request: Request) -> dict:
    estado = request.app.state
    campanha = await estado.repo.campanha(campanha_id)
    if campanha is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada.")
    return await simular_conversa(estado.repo, estado.agente, estado.atendimento.agente_modelo, campanha,
                                  pedido.lead, [m.model_dump() for m in pedido.mensagens],
                                  agora(config().fuso), pedido.rascunho)


# --- Mídias da campanha (painel) -------------------------------------------------------

async def _ler_corpo(request: Request, limite: int) -> bytes:
    """Lê o arquivo do corpo do pedido sem passar do limite (nem confia só no Content-Length)."""
    excedeu = HTTPException(status_code=413, detail=f"O arquivo passa de {limite // servico_midias.MB} MB.")
    tamanho = request.headers.get("content-length", "")
    if tamanho.isdigit() and int(tamanho) > limite:
        raise excedeu
    partes, total = [], 0
    async for parte in request.stream():
        total += len(parte)
        if total > limite:
            raise excedeu
        partes.append(parte)
    return b"".join(partes)


@app.post("/api/campanhas/{campanha_id}/midias", dependencies=[Depends(exigir_operador)])
async def enviar_midia(campanha_id: str, request: Request, x_nome: str = Header(default=""),
                       x_arquivo: str = Header(default=""), x_quando_usar: str = Header(default="")) -> dict:
    """O arquivo vai no corpo, como saiu do disco. Nome, nome original e "quando usar" vão nos
    cabeçalhos, codificados com encodeURIComponent (cabeçalho não aceita acento)."""
    dados = await _ler_corpo(request, servico_midias.LIMITE_UPLOAD)
    return await _acao(servico_midias.enviar(request.app.state.repo, campanha_id, dados, unquote(x_nome)[:300],
                                             unquote(x_quando_usar)[:1000], unquote(x_arquivo)[:300]))


class EdicaoMidia(BaseModel):
    nome: str | None = Field(default=None, max_length=300)
    quando_usar: str | None = Field(default=None, max_length=1000)


@app.patch("/api/midias/{midia_id}", dependencies=[Depends(exigir_operador)])
async def editar_midia(midia_id: str, pedido: EdicaoMidia, request: Request) -> dict:
    return await _acao(servico_midias.editar(request.app.state.repo, midia_id, pedido.nome, pedido.quando_usar))


@app.delete("/api/midias/{midia_id}", dependencies=[Depends(exigir_operador)])
async def apagar_midia(midia_id: str, request: Request) -> dict:
    return await _acao(servico_midias.apagar(request.app.state.repo, midia_id))


# --- Configurações (painel) ------------------------------------------------------------

class EdicaoConfiguracoes(BaseModel):
    numero_aviso: str | None = Field(default=None, max_length=40)
    aviso_handoff: bool | None = None
    aviso_agendamento: bool | None = None
    aviso_desconectado: bool | None = None
    aviso_campanha_pausada: bool | None = None
    aviso_fora_do_esperado: bool | None = None
    teto_envios_dia: int | None = Field(default=None, ge=1, le=100)
    alerta_gasto_reais: float | None = Field(default=None, gt=0, le=100_000)
    alerta_cotacao: float | None = Field(default=None, gt=0, le=100)


@app.get("/api/configuracoes/servidor", dependencies=[Depends(exigir_operador)])
async def configuracoes_servidor() -> dict:
    return servico_config.servidor(config())


@app.patch("/api/configuracoes")
async def editar_configuracoes(pedido: EdicaoConfiguracoes, request: Request,
                               quem: str = Depends(exigir_operador)) -> dict:
    estado = request.app.state
    resultado = await _acao(servico_config.editar(estado.repo, pedido.model_dump(exclude_unset=True), quem))
    estado.atendimento.esquecer_configuracoes()  # avisos e teto valem já na próxima rodada
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in resultado.items()}


@app.get("/api/whatsapp", dependencies=[Depends(exigir_operador)])
async def numeros_whatsapp(request: Request) -> dict:
    estado = request.app.state
    lista = await servico_numeros.listar(estado.repo, estado.atendimento.whatsapp)
    for item in lista:
        estado.envio.anotar_conexao(item["instancia"], item["estado"])
    return {"numeros": lista}


@app.get("/api/whatsapp/{instancia}/estado", dependencies=[Depends(exigir_operador)])
async def estado_whatsapp(instancia: str, request: Request) -> dict:
    estado = request.app.state
    r = await _acao(servico_numeros.estado(estado.repo, estado.atendimento.whatsapp, instancia))
    estado.envio.anotar_conexao(instancia, r["estado"])
    return r


@app.post("/api/whatsapp/{instancia}/conectar", dependencies=[Depends(exigir_operador)])
async def conectar_whatsapp(instancia: str, request: Request) -> dict:
    estado = request.app.state
    return await _acao(servico_numeros.conectar(estado.repo, estado.atendimento.whatsapp, instancia))


# --- garimpo -------------------------------------------------------------------
Produto = Literal["programa_atlas", "axos_relatorios"]


class EdicaoGarimpo(BaseModel):
    ativo: bool | None = None
    campanha_id: str | None = None
    fonte: Literal["cnpj", "google_maps"] | None = None
    estados: list[str] | None = Field(default=None, max_length=27)
    termos: list[str] | None = Field(default=None, max_length=20)
    buscas_por_dia: int | None = Field(default=None, ge=1, le=60)
    cnaes: list[str] | None = Field(default=None, max_length=30)
    cnae_secundaria: bool | None = None
    palavras: list[str] | None = Field(default=None, max_length=30)
    empresas_por_dia: int | None = Field(default=None, ge=10, le=500)


@app.get("/api/garimpo/servidor", dependencies=[Depends(exigir_operador)])
async def garimpo_servidor(request: Request) -> dict:
    return await servico_garimpo.servidor(request.app.state.garimpeiro)


@app.post("/api/garimpo/cnpj/atualizar", dependencies=[Depends(exigir_operador)])
async def atualizar_base_cnpj(request: Request) -> dict:
    return await _acao(servico_garimpo.atualizar_base(request.app.state.garimpeiro))


@app.patch("/api/garimpo/{produto}")
async def editar_garimpo(produto: Produto, pedido: EdicaoGarimpo, request: Request,
                         quem: str = Depends(exigir_operador)) -> dict:
    resultado = await _acao(servico_garimpo.editar(
        request.app.state.repo, produto, pedido.model_dump(exclude_unset=True), quem))
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in resultado.items()}


@app.post("/api/garimpo/{produto}/rodar", dependencies=[Depends(exigir_operador)])
async def rodar_garimpo(produto: Produto, request: Request) -> dict:
    garimpeiro = request.app.state.garimpeiro
    preparo = await _acao(_preparar_garimpo(garimpeiro, produto))
    garimpeiro.iniciar(preparo["preparo"])
    return {"iniciada": True, "uf": preparo["preparo"].uf, "limite": preparo["preparo"].limite}


async def _preparar_garimpo(garimpeiro: Garimpeiro, produto: str) -> dict:
    return {"preparo": await garimpeiro.preparar(produto, "painel")}


# --- telas do painel (Docker da raiz: um serviço só) --------------------------------
ROTAS_DA_API = ("api/", "webhook/", "simular", "saude")


@app.get("/{caminho:path}", include_in_schema=False)
async def painel(caminho: str) -> FileResponse:
    """Entrega as telas do painel. Rotas do React (/leads, /campanhas...) caem no index.html.

    Fica por último: as rotas da API acima têm prioridade.
    """
    pasta = config().painel_dir
    if not pasta or caminho.startswith(ROTAS_DA_API):
        raise HTTPException(status_code=404, detail="Não encontrado.")
    raiz = Path(pasta).resolve()
    if caminho:
        alvo = (raiz / caminho).resolve()
        if alvo.is_file() and raiz in alvo.parents:
            # arquivos com hash no nome (assets/) podem ficar em cache por um ano
            cache = "public, max-age=31536000, immutable" if caminho.startswith("assets/") else "no-cache"
            return FileResponse(alvo, headers={"Cache-Control": cache})
        if caminho.startswith("assets/"):
            raise HTTPException(status_code=404, detail="Não encontrado.")
    indice = raiz / "index.html"
    if not indice.is_file():
        raise HTTPException(status_code=404, detail="Não encontrado.")
    return FileResponse(indice, headers={"Cache-Control": "no-cache"})
