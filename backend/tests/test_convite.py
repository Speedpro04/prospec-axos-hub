"""Convite para os 15 minutos com o teste grátis, 10 minutos depois do site (Marcos, 22/12/2026)."""

import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.agente import convite
from app.servicos.atendimento import AGENDA_CONVITE
from app.servicos.painel import AcoesPainel
from app.whatsapp.base import MensagemRecebida
from tests.conftest import TESTE
from tests.fakes import resposta, texto

BRASILIA = ZoneInfo("America/Sao_Paulo")
SITE = "Boa, Pedro! Tem um vídeo de 1 minuto na página inicial: https://yachtsatlas.online. Faz sentido para vocês?"
APROVADO = ("Pedro, conseguiu ver o vídeo? Uma coisa boa: a sua Marina pode começar com 30 dias de teste grátis! Eu te "
            "mostro como funciona em 15 minutos, com a frota de vocês. Fica melhor amanhã às 10h ou segunda às 15h?")


def _em(dia, hora, minuto=0):
    return datetime(2026, 12, dia, hora, minuto, tzinfo=BRASILIA)


def _msg(fala, id_):
    return MensagemRecebida(telefone=TESTE, texto=fala, evolution_id=id_, de_mim=False, instancia="")


async def _ate_o_site(montar, *depois, falas=("Fala com o Pedro da Marina Cruz de Malta",), site=SITE):
    """Conversa em que a última resposta da IA leva o site. Devolve também a conversa."""
    repo, evo, claude, at, camp = montar(*[resposta(texto(f"Resposta {i}.")) for i in range(len(falas) - 1)],
                                         resposta(texto(site)), *depois)
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    for i, fala in enumerate(falas):
        await at.receber(_msg(fala, f"E{i}"))
        await at.aguardar_pendentes()
    return repo, evo, claude, at, lead, await repo.obter_ou_criar_conversa(lead["id"])


def test_texto_aprovado_e_horarios_do_calendario():
    assert convite.texto("Pedro", _em(22, 8)) == APROVADO
    sem_nome = convite.texto(None, _em(22, 8), com_video=False)
    assert sem_nome.startswith("Conseguiu ver o site? Uma coisa boa")
    assert convite.texto("Pedro", _em(28, 9), outro_dia=True).startswith("Bom dia, Pedro! Conseguiu ver o vídeo?")
    assert convite.horarios(_em(23, 10)) == "segunda às 10h ou terça às 15h"  # pula o Natal e o fim de semana
    assert convite.horarios(_em(28, 10)) == "amanhã às 10h ou quarta às 15h"
    assert convite.horarios(_em(30, 10)) == "segunda às 10h ou terça às 15h"  # 04/01 e 05/01


def test_hora_boa_e_manha_seguinte():
    assert convite.hora_boa(_em(22, 7)) and convite.hora_boa(_em(22, 20, 59))
    assert not convite.hora_boa(_em(22, 21)) and not convite.hora_boa(_em(22, 6, 59))
    assert convite.proxima_manha(_em(22, 22)) == _em(23, 9)
    assert convite.proxima_manha(_em(22, 0, 10)) == _em(22, 9)
    assert convite.proxima_manha(_em(23, 23)) == _em(28, 9)


async def test_convite_sai_dez_minutos_depois_do_site(montar, monkeypatch):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar, resposta(texto("Pedro")))
    quando = await at.estado.proximo_horario(AGENDA_CONVITE)
    assert 590 <= quando - time.time() <= 600
    assert len(evo.enviadas) == 1  # antes da hora, nada

    monkeypatch.setattr("app.servicos.atendimento.agora", lambda _f: _em(22, 8))
    await at.estado.agendar(AGENDA_CONVITE, conversa["id"], time.time() - 1)
    await at.aguardar_pendentes()
    assert evo.enviadas[-1]["texto"].startswith(("Pedro, conseguiu", "Bom dia, Pedro!"))
    assert "30 dias de teste grátis" in evo.enviadas[-1]["texto"]
    assert any(e["tipo"] == "convite_site" for e in repo.eventos)
    assert await at.estado.proximo_horario(AGENDA_CONVITE) is None  # uma vez só
    await at.aguardar_pendentes()
    assert len(evo.enviadas) == 2


