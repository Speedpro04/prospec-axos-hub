"""Agenda do Marcos: das 8h às 18h em dia útil, sem dois contatos no mesmo horário (Marcos, 22/12/2026)."""

import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.agente import convite
from app.agente.calendario import agenda_para_o_prompt, hora_citada, ler_inicio, recusa, sugestoes
from app.agente.ferramentas import Contexto, EntradaInvalida, executar
from app.agente.prompt import bloco_variavel
from app.servicos.simulacao import simular
from tests.conftest import MARCOS, TESTE
from app.servicos.painel import AcoesPainel
from app.whatsapp.base import MensagemRecebida
from tests.fakes import ferramenta, resposta, texto

TERCA = datetime(2026, 12, 22, 10, 40, tzinfo=ZoneInfo("America/Sao_Paulo"))


def _dia(dia, hora, minuto=0):
    return datetime(2026, 12, dia, hora, minuto)


def _pedido(inicio):
    return {"inicio": inicio, "canal": "ligacao", "observacao": ""}


async def _ctx(repo, camp, telefone, **extra):
    lead = repo.novo_lead(camp["id"], telefone, status="respondeu")
    avisos = []

    async def avisar(t, tipo="handoff"):
        avisos.append(t)

    ctx = Contexto(repo=repo, campanha=camp, lead=dict(lead), conversa=await repo.obter_ou_criar_conversa(lead["id"]),
                   avisar=avisar, momento=TERCA, **extra)
    return ctx, avisos


@pytest.mark.parametrize("inicio, motivo", [
    (_dia(28, 8), None), (_dia(28, 17, 30), None), (_dia(28, 12), None),
    (_dia(28, 7, 59), "das 8h às 18h"), (_dia(28, 17, 45), "das 8h às 18h"), (_dia(28, 18), "das 8h às 18h"),
    (_dia(22, 16), "a partir de amanhã"), (_dia(21, 10), "a partir de amanhã"),
    (_dia(24, 10), "não é dia de conversa"), (_dia(26, 10), "não é dia de conversa"),
    (_dia(28, 15), "ocupado"), (_dia(28, 15, 15), "ocupado"), (_dia(28, 14, 45), "ocupado"),
    (_dia(28, 14, 30), None), (_dia(28, 15, 30), None),
])
def test_faixa_dia_util_e_ocupado(inicio, motivo):
    r = recusa(inicio, TERCA, [_dia(28, 15)])
    assert r is None if motivo is None else motivo in r


def test_sugestoes_desviam_do_ocupado():
    assert sugestoes(TERCA) == [_dia(23, 10), _dia(28, 15)]
    assert sugestoes(TERCA, [_dia(23, 10), _dia(28, 15)]) == [_dia(23, 9, 30), _dia(28, 14, 30)]
    cheio = [_dia(23, h, m) for h in range(8, 18) for m in (0, 30)]
    assert sugestoes(TERCA, cheio) == [_dia(28, 10), _dia(29, 15)]  # dia cheio fica de fora
    assert convite.horarios(TERCA, [_dia(23, 10)]) == "amanhã às 9h30 ou segunda às 15h"


def test_prompt_leva_a_faixa_e_os_ocupados():
    t = bloco_variavel({}, TERCA, ocupados=[_dia(28, 15)])
    assert "Horários para a conversa: das 8h às 18h (a conversa começa no máximo às 17h30)" in t
    assert "Já ocupados, meia hora cada: segunda-feira 28/12 às 15h" in t
    assert "ocupados" not in agenda_para_o_prompt(TERCA)


def test_ler_inicio():
    assert ler_inicio("2026-12-28T15:00") == ler_inicio("2026-12-28T15:00:00-03:00") == _dia(28, 15)
    assert ler_inicio("quinta 15h") is None and ler_inicio("2026-12-28") is None and ler_inicio(None) is None


async def test_dois_contatos_nao_ficam_no_mesmo_horario_nem_ao_mesmo_tempo(montar):
    repo, _, _, _, camp = montar()
    outra = repo.nova_campanha(produto="axos_relatorios", instancia_evolution="axos")
    (a, avisos_a), (b, avisos_b) = await _ctx(repo, camp, TESTE), await _ctx(repo, outra, "+5511911112222")
    saidas = await asyncio.gather(*(executar("agendar_call", _pedido("2026-12-28T15:00"), c) for c in (a, b)))
    assert saidas[0].startswith("Conversa registrada para segunda-feira, 28/12/2026, às 15h")
    assert saidas[1].startswith("NADA foi marcado") and "às 14h30" in saidas[1]
    assert len(avisos_a) == 1 and avisos_b == [] and b.acoes == [] and b.lead["status"] == "respondeu"
    assert [e["dados"]["inicio"] for e in repo.eventos if e["tipo"] == "agendou"] == ["2026-12-28T15:00"]


