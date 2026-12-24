"""Convite para os 15 minutos com o teste grátis, 10 minutos depois do site (Marcos, 22/12/2026)."""

import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.agente import convite
from app.servicos.atendimento import AGENDA_CONVITE, AGENDA_RETORNO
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


async def test_site_repetido_nao_marca_convite(montar):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar, resposta(texto(SITE)))
    await at.receber(_msg("Me manda o site de novo?", "E9"))
    await at.aguardar_pendentes()
    assert await at.estado.proximo_horario(AGENDA_CONVITE) is None  # só na primeira vez


# --- Axos Relatórios: mesmos textos, com a empresa e o ensaio no lugar da Marina e da frota (Marcos, 24/12/2026) ---
def test_textos_aprovados_do_axos():
    from app.agente.guarda import problemas
    axos = {"produto": "axos_relatorios"}
    convidar = convite.texto("Carlos", _em(23, 10), com_video=False, **axos)
    assert convidar == (
        "Carlos, conseguiu ver o site? Uma coisa boa: a sua empresa pode começar com 30 dias de teste grátis! Eu te mostro "
        "como funciona em 15 minutos, com um ensaio de vocês. Fica melhor segunda às 10h ou terça às 15h?")
    retornar = convite.texto_retorno("Carlos", _em(23, 10), False, False, **axos)
    assert retornar == (
        "Bom dia, Carlos! Conseguiu ver o site? Uma coisa boa: a sua empresa pode começar com 30 dias de teste grátis! Eu te "
        "mostro como funciona em 15 minutos, com um ensaio de vocês. Fica melhor segunda às 10h ou terça às 15h?")
    assert "30 dias" not in convite.texto_retorno("Carlos", _em(23, 10), False, True, **axos)
    assert problemas(convidar, axos) == [] and problemas(retornar, axos) == []


async def _axos_ate_o_site(montar, *depois):
    repo, evo, claude, at, camp = montar(resposta(texto("Dá uma olhada: https://axosrelatorios.com")), *depois)
    await repo.atualizar_campanha(camp["id"], produto="axos_relatorios", site_url="https://axosrelatorios.com")
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(_msg("Aqui é o Carlos. Tem site?", "E1"))
    await at.aguardar_pendentes()
    assert await at.estado.proximo_horario(AGENDA_CONVITE) is not None
    return evo, at, await repo.obter_ou_criar_conversa(lead["id"])


async def test_axos_recebe_o_convite_dele(montar):
    evo, at, conversa = await _axos_ate_o_site(montar, resposta(texto("Carlos")))
    assert await at.convidar(conversa["id"], _em(22, 8)) == "enviado"
    enviado = evo.enviadas[-1]["texto"]
    assert "a sua empresa pode começar com 30 dias" in enviado and "com um ensaio de vocês" in enviado


async def test_axos_recebe_o_retorno_dele(montar):
    evo, at, conversa = await _axos_ate_o_site(
        montar, resposta(texto("Combinado, Carlos!")), resposta(texto("SIM")), resposta(texto("Carlos")))
    await at.receber(_msg("Vou ver e te falo", "E2"))
    await at.aguardar_pendentes()
    assert await at.estado.proximo_horario(AGENDA_RETORNO) is not None
    assert await at.retornar(conversa["id"], _em(28, 10)) == "enviado"
    enviado = evo.enviadas[-1]["texto"]
    assert enviado.startswith("Bom dia, Carlos! Conseguiu ver o site? Uma coisa boa: a sua empresa pode")
    assert "com um ensaio de vocês" in enviado and "Marina" not in enviado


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
    assert "a empresa pode começar com 30 dias de teste grátis" in fase(produto="axos_relatorios")
    assert "30 dias" not in fase(produto="axos_relatorios", teste_citado=True)
    assert teste_citado([{"autor": "ia", "texto": APROVADO}])
    assert not teste_citado([{"autor": "lead", "texto": "Tem 30 dias?"}])


# --- retorno de dois dias: "nesse caso dois dias é ideal, pq está quente ainda" -----------------------------------
DESPEDIDA = "Irei ver sim e depois conversamos novamente. Obrigado Marcos"


async def _ficou_de_ver(montar, *depois):
    r = await _ate_o_site(montar, resposta(texto("Tá bom, Pedro! Qualquer coisa é só chamar.")), *depois)
    repo, _, _, at, _, _ = r
    await at.receber(_msg(DESPEDIDA, "E9"))
    await at.aguardar_pendentes()
    return r


def test_dia_do_retorno_pula_natal_e_fim_de_semana():
    for hoje, dia in ((21, 23), (22, 28), (28, 30)):  # 24/12 é véspera
        quando = convite.dia_do_retorno(_em(hoje, 18, 39))
        assert (quando.day, quando.hour) == (dia, 10) and quando.minute <= 20
    assert convite.hora_do_retorno(_em(28, 10)) and not convite.hora_do_retorno(_em(28, 18))
    assert not convite.hora_do_retorno(_em(24, 10))