async def test_quem_responde_antes_nao_recebe_o_convite(montar):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar, resposta(texto("Que bom que gostou!")))
    await at.receber(_msg("Vi sim, gostei", "E9"))
    await at.aguardar_pendentes()
    assert await at.estado.proximo_horario(AGENDA_CONVITE) is None
    assert await at.convidar(conversa["id"], _em(22, 8)) == "nao_cabe"  # mesmo se a agenda disparasse
    assert len(evo.enviadas) == 2


async def test_pessoa_escreve_enquanto_o_convite_e_montado(montar):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar)

    async def nome_dito(historico):
        await repo.inserir_mensagem(conversa["id"], "entrada", "lead", "Vi agora", processada=False)
        return "Pedro", {}, 0.0
    at.agente.nome_dito = nome_dito
    assert await at.convidar(conversa["id"], _em(22, 8)) == "nao_cabe"
    assert len(evo.enviadas) == 1


async def test_tarde_da_noite_fica_para_a_manha(montar):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar)
    assert await at.convidar(conversa["id"], _em(22, 22)) == "adiado"
    assert await at.estado.proximo_horario(AGENDA_CONVITE) == _em(23, 9).timestamp()
    assert len(evo.enviadas) == 1


async def test_sem_convite_quando_marcos_assume_recomeca_ou_ja_agendou(montar):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar)
    painel = AcoesPainel(repo, at)
    await painel.recomecar(conversa["id"])
    assert await at.estado.proximo_horario(AGENDA_CONVITE) is None
    assert await at.convidar(conversa["id"], _em(22, 8)) == "nao_cabe"  # a conversa nova está vazia

    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar)
    await AcoesPainel(repo, at).assumir(conversa["id"])
    assert await at.convidar(conversa["id"], _em(22, 8)) == "nao_cabe"

    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar)
    await repo.atualizar_lead(lead["id"], status="agendado")
    assert await at.convidar(conversa["id"], _em(22, 8)) == "nao_cabe"
    assert len(evo.enviadas) == 1


async def test_site_repetido_e_outro_produto_nao_marcam_convite(montar):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar, resposta(texto(SITE)))
    await at.receber(_msg("Me manda o site de novo?", "E9"))
    await at.aguardar_pendentes()
    assert await at.estado.proximo_horario(AGENDA_CONVITE) is None  # só na primeira vez

    repo, evo, claude, at, camp = montar(resposta(texto("Dá uma olhada: https://axosrelatorios.com")))
    await repo.atualizar_campanha(camp["id"], produto="axos_relatorios", site_url="https://axosrelatorios.com")
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(_msg("Tem site?", "E1"))
    await at.aguardar_pendentes()
    assert len(evo.enviadas) == 1 and await at.estado.proximo_horario(AGENDA_CONVITE) is None


@pytest.mark.parametrize("dito, esperado", [("Pedro", "Pedro"), ("pedro.", "Pedro"), ("PEDRO", "Pedro"), ("Pedro Paulo", "Pedro"),
                                            ("Pedro é o nome que a pessoa disse", None), ("NENHUM", None),
                                            ("Carlos", None), ("https://golpe.com", None)])
async def test_nome_so_vale_se_a_pessoa_disse(montar, dito, esperado):
    _, _, _, at, _ = montar(resposta(texto(dito)))
    historico = [{"autor": "ia", "texto": "Com quem eu falo?"}, {"autor": "lead", "texto": "Fala com o Pedro"}]
    assert (await at.agente.nome_dito(historico))[0] == esperado


def test_teste_gratis_entra_no_convite_da_fase_de_gestao_uma_vez():
    from app.agente.guarda import teste_citado
    from app.agente.prompt import bloco_variavel
    fase = lambda **k: bloco_variavel({}, _em(22, 8), 6, True, **k)
    assert "30 dias de teste grátis" in fase(produto="programa_atlas")
    assert "30 dias" not in fase(produto="programa_atlas", teste_citado=True)
    assert "30 dias" not in fase(produto="axos_relatorios")
    assert teste_citado([{"autor": "ia", "texto": APROVADO}])
    assert not teste_citado([{"autor": "lead", "texto": "Tem 30 dias?"}])
