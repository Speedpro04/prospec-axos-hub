"""Estado compartilhado (app/estado.py): as mesmas regras na memória e no Redis.

Os testes com Redis usam o servidor local (REDIS_URL_TESTE, padrão redis://localhost:6379/15),
com um prefixo só deles, e apagam só as próprias chaves. Sem Redis local, eles são pulados.
"""

import asyncio
import os
import time
import uuid

import pytest

from app.agente.nucleo import Agente
from app.estado import EstadoMemoria, EstadoRedis, Lider
from app.servicos.atendimento import AGENDA, Atendimento
from app.whatsapp.base import MensagemRecebida, ProviderProtegido
from tests.conftest import MARCOS, TESTE
from tests.fakes import ClaudeFalso, EvolutionFalsa, resposta, texto

URL_TESTE = os.environ.get("REDIS_URL_TESTE", "redis://localhost:6379/15")


async def _redis_ou_pular() -> EstadoRedis:
    estado = EstadoRedis(URL_TESTE, prefixo=f"prospector-teste:{uuid.uuid4().hex[:8]}:")
    try:
        await asyncio.wait_for(estado.ping(), 3)
    except Exception:  # noqa: BLE001
        await estado.fechar()
        pytest.skip("Redis local não está rodando")
    return estado


@pytest.fixture(params=["memoria", "redis"])
async def estado(request):
    if request.param == "memoria":
        yield EstadoMemoria()
        return
    e = await _redis_ou_pular()
    yield e
    chaves = [k async for k in e._r.scan_iter(match=e._p + "*")]
    if chaves:
        await e._r.delete(*chaves)
    await e.fechar()


async def test_trava_tem_um_dono_so_e_vence(estado):
    dono = await estado.travar("t", 0.3)
    assert dono and await estado.travar("t", 0.3) is None
    assert not await estado.renovar("t", "outro", 0.3)
    assert await estado.renovar("t", dono, 0.3)
    await estado.soltar("t", "outro")  # quem não é dono não solta
    assert await estado.travar("t", 0.3) is None
    await estado.soltar("t", dono)
    segundo = await estado.travar("t", 0.2)
    assert segundo and segundo != dono
    await asyncio.sleep(0.35)
    assert await estado.travar("t", 0.2)  # venceu sozinha


async def test_agenda_junta_e_so_conclui_quem_nao_foi_reagendado(estado):
    agora = time.time()
    await estado.agendar("a", "c1", agora - 1)
    await estado.agendar("a", "c2", agora + 60)
    assert await estado.vencidos("a", agora) == ["c1"]
    assert await estado.proximo_horario("a") == pytest.approx(agora - 1, abs=0.01)
    await estado.agendar("a", "c1", agora + 30)  # mensagem nova empurra o horário
    assert await estado.vencidos("a", agora) == []
    assert not await estado.concluir("a", "c1", agora)  # reagendado depois de "agora": fica
    assert await estado.concluir("a", "c1", agora + 31)
    await estado.desagendar("a", "c2")
    assert await estado.proximo_horario("a") is None


async def test_valores_com_validade(estado):
    await estado.guardar("v", "1", 0.2)
    await estado.guardar("fixo", "x")
    assert await estado.ler("v") == "1" and await estado.ler("fixo") == "x"
    await asyncio.sleep(0.3)
    assert await estado.ler("v") is None and await estado.ler("nada") is None


async def test_lider_um_so_e_outro_assume_quando_solta(estado):
    a, b = Lider(estado, validade_seg=5), Lider(estado, validade_seg=5)
    assert await a.tentar() and not await b.tentar()
    assert await a.tentar()  # renova
    await a.soltar()
    assert await b.tentar() and not await a.tentar()
    await b.soltar()


# --- duas cópias do backend dividindo o mesmo estado ---------------------------------
def _copia(repo, estado, claude, evo):
    whatsapp = ProviderProtegido(evo, True, {TESTE, MARCOS}, estado=estado)
    return Atendimento(repo=repo, whatsapp=whatsapp, agente=Agente(claude, "claude-haiku-5-5", "low", 4),
                       fuso="America/Sao_Paulo", numero_aviso=MARCOS, espera_seg=0.05, estado=estado)


def _recebida(t, id_, de_mim=False):
    return MensagemRecebida(telefone=TESTE, texto=t, evolution_id=id_, de_mim=de_mim, instancia="teste")


async def test_duas_copias_respondem_uma_vez_so(estado):
    from app.repo import RepoMemoria

    repo, evo = RepoMemoria(), EvolutionFalsa()
    claude = ClaudeFalso(resposta(texto("Você já conhece o Programa Atlas?")))
    camp = repo.nova_campanha(roteiro="Qualificar marinas.")
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    a, b = _copia(repo, estado, claude, evo), _copia(repo, estado, claude, evo)

    assert await a.receber(_recebida("Oi", "E1")) == "agendado"
    await asyncio.sleep(0.1)
    await asyncio.gather(a._passada(), b._passada())  # as duas veem a conversa vencida ao mesmo tempo
    await asyncio.gather(a.aguardar_pendentes(), b.aguardar_pendentes())

    assert len(claude.chamadas) == 1
    assert [m["texto"] for m in evo.enviadas] == ["Você já conhece o Programa Atlas?"]
    assert await estado.proximo_horario(AGENDA) is None


async def test_reiniciar_no_meio_da_espera_nao_perde_a_resposta(estado):
    from app.repo import RepoMemoria

    repo, evo = RepoMemoria(), EvolutionFalsa()
    claude = ClaudeFalso(resposta(texto("Você já conhece o Programa Atlas?")))
    camp = repo.nova_campanha(roteiro="Qualificar marinas.")
    repo.novo_lead(camp["id"], TESTE, status="abordado")

    antiga = _copia(repo, estado, claude, evo)
    await antiga.receber(_recebida("Oi", "E1"))
    del antiga  # o backend reiniciou antes dos 8 s

    nova = _copia(repo, estado, claude, evo)
    await nova.aguardar_pendentes()
    assert [m["texto"] for m in evo.enviadas] == ["Você já conhece o Programa Atlas?"]


async def test_eco_reconhecido_por_outra_copia(estado):
    evo = EvolutionFalsa()
    envia = ProviderProtegido(evo, True, {TESTE}, estado=estado)
    recebe = ProviderProtegido(evo, True, {TESTE}, estado=estado)
    msg_id = await envia.enviar_texto("teste", TESTE, "Oi, tudo bem?")
    assert await recebe.eh_eco(_recebida("Oi, tudo bem?", "QUALQUER", de_mim=True))
    assert await recebe.eh_eco(_recebida("texto diferente", msg_id, de_mim=True))
    assert not await recebe.eh_eco(_recebida("Sou o Marcos pelo celular", "E9", de_mim=True))