def test_texto_do_retorno():
    assert convite.texto_retorno("Henrique", _em(23, 10), False, False) == (
        "Bom dia, Henrique! Conseguiu ver o site? Uma coisa boa: a sua Marina pode começar com 30 dias de teste grátis! "
        "Eu te mostro como funciona em 15 minutos, com a frota de vocês. Fica melhor segunda às 10h ou terça às 15h?")
    curto = convite.texto_retorno(None, _em(28, 14), True, True)
    assert curto.startswith("Boa tarde! Conseguiu ver o vídeo? Eu te mostro") and "30 dias" not in curto
    assert convite.ja_retornou([{"autor": "ia", "texto": curto}]) and not convite.ja_retornou([{"autor": "ia", "texto": APROVADO}])


async def test_retorno_sai_uma_vez_para_quem_ficou_de_ver(montar, monkeypatch):
    repo, evo, claude, at, lead, conversa = await _ficou_de_ver(
        montar, resposta(texto("SIM")), resposta(texto("Pedro")), resposta(texto("Combinado, Pedro!")))
    quando = await at.estado.proximo_horario(AGENDA_RETORNO)
    assert quando > time.time() + 24 * 3600
    assert await at.estado.proximo_horario(AGENDA_CONVITE) is None

    monkeypatch.setattr("app.servicos.atendimento.agora", lambda _f: _em(28, 10))
    await at.estado.agendar(AGENDA_RETORNO, conversa["id"], time.time() - 1)
    await at.aguardar_pendentes()
    assert evo.enviadas[-1]["texto"].startswith("Bom dia, Pedro! Conseguiu ver o vídeo?") and len(evo.enviadas) == 3
    assert any(e["tipo"] == "retorno_site" for e in repo.eventos)
    assert await at.estado.proximo_horario(AGENDA_RETORNO) is None

    await at.receber(_msg("Ainda não, vou ver hoje", "E10"))  # não entra em outra contagem
    await at.aguardar_pendentes()
    assert await at.estado.proximo_horario(AGENDA_RETORNO) is None


@pytest.mark.parametrize("dito", ["NAO", "NÃO", "Talvez", ""])
async def test_sem_retorno_quando_a_pessoa_nao_ficou_de_ver(montar, dito):
    repo, evo, claude, at, lead, conversa = await _ficou_de_ver(montar, resposta(texto(dito)))
    assert await at.retornar(conversa["id"], _em(28, 10)) == "nao_ficou_de_ver"
    assert len(evo.enviadas) == 2


async def test_retorno_fora_de_hora_e_cancelado(montar):
    repo, evo, claude, at, lead, conversa = await _ficou_de_ver(montar)
    assert await at.retornar(conversa["id"], _em(28, 19)) == "adiado"
    adiado = datetime.fromtimestamp(await at.estado.proximo_horario(AGENDA_RETORNO), BRASILIA)
    assert (adiado.day, adiado.hour) == (29, 10)
    await repo.inserir_mensagem(conversa["id"], "entrada", "lead", "Oi", processada=False)
    assert await at.retornar(conversa["id"], _em(28, 10)) == "nao_cabe"
    await at.agendar(conversa["id"])
    assert await at.estado.proximo_horario(AGENDA_RETORNO) is None

    for acao in ("assumir", "pausar", "recomecar"):
        repo, evo, claude, at, lead, conversa = await _ficou_de_ver(montar)
        await getattr(AcoesPainel(repo, at), acao)(conversa["id"])
        assert await at.estado.proximo_horario(AGENDA_RETORNO) is None
        assert await at.retornar(conversa["id"], _em(28, 10)) == "nao_cabe"
        assert len(evo.enviadas) == 2


async def test_sem_site_nao_marca_retorno(montar):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar, site="Tá bom, Pedro! Até mais.")
    assert await at.estado.proximo_horario(AGENDA_RETORNO) is None


async def test_recomecar_tira_de_agendado_e_libera_o_horario(montar):
    repo, evo, claude, at, lead, conversa = await _ate_o_site(montar)
    await repo.atualizar_lead(lead["id"], status="agendado")
    await repo.registrar_evento(lead["id"], "agendou", {"inicio": "2026-12-28T15:00", "quando": "segunda"})
    assert await repo.horarios_ocupados(_em(22, 18)) == [datetime(2026, 12, 28, 15)]
    await AcoesPainel(repo, at).recomecar(conversa["id"])
    assert (await repo.lead(lead["id"]))["status"] == "respondeu"
    assert await repo.horarios_ocupados(_em(22, 18)) == []
