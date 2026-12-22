"""Tela de Configurações: avisos, teto do dia, vigia dos números, alerta de gasto e reconexão."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.agente.ferramentas import Contexto, executar
from app.auth_painel import exigir_operador
from app.main import app
from app.servicos.configuracoes import editar, validar
from app.servicos.envio import Envio
from app.servicos.painel import AcaoNegada
from tests.conftest import MARCOS, TESTE
from tests.fakes import resposta, texto

SP = ZoneInfo("America/Sao_Paulo")
QUARTA_10H = datetime(2026, 12, 16, 10, 0, tzinfo=SP)


class EvolutionComEstado:
    """Evolution falsa que também responde estado, dados da instância e QR code."""

    def __init__(self, base, estados: dict[str, str]):
        self.base, self.estados, self.pedidos_qr = base, estados, []

    async def enviar_texto(self, *args, **kwargs):
        return await self.base.enviar_texto(*args, **kwargs)

    async def estado_conexao(self, instancia):
        return self.estados[instancia]

    async def dados_instancia(self, instancia):
        return {"numero": "+5512900000001", "perfil": "Marcos | Programa Atlas"}

    async def conectar(self, instancia):
        self.pedidos_qr.append(instancia)
        return {"qr": "data:image/png;base64,AAAA", "codigo": "ABCD-EFGH", "estado": None}


def test_validar_limpa_e_recusa():
    assert validar({"numero_aviso": "(11) 98888-7777"}) == {"numero_aviso": "+5511988887777"}
    assert validar({"numero_aviso": "  "}) == {"numero_aviso": None}
    assert validar({"aviso_handoff": None, "teto_envios_dia": None}) == {}  # None não desliga nada
    assert validar({"alerta_gasto_reais": None}) == {"alerta_gasto_reais": None, "alerta_cotacao": None}
    with pytest.raises(AcaoNegada, match="inválido"):
        validar({"numero_aviso": "1234"})
    with pytest.raises(AcaoNegada, match="1 a 100"):
        validar({"teto_envios_dia": 0})
    with pytest.raises(AcaoNegada, match="cotação"):
        validar({"alerta_gasto_reais": 50})


async def test_editar_grava_quem_e_reabre_o_alerta_do_mes(montar):
    repo, *_ = montar()
    repo.config["alerta_gasto_avisado_em"] = date(2026, 12, 3)
    r = await editar(repo, {"alerta_gasto_reais": 80, "alerta_cotacao": 5.5, "aviso_agendamento": False}, "user-1")
    assert r["alerta_gasto_reais"] == 80 and r["alerta_cotacao"] == 5.5 and r["aviso_agendamento"] is False
    assert r["alerta_gasto_avisado_em"] is None and r["atualizado_por"] == "user-1"


async def test_aviso_usa_o_numero_da_tela_e_respeita_o_liga_desliga(montar):
    repo, evo, _, at, camp = montar()
    await at.avisar("lead quente", "atlas")
    assert evo.enviadas[-1]["telefone"] == MARCOS  # sem número na tela: o do servidor

    repo.config.update(numero_aviso=TESTE, aviso_agendamento=False)
    at.esquecer_configuracoes()
    await at.avisar("passou para você", "atlas", "handoff")
    assert evo.enviadas[-1]["telefone"] == TESTE

    lead = repo.novo_lead(camp["id"], "+5511977776666", nome="Ana", status="respondeu")
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    enviadas = len(evo.enviadas)

    async def avisar(texto, tipo="handoff"):
        await at.avisar(texto, "atlas", tipo)

    ctx = Contexto(repo=repo, campanha=camp, lead=lead, conversa=conversa, avisar=avisar, momento=QUARTA_10H)
    await executar("agendar_call", {"inicio": "2026-12-21T10:00", "canal": "video", "observacao": ""}, ctx)
    assert len(evo.enviadas) == enviadas  # aviso de agendamento desligado
    assert repo.leads[lead["id"]]["status"] == "agendado"  # a ação acontece do mesmo jeito


async def test_teto_do_dia_soma_os_dois_numeros(montar):
    repo, evo, _, at, camp = montar()
    outra = repo.nova_campanha(nome="Axos", produto="axos_relatorios", instancia_evolution="axos")
    repo.novo_lead(camp["id"], "+5511911112222", status="abordado", abordado_em=datetime.now(timezone.utc))
    repo.novo_lead(outra["id"], TESTE, status="na_fila")
    repo.config["teto_envios_dia"] = 1
    envio = Envio(repo, at, at.agente, "America/Sao_Paulo")
    feito = await envio.rodada(QUARTA_10H)
    assert any(f == "Axos: teto do dia atingido (todos os números)" for f in feito)
    assert evo.enviadas == []


async def test_numero_que_cai_avisa_uma_vez_pelo_outro_e_para_de_enviar(montar):
    repo, evo, _, at, camp = montar(resposta(texto("Oi, tudo bem? Você já conhece o Programa Atlas?")))
    repo.campanhas[camp["id"]]["instancia_evolution"] = "atlas"
    repo.nova_campanha(nome="Axos", produto="axos_relatorios", instancia_evolution="axos")
    falsa = EvolutionComEstado(evo, {"atlas": "close", "axos": "open"})
    at.whatsapp._real = falsa
    envio = Envio(repo, at, at.agente, "America/Sao_Paulo")

    assert await envio.vigiar_conexoes() == ["atlas"]
    aviso = evo.enviadas[-1]
    assert aviso["instancia"] == "axos" and aviso["telefone"] == MARCOS and "desconectado" in aviso["texto"]
    assert await envio.vigiar_conexoes() == []  # não repete o aviso
    assert any(e["tipo"] == "numero_desconectado" for e in repo.eventos)

    repo.novo_lead(camp["id"], TESTE, status="na_fila")
    envio._vigiou_conexao = envio._vigiou_gasto = 10**12  # sem vigia nesta rodada
    assert "Atlas marinas: número desconectado" in await envio.rodada(QUARTA_10H)

    envio.anotar_conexao("atlas", "open")  # a tela viu reconectado
    assert any("abordou" in f for f in await envio.rodada(QUARTA_10H))


async def test_alerta_de_gasto_uma_vez_por_mes(montar):
    repo, evo, _, at, camp = montar()
    repo.config.update(alerta_gasto_reais=1.0, alerta_cotacao=5.0)
    envio = Envio(repo, at, at.agente, "America/Sao_Paulo")
    momento = datetime.now(SP)
    assert await envio.vigiar_gasto(momento) is False  # nada gasto ainda
    await repo.registrar_uso(None, "claude-haiku-5-5", {}, 0.3)  # US$ 0,30 = R$ 1,50
    assert await envio.vigiar_gasto(momento) is True
    assert "R$ 1,50" in evo.enviadas[-1]["texto"] and "R$ 1,00" in evo.enviadas[-1]["texto"]
    assert repo.config["alerta_gasto_avisado_em"] == momento.date()
    assert await envio.vigiar_gasto(momento) is False


async def test_rotas_de_configuracoes_e_whatsapp(montar):
    repo, evo, _, at, camp = montar()
    repo.campanhas[camp["id"]]["instancia_evolution"] = "atlas"
    falsa = EvolutionComEstado(evo, {"atlas": "open"})
    at.whatsapp._real = falsa
    app.state.repo, app.state.atendimento = repo, at
    app.state.envio = Envio(repo, at, at.agente, "America/Sao_Paulo")
    app.dependency_overrides[exigir_operador] = lambda: "user-1"
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            r = await cli.patch("/api/configuracoes", json={"numero_aviso": "12 98888-0000", "teto_envios_dia": 40})
            assert r.status_code == 200 and r.json()["numero_aviso"] == "+5512988880000"
            assert (await cli.patch("/api/configuracoes", json={"numero_aviso": "abc"})).status_code == 409
            assert (await cli.patch("/api/configuracoes", json={"teto_envios_dia": 500})).status_code == 422

            r = await cli.get("/api/configuracoes/servidor")
            assert r.status_code == 200 and "modo_teste" in r.json() and "modelo" in r.json()

            numeros = (await cli.get("/api/whatsapp")).json()["numeros"]
            assert numeros == [{"instancia": "atlas", "produto": "programa_atlas", "campanhas": ["Atlas marinas"],
                                "ativa": True, "estado": "open", "numero": "+5512900000001",
                                "perfil": "Marcos | Programa Atlas", "erro": None}]

            r = await cli.post("/api/whatsapp/atlas/conectar")
            assert r.status_code == 409 and "já está conectado" in r.json()["detail"]
            falsa.estados["atlas"] = "close"
            r = await cli.post("/api/whatsapp/atlas/conectar")
            assert r.status_code == 200 and r.json()["qr"].startswith("data:image/png")
            assert (await cli.post("/api/whatsapp/outra/conectar")).status_code == 404
            assert (await cli.get("/api/whatsapp/atlas/estado")).json() == {"estado": "close"}
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            assert (await cli.get("/api/whatsapp")).status_code == 401
            assert (await cli.patch("/api/configuracoes", json={"teto_envios_dia": 10})).status_code == 401
    finally:
        app.dependency_overrides.clear()
