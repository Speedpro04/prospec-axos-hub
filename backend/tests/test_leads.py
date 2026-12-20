"""Tela de Leads: conferir e importar planilha, e ações em lote."""

import pytest

from app.repo import RepoMemoria
from app.servicos.leads import acao_em_lote, importar
from app.servicos.painel import AcaoNegada, NaoEncontrado


def base():
    repo = RepoMemoria()
    atlas = repo.nova_campanha(nome="Atlas", produto="programa_atlas")
    axos = repo.nova_campanha(nome="Axos", produto="axos_relatorios")
    return repo, atlas, axos


PLANILHA = [
    {"nome": "  Carlos   Mendes ", "telefone": "(24) 99981-1020", "empresa": "Marina Azul", "cidade": "Angra", "uf": "rj"},
    {"nome": "Ana", "telefone": "12 99810-2233", "uf": "São Paulo"},
    {"nome": "Repetido", "telefone": "+55 24 99981-1020"},
    {"nome": "Sem número", "telefone": "abc"},
    {"nome": "Fixo sem DDD", "telefone": "3333-4444"},
    {"nome": "Já na base", "telefone": "11 98888-7777"},
    {"nome": "Pediu para sair", "telefone": "11 97777-6666"},
]


async def preparar_base(repo, campanha):
    repo.novo_lead(campanha["id"], "+5511988887777", status="abordado")
    await repo.registrar_optout("+5511977776666", "pediu")


async def test_conferir_nao_grava_e_explica_cada_problema():
    repo, atlas, _ = base()
    await preparar_base(repo, atlas)
    r = await importar(repo, atlas["id"], PLANILHA, gravar=False, na_fila=False)

    assert (r["total"], r["validos"], r["duplicados"], r["invalidos"], r["optout"]) == (7, 2, 2, 2, 1)
    assert r["importados"] is None
    assert [(p["indice"], p["motivo"]) for p in r["problemas"]] == [
        (2, "repetido na planilha"), (3, "telefone inválido"), (4, "telefone inválido"),
        (5, "já está na base"), (6, "em opt-out"),
    ]
    assert r["problemas"][3]["telefone"] == "11 98888-7777"  # como está na planilha
    assert len(repo.leads) == 1  # nada gravado


async def test_importar_grava_normalizado_e_so_cadastra_por_padrao():
    repo, atlas, _ = base()
    await preparar_base(repo, atlas)
    r = await importar(repo, atlas["id"], PLANILHA, gravar=True, na_fila=False)

    assert r["importados"] == 2
    carlos = await repo.lead_por_telefone("+5524999811020")
    assert carlos["nome"] == "Carlos Mendes" and carlos["uf"] == "RJ" and carlos["status"] == "novo"
    assert carlos["campanha_id"] == atlas["id"] and carlos["origem"] == "csv"
    ana = await repo.lead_por_telefone("+5512998102233")
    assert ana["uf"] is None  # "São Paulo" não é sigla


async def test_importar_direto_na_fila():
    repo, atlas, _ = base()
    await importar(repo, atlas["id"], PLANILHA[:2], gravar=True, na_fila=True)
    assert {l["status"] for l in repo.leads.values()} == {"na_fila"}


async def test_importar_campanha_inexistente_e_limite():
    repo, _, _ = base()
    with pytest.raises(NaoEncontrado):
        await importar(repo, "nao-existe", PLANILHA, gravar=False, na_fila=False)
    repo2, atlas, _ = base()
    with pytest.raises(AcaoNegada, match="no máximo"):
        await importar(repo2, atlas["id"], [{"telefone": "1"}] * 5001, gravar=False, na_fila=False)


