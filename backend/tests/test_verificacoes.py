"""Tela Verificações: cada checagem com o estado certo, sem chamar Evolution nem Supabase de verdade."""

from datetime import datetime, timedelta, timezone

import pytest

from app.repo import RepoMemoria
from app.verificacoes import Ambiente, verificar

AGORA = datetime(2026, 12, 21, 15, 0, tzinfo=timezone.utc)  # segunda, 12h em São Paulo


class WhatsAppFalso:
    def __init__(self, estados: dict[str, str] | None = None, erro: bool = False) -> None:
        self.estados = estados or {}
        self.erro = erro

    async def estado_conexao(self, instancia):
        if self.erro:
            raise RuntimeError("timeout")
        return self.estados.get(instancia, "close")


def ambiente(whatsapp=None, **campos) -> Ambiente:
    base = dict(
        whatsapp=whatsapp or WhatsAppFalso({"atlas": "open", "axos": "open"}),
        modelo="claude-haiku-5-5", modo_teste=True, total_permitidos=2, worker_ativo=True,
        ultima_rodada=AGORA - timedelta(seconds=40), ultimo_webhook={"atlas": AGORA - timedelta(minutes=3)},
        ligado_em=AGORA - timedelta(hours=1), fuso="America/Sao_Paulo", estado="redis",
    )
    base.update(campos)
    return Ambiente(**base)


def por_id(itens):
    return {i["id"]: i for i in itens}


def repo_com_campanhas(**atlas):
    repo = RepoMemoria()
    a = repo.nova_campanha(nome="Atlas marinas", produto="programa_atlas", instancia_evolution="atlas",
                           limite_diario=15, **atlas)
    r = repo.nova_campanha(nome="Axos inspetores", produto="axos_relatorios", instancia_evolution="axos",
                           limite_diario=15)
    return repo, a, r


@pytest.mark.asyncio
async def test_tudo_em_ordem():
    repo, atlas, _ = repo_com_campanhas()
    repo.novo_lead(atlas["id"], "+5512999990001", status="abordado", abordado_em=AGORA - timedelta(hours=1))
    r = await verificar(repo, ambiente(), AGORA)

    sistema = por_id(r["sistema"])
    assert [i["id"] for i in r["sistema"]] == ["backend", "redis", "worker", "banco", "ia", "modo_teste"]
    assert sistema["redis"]["estado"] == "ok" and "Esta cópia do backend roda o worker" in sistema["redis"]["detalhe"]
    assert sistema["worker"]["estado"] == "ok"
    assert sistema["modo_teste"]["estado"] == "ok" and "2 números liberados" in sistema["modo_teste"]["detalhe"]
    assert sistema["ia"]["estado"] == "info"  # nenhuma chamada registrada ainda

    assert [n["produto"] for n in r["numeros"]] == ["programa_atlas", "axos_relatorios"]
    atlas_itens = por_id(r["numeros"][0]["itens"])
    assert len(r["numeros"][0]["itens"]) == 10
    assert atlas_itens["conexao"]["estado"] == "ok"
    assert atlas_itens["webhook"]["estado"] == "ok" and "há 3 min" in atlas_itens["webhook"]["detalhe"]
    assert atlas_itens["campanha"]["estado"] == "ok"
    assert atlas_itens["envios_hoje"]["detalhe"] == "1 de 15."
    assert atlas_itens["taxa_resposta"]["estado"] == "info"  # menos de 50 abordagens
    assert not any(i["estado"] in ("atencao", "falha") for i in r["numeros"][0]["itens"])
    # o Axos ainda não recebeu nenhum webhook: informação, não falha
    assert por_id(r["numeros"][1]["itens"])["webhook"]["estado"] == "info"


@pytest.mark.asyncio
async def test_produto_sem_campanha_vira_informacao():
    repo = RepoMemoria()
    repo.nova_campanha(produto="programa_atlas", instancia_evolution="atlas", limite_diario=15)
    r = await verificar(repo, ambiente(), AGORA)
    axos = r["numeros"][1]
    assert axos["campanha"] is None and axos["instancia"] is None
    assert len(axos["itens"]) == 10
    assert {i["estado"] for i in axos["itens"]} <= {"info", "ok"}
    assert por_id(axos["itens"])["campanha"]["acao"] == {"rotulo": "Criar campanha", "destino": "/campanhas"}


@pytest.mark.asyncio
async def test_mesma_instancia_em_dois_produtos_e_falha():
    repo = RepoMemoria()
    repo.nova_campanha(nome="Atlas", produto="programa_atlas", instancia_evolution="unica", limite_diario=15)
    repo.nova_campanha(nome="Axos", produto="axos_relatorios", instancia_evolution="unica", limite_diario=15)
    r = await verificar(repo, ambiente(WhatsAppFalso({"unica": "open"})), AGORA)
    for numero in r["numeros"]:
        assert por_id(numero["itens"])["campanha"]["estado"] == "falha"


