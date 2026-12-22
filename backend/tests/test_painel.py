"""Tela de Conversas: assumir, devolver, pausar, responder como o Marcos e mudar o lead."""

import pytest

from app.funil import etapa
from app.servicos.painel import AcaoNegada, AcoesPainel, NaoEncontrado
from app.whatsapp.base import MensagemRecebida
from tests.conftest import TESTE
from tests.fakes import resposta, texto


def recebida(t, id_, tel=TESTE):
    return MensagemRecebida(telefone=tel, texto=t, evolution_id=id_, de_mim=False, instancia="teste")


def preparar(montar, *respostas, status="abordado", telefone=TESTE, modo="ia"):
    repo, evo, claude, at, camp = montar(*respostas)
    lead = repo.novo_lead(camp["id"], telefone, nome="Carlos", status=status)
    painel = AcoesPainel(repo, at)
    return repo, evo, claude, at, lead, painel


def tipos(repo, tipo):
    return [e for e in repo.eventos if e["tipo"] == tipo]


def test_etapas_do_funil():
    assert [etapa(s) for s in ("na_fila", "abordado", "sem_resposta")] == ["topo"] * 3
    assert etapa("respondeu") == "meio"
    assert etapa("qualificado") == etapa("agendado") == "final"
    assert etapa("optout") == etapa("perdido") == "encerrada"


async def test_respondeu_registra_entrada_no_meio_do_funil(montar):
    repo, evo, claude, at, lead, _ = preparar(montar, resposta(texto("Que bom! Você já conhece o Programa Atlas?")))
    await at.receber(recebida("Oi, quem fala?", "E1"))
    await at.aguardar_pendentes()
    [ev] = tipos(repo, "etapa")
    assert ev["dados"] == {"de": "topo", "para": "meio", "status_de": "abordado", "status_para": "respondeu"}


async def test_assumir_cancela_a_resposta_da_ia(montar):
    repo, evo, claude, at, lead, painel = preparar(montar)  # sem respostas: chamar o modelo falharia
    at.espera_seg = 0.2
    await at.receber(recebida("Quanto custa?", "E1"))
    conversa = await repo.obter_ou_criar_conversa(lead["id"])

    await painel.assumir(conversa["id"])
    await at.aguardar_pendentes()

    assert repo.conversas[conversa["id"]]["modo"] == "humano"
    assert claude.chamadas == []
    assert tipos(repo, "handoff")[-1]["dados"]["motivo"] == "Marcos assumiu pelo painel"


async def test_devolver_responde_o_que_ficou_pendente(montar):
    repo, evo, claude, at, lead, painel = preparar(montar, resposta(texto("O Marcos explica na call. Pode quinta?")))
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await repo.atualizar_conversa(conversa["id"], modo="humano", respostas_ia=20)
    await at.receber(recebida("E aí?", "E1"))  # chega com o Marcos: a IA não responde
    assert claude.chamadas == []

    await painel.devolver(conversa["id"])
    await at.aguardar_pendentes()

    assert repo.conversas[conversa["id"]]["modo"] == "ia"
    assert len(claude.chamadas) == 1
    assert evo.enviadas[-1]["texto"].startswith("O Marcos explica")
    assert repo.conversas[conversa["id"]]["respostas_ia"] == 1  # limite recomeçou do zero
    assert tipos(repo, "devolvida_ia")


async def test_devolver_negado_para_optout(montar):
    repo, evo, claude, at, lead, painel = preparar(montar, status="optout")
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await repo.atualizar_conversa(conversa["id"], modo="humano")
    with pytest.raises(AcaoNegada):
        await painel.devolver(conversa["id"])


async def test_pausar(montar):
    repo, evo, claude, at, lead, painel = preparar(montar)
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await painel.pausar(conversa["id"])
    assert repo.conversas[conversa["id"]]["modo"] == "pausada"
    assert await at.receber(recebida("Oi", "E1")) == "modo_pausada"


async def test_responder_exige_assumir_antes(montar):
    repo, evo, claude, at, lead, painel = preparar(montar)
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    with pytest.raises(AcaoNegada, match="Assuma"):
        await painel.responder(conversa["id"], "Oi, aqui é o Marcos")
    assert evo.enviadas == []


async def test_responder_como_marcos_envia_e_grava(montar):
    repo, evo, claude, at, lead, painel = preparar(montar)
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await painel.assumir(conversa["id"])

    await painel.responder(conversa["id"], "  Oi Carlos, aqui é o Marcos.  ")

    assert evo.enviadas[-1] == {"instancia": "teste", "telefone": TESTE, "texto": "Oi Carlos, aqui é o Marcos.",
                                "id": evo.enviadas[-1]["id"]}
    gravada = repo.mensagens[-1]
    assert (gravada["autor"], gravada["direcao"], gravada["texto"]) == ("humano", "saida", "Oi Carlos, aqui é o Marcos.")
    # o eco do próprio envio não vira "Marcos respondeu pelo celular"
    eco = MensagemRecebida(telefone=TESTE, texto="Oi Carlos, aqui é o Marcos.", evolution_id=gravada["evolution_id"],
                           de_mim=True, instancia="teste")
    assert await at.receber(eco) == "eco"


async def test_responder_bloqueado_no_modo_teste(montar):
    repo, evo, claude, at, lead, painel = preparar(montar, telefone="+5521977776666")
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await painel.assumir(conversa["id"])
    with pytest.raises(AcaoNegada, match="Modo de teste"):
        await painel.responder(conversa["id"], "Oi")
    assert evo.enviadas == []


async def test_responder_negado_para_optout(montar):
    repo, evo, claude, at, lead, painel = preparar(montar, status="optout")
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await painel.assumir(conversa["id"])
    with pytest.raises(AcaoNegada, match="não receber"):
        await painel.responder(conversa["id"], "Oi")
    assert evo.enviadas == []


async def test_status_pelo_painel_conta_no_funil(montar):
    repo, evo, claude, at, lead, painel = preparar(montar, status="respondeu")
    await painel.alterar_lead(lead["id"], status="agendado", observacao="  Prefere à tarde. ")

    assert repo.leads[lead["id"]]["status"] == "agendado"
    assert repo.leads[lead["id"]]["observacao"] == "Prefere à tarde."
    assert tipos(repo, "agendou")[-1]["dados"] == {"origem": "painel", "de": "respondeu", "para": "agendado"}
    assert tipos(repo, "etapa")[-1]["dados"]["para"] == "final"


async def test_optout_pelo_painel_nao_volta(montar):
    repo, evo, claude, at, lead, painel = preparar(montar, status="respondeu")
    await painel.alterar_lead(lead["id"], status="optout")
    assert await repo.em_optout(TESTE)
    with pytest.raises(AcaoNegada, match="não pode ser desfeito"):
        await painel.alterar_lead(lead["id"], status="respondeu")
    # só a observação continua editável
    await painel.alterar_lead(lead["id"], observacao="pediu para sair")
    assert repo.leads[lead["id"]]["observacao"] == "pediu para sair"


async def test_conversa_inexistente(montar):
    repo, evo, claude, at, lead, painel = preparar(montar)
    with pytest.raises(NaoEncontrado):
        await painel.assumir("nao-existe")