async def test_mover_so_quem_ainda_nao_foi_abordado():
    repo, atlas, axos = base()
    novo = repo.novo_lead(atlas["id"], "+5511900000001", status="novo")
    fila = repo.novo_lead(atlas["id"], "+5511900000002", status="na_fila")
    conversando = repo.novo_lead(atlas["id"], "+5511900000003", status="respondeu")

    r = await acao_em_lote(repo, [novo["id"], fila["id"], conversando["id"], novo["id"]], "mover", axos["id"])

    assert r == {"alterados": 2, "ignorados": 1}
    assert repo.leads[novo["id"]]["campanha_id"] == axos["id"]
    assert repo.leads[conversando["id"]]["campanha_id"] == atlas["id"]


async def test_tirar_e_colocar_na_fila():
    repo, atlas, _ = base()
    fila = repo.novo_lead(atlas["id"], "+5511900000001", status="na_fila")
    abordado = repo.novo_lead(atlas["id"], "+5511900000002", status="abordado")

    assert await acao_em_lote(repo, [fila["id"], abordado["id"]], "tirar_da_fila") == {"alterados": 1, "ignorados": 1}
    assert repo.leads[fila["id"]]["status"] == "novo"
    assert await acao_em_lote(repo, [fila["id"]], "colocar_na_fila") == {"alterados": 1, "ignorados": 0}
    assert repo.leads[fila["id"]]["status"] == "na_fila"
    # fila e novo são topo do funil: não grava mudança de etapa
    assert not [e for e in repo.eventos if e["tipo"] == "etapa"]


async def test_mover_para_campanha_inexistente():
    repo, atlas, _ = base()
    lead = repo.novo_lead(atlas["id"], "+5511900000001", status="novo")
    with pytest.raises(NaoEncontrado):
        await acao_em_lote(repo, [lead["id"]], "mover", "nao-existe")


# --- rotas HTTP (sem subir o app inteiro: o repositório em memória entra no lugar do Supabase) ---

import httpx  # noqa: E402

from app.auth_painel import exigir_operador  # noqa: E402
from app.main import app  # noqa: E402


async def cliente(repo, operador=True):
    app.state.repo = repo
    app.dependency_overrides.clear()
    if operador:
        app.dependency_overrides[exigir_operador] = lambda: "marcos"
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste")


async def test_rota_importar_confere_e_grava():
    repo, atlas, _ = base()
    async with await cliente(repo) as c:
        corpo = {"campanha_id": atlas["id"], "linhas": PLANILHA[:2], "gravar": False}
        r = await c.post("/api/leads/importar", json=corpo)
        assert r.status_code == 200 and r.json()["validos"] == 2 and r.json()["importados"] is None
        r = await c.post("/api/leads/importar", json={**corpo, "gravar": True, "na_fila": True})
        assert r.json()["importados"] == 2
        r = await c.post("/api/leads/importar", json={**corpo, "campanha_id": "nao-existe"})
        assert r.status_code == 404
    app.dependency_overrides.clear()
    assert {l["status"] for l in repo.leads.values()} == {"na_fila"}


async def test_rota_lote_e_validacao():
    repo, atlas, _ = base()
    lead = repo.novo_lead(atlas["id"], "+5511900000001", status="novo")
    async with await cliente(repo) as c:
        r = await c.post("/api/leads/lote", json={"ids": [lead["id"]], "acao": "colocar_na_fila"})
        assert r.json() == {"alterados": 1, "ignorados": 0}
        assert (await c.post("/api/leads/lote", json={"ids": [lead["id"]], "acao": "apagar"})).status_code == 422
        assert (await c.post("/api/leads/lote", json={"ids": [], "acao": "tirar_da_fila"})).status_code == 422
    app.dependency_overrides.clear()


async def test_rotas_de_leads_exigem_login():
    repo, atlas, _ = base()
    async with await cliente(repo, operador=False) as c:
        r = await c.post("/api/leads/importar", json={"campanha_id": atlas["id"], "linhas": [], "gravar": True})
        assert r.status_code == 401
        r = await c.post("/api/leads/lote", json={"ids": ["x"], "acao": "tirar_da_fila"})
        assert r.status_code == 401
    assert repo.leads == {}