@pytest.mark.asyncio
async def test_conexao_desconectada_ou_sem_resposta():
    repo, _, _ = repo_com_campanhas()
    r = await verificar(repo, ambiente(WhatsAppFalso({"atlas": "close", "axos": "connecting"})), AGORA)
    assert por_id(r["numeros"][0]["itens"])["conexao"]["estado"] == "falha"
    assert por_id(r["numeros"][0]["itens"])["conexao"]["acao"]["rotulo"] == "Reconectar"
    assert por_id(r["numeros"][1]["itens"])["conexao"]["estado"] == "atencao"

    r = await verificar(repo, ambiente(WhatsAppFalso(erro=True)), AGORA)
    assert por_id(r["numeros"][0]["itens"])["conexao"]["estado"] == "falha"
    assert "timeout" in por_id(r["numeros"][0]["itens"])["conexao"]["detalhe"]


@pytest.mark.asyncio
async def test_campanha_pausada_mostra_o_motivo():
    repo, atlas, _ = repo_com_campanhas(ativa=False)
    await repo.registrar_evento(None, "campanha_pausada",
                                {"campanha_id": atlas["id"], "abordados": 50, "responderam": 1})
    r = await verificar(repo, ambiente(), datetime.now(timezone.utc))
    ativa = por_id(r["numeros"][0]["itens"])["ativa"]
    assert ativa["estado"] == "atencao"
    assert "1 de 50" in ativa["detalhe"]
    assert ativa["acao"]["destino"] == f"/campanhas/{atlas['id']}"


@pytest.mark.asyncio
async def test_mensagem_no_numero_errado_e_erros_de_envio():
    repo, atlas, axos = repo_com_campanhas()
    lead_atlas = repo.novo_lead(atlas["id"], "+5512999990001")
    await repo.registrar_evento(lead_atlas["id"], "instancia_divergente", {"recebida_em": "axos", "campanha": "atlas"})
    await repo.registrar_evento(lead_atlas["id"], "erro", {"etapa": "envio", "erro": "HTTP 500"})
    r = await verificar(repo, ambiente(), datetime.now(timezone.utc))

    atlas_itens, axos_itens = por_id(r["numeros"][0]["itens"]), por_id(r["numeros"][1]["itens"])
    # a mensagem chegou no número do Axos: o alerta aparece no cartão do Axos
    assert axos_itens["numero_errado"]["estado"] == "atencao"
    assert axos_itens["numero_errado"]["acao"]["destino"] == "/conversas?produto=axos-relatorios"
    assert atlas_itens["numero_errado"]["estado"] == "ok"
    # o erro de envio é do lead do Atlas
    assert atlas_itens["erros_envio"]["estado"] == "atencao" and "HTTP 500" in atlas_itens["erros_envio"]["detalhe"]
    assert axos_itens["erros_envio"]["estado"] == "ok"


@pytest.mark.asyncio
async def test_taxa_de_resposta_abaixo_do_minimo():
    repo, atlas, _ = repo_com_campanhas()
    for i in range(50):
        repo.novo_lead(atlas["id"], f"+55129999{i:05d}", status="respondeu" if i == 0 else "sem_resposta")
    r = await verificar(repo, ambiente(), AGORA)
    taxa = por_id(r["numeros"][0]["itens"])["taxa_resposta"]
    assert taxa["estado"] == "falha" and "1 de 50" in taxa["detalhe"]


@pytest.mark.asyncio
async def test_limite_acima_do_aquecimento_e_sistema_com_problemas():
    repo, _, _ = repo_com_campanhas()
    repo.campanhas[next(iter(repo.campanhas))]["limite_diario"] = 30
    amb = ambiente(worker_ativo=True, ultima_rodada=AGORA - timedelta(minutes=20), modo_teste=False)
    r = await verificar(repo, amb, AGORA)
    assert por_id(r["numeros"][0]["itens"])["aquecimento"]["estado"] == "atencao"
    sistema = por_id(r["sistema"])
    assert sistema["worker"]["estado"] == "falha"
    assert sistema["modo_teste"]["estado"] == "atencao"

    r = await verificar(repo, ambiente(worker_ativo=False), AGORA)
    assert por_id(r["sistema"])["worker"]["estado"] == "atencao"


@pytest.mark.asyncio
async def test_banco_fora_do_ar():
    class RepoQuebrado(RepoMemoria):
        async def campanhas_todas(self):
            raise ConnectionError("sem rede")

    r = await verificar(RepoQuebrado(), ambiente(), AGORA)
    assert por_id(r["sistema"])["banco"]["estado"] == "falha"
    assert r["numeros"] == []


@pytest.mark.asyncio
async def test_redis_fora_e_sem_redis():
    repo, _, _ = repo_com_campanhas()
    fora = por_id((await verificar(repo, ambiente(estado_erro="ConnectionError"), AGORA))["sistema"])["redis"]
    assert fora["estado"] == "falha" and "ConnectionError" in fora["detalhe"]
    outra = por_id((await verificar(repo, ambiente(lider=False), AGORA))["sistema"])["redis"]
    assert outra["estado"] == "ok" and "Outra cópia" in outra["detalhe"]
    sem = por_id((await verificar(repo, ambiente(estado="memoria"), AGORA))["sistema"])["redis"]
    assert sem["estado"] == "atencao" and "REDIS_URL" in sem["detalhe"]