async def test_remarcar_libera_o_antigo_e_quem_desiste_tambem(montar):
    repo, _, _, _, camp = montar()
    ctx, _ = await _ctx(repo, camp, TESTE)
    await executar("agendar_call", _pedido("2026-12-28T15:00"), ctx)
    assert (await executar("agendar_call", _pedido("2026-12-28T15:15"), ctx)).startswith("Conversa registrada")
    assert await repo.horarios_ocupados(TERCA) == [_dia(28, 15, 15)]
    assert await repo.horarios_ocupados(TERCA, ctx.lead["id"]) == []
    await repo.atualizar_lead(ctx.lead["id"], status="perdido")
    assert await repo.horarios_ocupados(TERCA) == []


async def test_horario_mal_escrito_volta_como_erro(montar):
    repo, _, _, _, camp = montar()
    ctx, _ = await _ctx(repo, camp, TESTE)
    with pytest.raises(EntradaInvalida, match="AAAA-MM-DD"):
        await executar("agendar_call", _pedido("segunda 15h"), ctx)
    assert ctx.acoes == []


async def test_simulador_ve_a_agenda_real_e_nao_grava(montar):
    repo, evo, claude, at, camp = montar(resposta(ferramenta("agendar_call", _pedido("2026-12-28T15:00"))),
                                         resposta(texto("Nesse horário não consigo. Pode ser às 14h30?")))
    ctx, _ = await _ctx(repo, camp, TESTE)
    await executar("agendar_call", _pedido("2026-12-28T15:00"), ctx)
    antes = len(repo.eventos)
    r = await simular(repo, at.agente, "m", camp, {}, [{"autor": "lead", "texto": "Segunda às 15h, por ligação"}], TERCA)
    assert r["acoes"] == [] and len(repo.eventos) == antes
    assert "NADA foi marcado" in claude.chamadas[1]["messages"][-1]["content"][0]["content"]
    assert not [m for m in evo.enviadas if m["telefone"] == MARCOS]


async def test_resposta_vazia_leva_o_rascunho_e_a_recusa_para_a_reescrita(montar):
    repo, _, claude, at, camp = montar(
        resposta(texto("Deixa eu ver a agenda."), ferramenta("agendar_call", _pedido("2026-12-28T19:00"))),
        resposta(texto("")), resposta(texto("Às 19h não consigo. Pode ser às 15h?")))
    r = await simular(repo, at.agente, "m", camp, {}, [{"autor": "lead", "texto": "Segunda às 19h"}], TERCA)
    assert r["texto"] == "Às 19h não consigo. Pode ser às 15h?"
    pedido = " ".join(b["text"] for b in claude.chamadas[2]["system"])
    assert "NADA foi marcado" in pedido and "Deixa eu ver a agenda." in pedido and "NÃO foi enviado" in pedido


@pytest.mark.parametrize("fala, citada", [
    ("Pode ser às 15h", True), ("15:00 tá bom", True), ("3 da tarde", True), ("segunda as 15", True),
    ("São 15 minutos, por vídeo", False), ("Fica para 15/01", False), ("Temos 15 barcos", False), ("Quero ver sim", False),
])
def test_hora_citada(fala, citada):
    assert hora_citada(_dia(28, 15), [fala]) is citada


async def test_nao_marca_enquanto_so_oferece(montar):
    pedido = ferramenta("agendar_call", _pedido("2026-12-23T10:00"))
    oferta = "Em 15 minutos eu te mostro. Quarta às 10h ou segunda às 15h?"
    repo, _, _, at, camp = montar(resposta(pedido), resposta(texto(oferta)), resposta(pedido), resposta(texto("Combinado!")))
    falas = [{"autor": "lead", "texto": "Como faço para ver?"}]
    assert (await simular(repo, at.agente, "m", camp, {}, falas, TERCA))["acoes"] == []
    falas += [{"autor": "ia", "texto": oferta}, {"autor": "lead", "texto": "A primeira"}]
    r = await simular(repo, at.agente, "m", camp, {}, falas, TERCA)
    assert [a["entrada"]["quando"] for a in r["acoes"]] == ["quarta-feira, 23/12/2026, às 10h"]


