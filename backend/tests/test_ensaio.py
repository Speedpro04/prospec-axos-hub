"""Ensaio do scheduler no número de teste (Marcos, 22/12/2026)."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.agente.guarda import pergunta_nome
from app.servicos.ensaio import Ensaio
from app.servicos.envio import Envio
from app.servicos.painel import AcoesPainel
from tests.conftest import TESTE


def _em(hora, minuto=0, dia=23):
    return datetime(2026, 12, dia, hora, minuto, tzinfo=ZoneInfo("America/Sao_Paulo"))


def _preparar(montar, *quando, tel=TESTE, modo_teste=True, **lead):
    repo, evo, claude, at, camp = montar()  # a abertura não chama o modelo
    camp["ativa"] = False  # como em produção: o ensaio não liga a campanha
    alvo = repo.novo_lead(camp["id"], tel, **{"status": "agendado", **lead})
    repo.ensaios = [{"id": str(i), "lead_id": alvo["id"], "quando": q} for i, q in enumerate(quando)]
    envio = Envio(repo, at, at.agente, "America/Sao_Paulo")
    return repo, evo, alvo, Ensaio(envio, AcoesPainel(repo, at), modo_teste)


async def _parar_conversa(repo, lead, momento):
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await repo.atualizar_conversa(conversa["id"], ultima_mensagem_em=momento)


async def test_aborda_na_hora_e_recomeca_a_conversa(montar):
    repo, evo, lead, ensaio = _preparar(montar, _em(9, 7), _em(9, 41))
    outro = repo.novo_lead(lead["campanha_id"], "+5512911112222", status="na_fila")
    assert await ensaio.rodada(_em(9, 6)) == "nada"
    assert await ensaio.rodada(_em(9, 7)) == "abordou"
    primeira = evo.enviadas[0]["texto"]
    assert len(evo.enviadas) == 1 and "o Marcos, do Programa Atlas" in primeira and pergunta_nome(primeira)
    assert (await repo.lead(lead["id"]))["status"] == "abordado"
    assert await ensaio.rodada(_em(9, 8)) == "nada"  # uma vez só

    await _parar_conversa(repo, lead, _em(9, 35))
    assert await ensaio.rodada(_em(9, 41)) == "conversa_em_andamento"
    assert await ensaio.rodada(_em(9, 45)) == "abordou"
    assert evo.enviadas[1]["texto"] != primeira  # nunca duas aberturas iguais seguidas
    assert len(evo.enviadas) == 2 and {m["telefone"] for m in evo.enviadas} == {TESTE}
    assert (await repo.lead(outro["id"]))["status"] == "na_fila"
    assert len([e for e in repo.eventos if e["tipo"] == "recomecada_ia"]) == 2
    assert all(e["resultado"] == "abordou" for e in repo.ensaios)


async def test_almoco_espera_e_outro_dia_nao_sai(montar):
    repo, evo, lead, ensaio = _preparar(montar, _em(11, 55))
    assert await ensaio.rodada(_em(12, 5)) == "fora_da_janela"
    assert await ensaio.rodada(_em(9, 30, dia=28)) == "nada"
    assert evo.enviadas == []
    assert await ensaio.rodada(_em(14, 0)) == "abordou"


async def test_travas(montar):
    _, evo, _, ensaio = _preparar(montar, _em(10), modo_teste=False)
    assert await ensaio.rodada(_em(10)) == "modo_teste_desligado"
    _, evo2, _, ensaio = _preparar(montar, _em(10), tel="+5512911112222")
    assert await ensaio.rodada(_em(10)) == "numero_nao_permitido"
    repo, evo3, lead, ensaio = _preparar(montar, _em(10), status="optout")
    assert await ensaio.rodada(_em(10)) == "lead_encerrado"
    assert evo.enviadas == evo2.enviadas == evo3.enviadas == []


async def test_falha_nao_repete_nem_trava_o_dia(montar):
    repo, evo, lead, ensaio = _preparar(montar, _em(9), _em(10))

    async def quebra(*_a, **_k):
        raise RuntimeError("fora do ar")
    certo, ensaio.envio.agente.primeira_mensagem = ensaio.envio.agente.primeira_mensagem, quebra
    assert await ensaio.rodada(_em(9)) == "erro: RuntimeError"
    assert await ensaio.rodada(_em(9, 1)) == "nada"
    ensaio.envio.agente.primeira_mensagem = certo
    assert await ensaio.rodada(_em(10)) == "abordou"
    assert repo.ensaios[0]["feito_em"] <= datetime.now(timezone.utc) + timedelta(seconds=1)
