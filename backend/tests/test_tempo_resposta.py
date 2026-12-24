"""Resposta em cerca de 7 segundos (Marcos, 24/12/2026): leituras juntas, espera curta e quem escreve em pedaços."""

import asyncio
import time

import pytest

from app.servicos import atendimento
from tests.conftest import TESTE
from tests.fakes import ferramenta, resposta, texto
from tests.test_fluxo import recebida


def _escreve_durante_a_ia(at, claude, *mensagens):
    """A cada chamada ao modelo, o contato manda a próxima mensagem antes de a IA terminar."""
    original, fila = claude.create, list(mensagens)

    async def create(**kwargs):
        if fila:
            await at.receber(fila.pop(0))
        return await original(**kwargs)

    claude.create = create


def _para_lead(evo):
    return [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE]


async def test_quem_escreve_em_pedacos_recebe_uma_resposta_so(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Primeira.")), resposta(texto("Com tudo junto.")))
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    _escreve_durante_a_ia(at, claude, recebida("fazemos ultrassom", "E2"))
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    assert _para_lead(evo) == ["Com tudo junto."]
    assert "fazemos ultrassom" in str(claude.chamadas[1]["messages"])
    assert all(m["processada"] for m in repo.mensagens if m["direcao"] == "entrada")
    assert len(repo.usos) == 2  # a resposta descartada também entra na conta


async def test_quem_nao_para_de_escrever_nao_fica_sem_resposta(montar):
    respostas = [resposta(texto(f"Resposta {i}.")) for i in range(1, 5)]
    repo, evo, claude, at, camp = montar(*respostas)
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    _escreve_durante_a_ia(at, claude, *[recebida(f"mais {i}", f"E{i}") for i in range(2, 5)])
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    assert _para_lead(evo) == ["Resposta 3.", "Resposta 4."]  # duas refeitas no máximo; a última mensagem tem a dela


async def test_com_ferramenta_usada_a_resposta_nao_e_descartada(montar):
    repo, evo, claude, at, camp = montar(
        resposta(ferramenta("registrar_qualificacao", {"resumo": "Marina com 40 barcos"})),
        resposta(texto("Anotado!")), resposta(texto("E sobre o resto, sim.")))
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    _escreve_durante_a_ia(at, claude, recebida("e tem iate", "E2"))
    await at.receber(recebida("Temos 40 barcos", "E1"))
    await at.aguardar_pendentes()
    assert _para_lead(evo) == ["Anotado!", "E sobre o resto, sim."]


async def test_a_espera_conta_da_chegada_da_mensagem(montar):
    repo, evo, claude, at, camp = montar()
    at.espera_seg = 1.5
    chegou = time.time() - 1.0  # o banco levou 1 s para gravar
    await at.agendar("c1", chegou)
    assert abs(await at.estado.proximo_horario(atendimento.AGENDA) - (chegou + 1.5)) < 0.01
    await at.agendar("c1", time.time() - 60)  # nunca no passado
    assert await at.estado.proximo_horario(atendimento.AGENDA) > time.time() - 1


async def test_tracinhos_azuis_lentos_nao_atrasam_a_resposta(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Oi!")))
    repo.novo_lead(camp["id"], TESTE, status="abordado")

    async def lenta(*_):
        await asyncio.sleep(5)

    evo.marcar_lidas = lenta
    inicio = time.monotonic()
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    assert _para_lead(evo) == ["Oi!"] and time.monotonic() - inicio < 2
    for tarefa in list(at._presencas):
        tarefa.cancel()


async def test_digitando_se_repete_enquanto_a_ia_escreve_e_para_depois(montar, monkeypatch):
    monkeypatch.setattr(atendimento, "DIGITANDO_PEDIDO_MS", 50)
    repo, evo, claude, at, camp = montar()
    pronto = at._ler_e_digitar("inst", TESTE, ["E1"])
    await asyncio.sleep(0.3)
    pronto.set()
    await asyncio.gather(*at._presencas)
    pedidos = len(evo.presencas)
    assert 2 <= pedidos <= atendimento.DIGITANDO_MAX_PEDIDOS
    await asyncio.sleep(0.15)
    assert len(evo.presencas) == pedidos


@pytest.mark.digitando_real
async def test_nenhuma_resposta_sai_de_bate_pronto(montar):
    # Marcos, 24/12/2026: "não podemos ser de bate pronto", "4 é perfeito". A IA falsa responde na hora; a mensagem, não.
    repo, evo, claude, at, camp = montar(resposta(texto("Oi!")))
    at.espera_seg = 1.5
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    inicio = time.monotonic()
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    assert _para_lead(evo) == ["Oi!"] and 3.95 <= time.monotonic() - inicio < 6
    for tarefa in list(at._presencas):
        tarefa.cancel()