async def test_marcado_uma_vez_avisa_uma_vez_e_encerra(montar, monkeypatch):
    """Caso real de 22/12/2026: 4 registros e 4 avisos da mesma ligação."""
    monkeypatch.setattr("app.servicos.atendimento.agora", lambda _f: TERCA)
    marcar = resposta(ferramenta("agendar_call", {**_pedido("2026-12-28T15:00"), "observacao": "Perguntou o valor."}))
    outra = resposta(ferramenta("agendar_call", _pedido("2026-12-29T11:00")))
    ok = lambda: resposta(texto("Combinado. Até lá!"))
    repo, evo, claude, at, camp = montar(marcar, ok(), marcar, ok(), outra, ok(), marcar, ok())
    lead = repo.novo_lead(camp["id"], TESTE, nome="Jair", status="respondeu")

    async def fala(t, id_):
        await at.receber(MensagemRecebida(telefone=TESTE, texto=t, evolution_id=id_, de_mim=False, instancia="teste"))
        await at.aguardar_pendentes()
        return [m["texto"] for m in evo.enviadas if m["telefone"] == MARCOS]

    aviso = f"Call agendada: Jair {TESTE}. Segunda-feira, 28/12/2026, às 15h, por ligação."
    assert await fala("Segunda 15h, ligação", "E1") == [aviso]
    assert await fala("Está confirmado pra segunda 15:00", "E2") == [aviso]  # tentou marcar de novo: nada sai
    assert "encerrada, conversa já marcada" in claude.chamadas[2]["system"][1]["text"]
    assert "já está marcada" in claude.chamadas[3]["messages"][-1]["content"][0]["content"]
    assert len([e for e in repo.eventos if e["tipo"] == "agendou"]) == 1

    avisos = await fala("Pode mudar para terça às 11h?", "E3")
    assert len(avisos) == 2 and avisos[1].startswith("Call remarcada: Jair") and "29/12/2026, às 11h" in avisos[1]

    # recomeçada no painel: começa do zero, sem a fase encerrada, e marca de novo
    await AcoesPainel(repo, at).recomecar((await repo.obter_ou_criar_conversa(lead["id"]))["id"])
    assert len(await fala("Segunda 15h, ligação", "E4")) == 3
    assert "encerrada, conversa já marcada" not in claude.chamadas[6]["system"][1]["text"]


async def test_registro_antigo_sem_inicio_tambem_nao_repete(montar):
    repo, _, _, _, camp = montar()
    ctx, avisos = await _ctx(repo, camp, TESTE, agendado={
        "quando": "Segunda-feira, 28/12/2026, às 15h (horário de Brasília)", "canal": "ligacao"})
    assert "já está marcada" in await executar("agendar_call", _pedido("2026-12-28T15:00"), ctx)
    assert avisos == [] and ctx.acoes == []


async def test_oferta_de_horario_diz_o_que_a_ligacao_mostra(montar):
    """Marcos, 24/12/2026: o Paulo marcou sem saber do que se tratava. A frase sai mesmo que o modelo a esqueça."""
    oferta = "Ótimo, Paulo! Prefere segunda, 28/12, às 10h, ou terça, 29/12, às 15h?"
    repo, _, claude, at, _ = montar(*(resposta(texto(oferta)) for _ in range(3)))
    axos = repo.nova_campanha(produto="axos_relatorios", instancia_evolution="axos")
    falas = [{"autor": "ia", "texto": "Sim, sou uma IA e estou fazendo os primeiros contatos. Se quiser, marco uma ligação "
                                      "de 15 minutos com o Marcos. Qual dia fica melhor para você?"},
             {"autor": "lead", "texto": "Sim esta"}]
    r = await simular(repo, at.agente, "m", axos, {}, falas, TERCA)
    assert r["texto"] == ("Ótimo, Paulo! Nela o Marcos te mostra como o laudo sai pronto ainda no campo. "
                          "Prefere segunda, 28/12, às 10h, ou terça, 29/12, às 15h?")
    # quem já ouviu a frase não ouve de novo
    falas += [{"autor": "ia", "texto": r["texto"]}, {"autor": "lead", "texto": "Tem outro dia?"}]
    assert (await simular(repo, at.agente, "m", axos, {}, falas, TERCA))["texto"] == oferta
    atlas = repo.nova_campanha(produto="programa_atlas", instancia_evolution="atlas2")  # sem texto aprovado
    assert (await simular(repo, at.agente, "m", atlas, {}, falas[:2], TERCA))["texto"] == oferta
    assert len(claude.chamadas) == 3
