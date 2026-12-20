"""Tela de Campanhas: criar, editar, ligar; dias da semana, aquecimento e simulador."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.agente.nucleo import Resultado
from app.auth_painel import exigir_operador
from app.horario import dentro_da_janela
from app.limites import dia_do_teto, limite_do_dia
from app.main import app
from app.repo import RepoMemoria
from app.servicos.campanhas import criar, editar
from app.servicos.painel import AcaoNegada, NaoEncontrado
from app.servicos.simulacao import simular
from app.verificacoes import verificar
from tests.test_verificacoes import AGORA, ambiente, por_id

HOJE = date(2026, 12, 21)
SP = ZoneInfo("America/Sao_Paulo")

NOVA = {"nome": "Marinas do Sul", "produto": "programa_atlas", "objetivo": "agendar uma call de 15 minutos",
        "instancia_evolution": "prospector-atlas"}


async def test_criar_nasce_desligada_com_aquecimento():
    repo = RepoMemoria()
    c = await criar(repo, {**NOVA, "nome": "  Marinas   do Sul "}, HOJE)
    assert c["nome"] == "Marinas do Sul"
    assert c["ativa"] is False and c["aquecimento"] is True and c["aquecimento_desde"] == HOJE
    assert c["limite_diario"] == 50 and c["dias_semana"] == [1, 2, 3, 4, 5]
    assert limite_do_dia(c, HOJE) == 15  # aquecendo: começa em 15, não em 50


@pytest.mark.parametrize("mudanca, trecho", [
    ({"janela_inicio": "18:00", "janela_fim": "09:00"}, "terminar depois"),
    ({"pausa_almoco_inicio": "08:00"}, "dentro do horário"),
    ({"pausa_almoco_fim": None}, "os dois vazios"),
    ({"intervalo_min_seg": 600, "intervalo_max_seg": 300}, "intervalo máximo"),
    ({"followup_dias": [5, 2]}, "lembretes"),
    ({"followup_dias": [2, 40]}, "lembretes"),
    ({"dias_semana": []}, "dia da semana"),
    ({"instancia_evolution": "com espaço"}, "sem espaços"),
    ({"site_url": "yachtsatlas.online"}, "https://"),
])
async def test_criar_recusa_o_que_nao_fecha(mudanca, trecho):
    with pytest.raises(AcaoNegada, match=trecho):
        await criar(RepoMemoria(), {**NOVA, **mudanca}, HOJE)


async def test_um_numero_por_produto():
    repo = RepoMemoria()
    repo.nova_campanha(nome="Inspetores", produto="axos_relatorios", instancia_evolution="prospector-axos")
    with pytest.raises(AcaoNegada, match="é do Axos Relatórios"):
        await criar(repo, {**NOVA, "instancia_evolution": "prospector-axos"}, HOJE)


async def test_ativar_exige_roteiro_e_uma_ativa_por_numero():
    repo = RepoMemoria()
    a = await criar(repo, NOVA, HOJE)
    with pytest.raises(AcaoNegada, match="roteiro"):
        await editar(repo, a["id"], {"ativa": True}, HOJE)
    a = await editar(repo, a["id"], {"roteiro": "Produto: Programa Atlas.", "ativa": True}, HOJE)
    assert a["ativa"] is True

    b = await criar(repo, {**NOVA, "nome": "Estaleiros", "roteiro": "Produto: Programa Atlas."}, HOJE)
    with pytest.raises(AcaoNegada, match="já está ativa no mesmo número"):
        await editar(repo, b["id"], {"ativa": True}, HOJE)
    await editar(repo, a["id"], {"ativa": False}, HOJE)
    assert (await editar(repo, b["id"], {"ativa": True}, HOJE))["ativa"] is True


async def test_editar_produto_nao_muda_e_aquecimento_religado_recomeca():
    repo = RepoMemoria()
    c = await criar(repo, NOVA, date(2026, 11, 1))
    with pytest.raises(AcaoNegada, match="produto não muda"):
        await editar(repo, c["id"], {"produto": "axos_relatorios"}, HOJE)
    await editar(repo, c["id"], {"aquecimento": False}, HOJE)
    c = await editar(repo, c["id"], {"aquecimento": True}, HOJE)
    assert c["aquecimento_desde"] == HOJE
    # tirar a pausa de almoço: os dois vazios
    c = await editar(repo, c["id"], {"pausa_almoco_inicio": None, "pausa_almoco_fim": None}, HOJE)
    assert c["pausa_almoco_inicio"] is None
    with pytest.raises(NaoEncontrado):
        await editar(repo, "nao-existe", {"nome": "x"}, HOJE)


def test_aquecimento_sobe_10_por_semana_ate_o_teto():
    c = {"limite_diario": 40, "aquecimento": True, "aquecimento_desde": "2026-12-01"}
    assert [limite_do_dia(c, date(2026, 12, d)) for d in (1, 7, 8, 15, 22, 29)] == [15, 15, 25, 35, 40, 40]
    assert dia_do_teto(c, HOJE) == date(2026, 12, 22)
    assert limite_do_dia({**c, "aquecimento": False}, date(2026, 12, 1)) == 40
    assert limite_do_dia({**c, "limite_diario": 10}, date(2026, 12, 1)) == 10  # teto abaixo de 15


def test_dias_da_semana_da_campanha():
    sabado = datetime(2026, 12, 26, 10, 0, tzinfo=SP)
    base = {"janela_inicio": "09:00", "janela_fim": "18:00"}
    assert not dentro_da_janela(sabado, base)  # padrão: dias úteis
    assert dentro_da_janela(sabado, {**base, "dias_semana": [6]})
    assert not dentro_da_janela(datetime(2026, 12, 21, 10, 0, tzinfo=SP), {**base, "dias_semana": [6]})


async def test_verificacoes_mostram_o_aquecimento():
    repo = RepoMemoria()
    repo.nova_campanha(nome="Atlas", produto="programa_atlas", instancia_evolution="atlas", limite_diario=40,
                       aquecimento=True, aquecimento_desde="2026-12-14")
    r = await verificar(repo, ambiente(), AGORA)
    itens = por_id(r["numeros"][0]["itens"])
    assert itens["aquecimento"]["estado"] == "ok"
    assert "hoje até 25 por dia" in itens["aquecimento"]["detalhe"] and "até 40 (em 04/01)" in itens["aquecimento"]["detalhe"]
    assert "de 25" in itens["envios_hoje"]["detalhe"]


class AgenteFalso:
    def __init__(self):
        self.campanhas = []

    async def primeira_mensagem(self, campanha, lead, momento, tipo):
        self.campanhas.append(campanha)
        return Resultado(f"Oi, {lead['nome']}!", uso={"tokens_entrada": 10, "tokens_saida": 5}, custo_usd=0.001)

    async def responder(self, ctx, historico, momento):
        self.campanhas.append(ctx.campanha)
        ctx.acoes.append({"ferramenta": "transferir_para_humano", "entrada": {"motivo": "pediu preço"}})
        return Resultado(None, ctx.acoes, humano=True, uso={"tokens_entrada": 20}, custo_usd=0.002)


async def test_simulador_usa_o_rascunho_nao_grava_conversa_e_conta_o_custo():
    repo = RepoMemoria()
    c = repo.nova_campanha(nome="Atlas", roteiro="antigo")
    agente = AgenteFalso()
    momento = datetime(2026, 12, 21, 10, 0, tzinfo=SP)

    r = await simular(repo, agente, "claude-haiku-5-5", c, {"nome": "Ana", "telefone": "+5511999999999"}, [],
                      momento, {"roteiro": "novo", "limite_diario": 50})
    assert r["texto"] == "Oi, Ana!"
    assert agente.campanhas[-1]["roteiro"] == "novo" and agente.campanhas[-1]["limite_diario"] == 20  # só o texto

    r = await simular(repo, agente, "claude-haiku-5-5", c, {}, [{"autor": "lead", "texto": "quanto custa?"}], momento)
    assert r["humano"] is True and r["acoes"][0]["ferramenta"] == "transferir_para_humano"

    assert repo.leads == {} and repo.conversas == {}  # nada gravado
    assert [(u["campanha_id"], u["conversa_id"], u["custo_usd"]) for u in repo.usos] == [
        (c["id"], None, 0.001), (c["id"], None, 0.002)]
    assert c["roteiro"] == "antigo"


async def test_rotas_de_campanha():
    repo = RepoMemoria()
    app.state.repo = repo
    app.dependency_overrides[exigir_operador] = lambda: "marcos"
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            r = await cli.post("/api/campanhas", json={**NOVA, "ativa": True})
            assert r.status_code == 200 and r.json()["ativa"] is False
            cid = r.json()["id"]
            r = await cli.patch(f"/api/campanhas/{cid}", json={"ativa": True})
            assert r.status_code == 409 and "roteiro" in r.json()["detail"]
            r = await cli.patch(f"/api/campanhas/{cid}", json={"janela_inicio": "25:00"})
            assert r.status_code == 422
            r = await cli.patch(f"/api/campanhas/{cid}", json={"limite_diario": 30, "dias_semana": [1, 3, 5]})
            assert r.json()["limite_diario"] == 30 and r.json()["dias_semana"] == [1, 3, 5]
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            assert (await cli.patch(f"/api/campanhas/{cid}", json={"ativa": True})).status_code == 401
    finally:
        app.dependency_overrides.clear()
