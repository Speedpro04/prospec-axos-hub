"""Fluxo completo com Claude e Evolution falsos: abordagem, resposta, ferramentas, handoff e opt-out."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.servicos.envio import Envio
from app.whatsapp.base import MensagemRecebida
from tests.conftest import MARCOS, TESTE
from tests.fakes import ferramenta, resposta, texto

SP = ZoneInfo("America/Sao_Paulo")
QUARTA_10H = datetime(2026, 12, 16, 10, 0, tzinfo=SP)


def recebida(t, id_, de_mim=False, tel=TESTE):
    return MensagemRecebida(telefone=tel, texto=t, evolution_id=id_, de_mim=de_mim, instancia="teste")


async def test_resposta_com_agendamento_avisa_marcos(montar):
    repo, evo, claude, at, camp = montar(
        resposta(ferramenta("agendar_call", {"quando": "quinta 15h", "canal": "video", "observacao": ""})),
        resposta(texto("Combinado, quinta às 15h por vídeo. O Marcos te manda o link.")),
    )
    lead = repo.novo_lead(camp["id"], TESTE, nome="Carlos", status="abordado")

    assert await at.receber(recebida("Pode ser quinta 15h", "E1")) == "agendado"
    await at.aguardar_pendentes()

    assert repo.leads[lead["id"]]["status"] == "agendado"
    para_lead = [m for m in evo.enviadas if m["telefone"] == TESTE]
    para_marcos = [m for m in evo.enviadas if m["telefone"] == MARCOS]
    assert para_lead[0]["texto"].startswith("Combinado")
    assert "Call agendada" in para_marcos[0]["texto"]
    assert any(e["tipo"] == "agendou" for e in repo.eventos)
    assert len(repo.usos) == 1 and repo.usos[0]["custo_usd"] > 0

    # requisição segue as regras do Haiku 5.5
    req = claude.chamadas[0]
    assert req["model"] == "claude-haiku-5-5"
    assert req["output_config"] == {"effort": "low"}
    assert not {"temperature", "top_p", "top_k", "tool_choice", "thinking"} & set(req)
    assert req["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in req["system"][1]
    assert all(f["strict"] for f in req["tools"])
    # 2ª chamada devolve o conteúdo do assistente inteiro e o tool_result
    segunda = claude.chamadas[1]["messages"]
    assert segunda[-1]["content"][0]["type"] == "tool_result"


async def test_mensagens_seguidas_viram_uma_resposta(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Recebem barcos acima de 45 pés?")))
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Oi", "E1"))
    await at.receber(recebida("quem fala?", "E2"))
    await at.aguardar_pendentes()
    assert len(claude.chamadas) == 1
    assert claude.chamadas[0]["messages"][-1]["content"] == "Oi\nquem fala?"


async def test_webhook_repetido_nao_duplica(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Oi!")))
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Oi", "E1"))
    assert await at.receber(recebida("Oi", "E1")) == "duplicada"
    await at.aguardar_pendentes()
    assert len([m for m in repo.mensagens if m["direcao"] == "entrada"]) == 1


async def test_marcos_pelo_celular_assume_e_ia_para(montar):
    repo, evo, claude, at, camp = montar()  # nenhuma chamada ao modelo é esperada
    lead = repo.novo_lead(camp["id"], TESTE, status="respondeu")
    assert await at.receber(recebida("Oi, aqui é o Marcos", "M1", de_mim=True)) == "humano_assumiu"
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    assert conversa["modo"] == "humano"
    assert await at.receber(recebida("Legal", "E2")) == "modo_humano"
    await at.aguardar_pendentes()
    assert claude.chamadas == [] and evo.enviadas == []


async def test_eco_do_sistema_nao_vira_humano(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Vocês recebem barcos grandes?")))
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    enviada = evo.enviadas[0]
    assert await at.receber(recebida(enviada["texto"], enviada["id"], de_mim=True)) == "eco"
    assert (await repo.obter_ou_criar_conversa(lead["id"]))["modo"] == "ia"


async def test_optout_por_palavra_sem_chamar_modelo(montar):
    repo, evo, claude, at, camp = montar()
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    assert await at.receber(recebida("PARAR", "E1")) == "optout"
    assert repo.leads[lead["id"]]["status"] == "optout"
    assert TESTE in repo.optouts
    assert "não vou mais te enviar" in evo.enviadas[0]["texto"]
    assert await at.receber(recebida("oi de novo", "E2")) == "sem_ia"
    assert claude.chamadas == []


async def test_recusa_nao_envia_e_passa_para_humano(montar):
    repo, evo, claude, at, camp = montar(resposta(texto(""), stop_reason="refusal"))
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("mensagem qualquer", "E1"))
    await at.aguardar_pendentes()
    assert [m for m in evo.enviadas if m["telefone"] == TESTE] == []
    assert (await repo.obter_ou_criar_conversa(lead["id"]))["modo"] == "humano"
    assert any("A IA parou" in m["texto"] for m in evo.enviadas if m["telefone"] == MARCOS)


async def test_ferramenta_com_entrada_invalida_devolve_erro(montar):
    repo, evo, claude, at, camp = montar(
        resposta(ferramenta("registrar_qualificacao", {"respostas": [], "score": 900, "resumo": "x"})),
        resposta(texto("Quantos barcos vocês recebem?")),
    )
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Temos alguns", "E1"))
    await at.aguardar_pendentes()
    resultado = claude.chamadas[1]["messages"][-1]["content"][0]
    assert resultado["is_error"] is True


async def test_modo_teste_bloqueia_numero_fora_da_lista(montar):
    outro = "+5521977776666"
    repo, evo, claude, at, camp = montar(resposta(texto("Oi!")))
    repo.novo_lead(camp["id"], outro, status="abordado")
    await at.receber(recebida("Oi", "E1", tel=outro))
    await at.aguardar_pendentes()
    assert [m for m in evo.enviadas if m["telefone"] == outro] == []
    assert any(e["tipo"] == "envio_bloqueado_modo_teste" for e in repo.eventos)


async def test_worker_aborda_respeita_janela_limite_e_intervalo(montar):
    repo, evo, claude, at, camp = montar(
        resposta(texto("Oi, Carlos, tudo bem? Vocês recebem barcos acima de 45 pés?")),
    )
    repo.campanhas[camp["id"]]["limite_diario"] = 1
    lead = repo.novo_lead(camp["id"], TESTE, nome="Carlos", status="na_fila")
    repo.novo_lead(camp["id"], "+5521977776666", status="na_fila")  # fora da lista de teste
    envio = Envio(repo, at, at.agente, "America/Sao_Paulo")

    sabado = datetime(2026, 12, 19, 10, 0, tzinfo=SP)
    assert (await envio.rodada(sabado))[0].endswith("fora da janela")

    feito = await envio.rodada(QUARTA_10H)
    assert "abordou" in feito[0]
    assert repo.leads[lead["id"]]["status"] == "abordado"
    assert evo.enviadas[0]["telefone"] == TESTE
    assert claude.chamadas[0].get("tools") is None

    assert (await envio.rodada(QUARTA_10H + timedelta(seconds=30)))[0].endswith("aguardando intervalo")
    assert (await envio.rodada(QUARTA_10H + timedelta(minutes=9)))[0].endswith("limite diário atingido")


async def test_worker_followup_depois_de_dois_dias(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Conseguiu ver minha mensagem?")))
    abordado = (QUARTA_10H - timedelta(days=3)).astimezone(timezone.utc)
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado", abordado_em=abordado)
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await repo.inserir_mensagem(conversa["id"], "saida", "ia", "Oi, tudo bem?")
    await repo.atualizar_conversa(conversa["id"], ultima_saida_em=abordado)
    envio = Envio(repo, at, at.agente, "America/Sao_Paulo")

    feito = await envio.rodada(QUARTA_10H)
    assert "follow-up enviado" in feito[0]
    assert repo.conversas[conversa["id"]]["followups_enviados"] == 1


async def test_mensagem_no_numero_de_outro_produto_nao_aciona_ia(montar):
    repo, evo, claude, at, camp = montar()  # nenhuma chamada ao modelo é esperada
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    msg = MensagemRecebida(telefone=TESTE, texto="Quanto custa o Axos Relatórios?", evolution_id="E9",
                           de_mim=False, instancia="axos")

    assert await at.receber(msg) == "instancia_divergente"
    await at.aguardar_pendentes()

    assert claude.chamadas == []
    assert not [m for m in evo.enviadas if m["telefone"] == TESTE]
    aviso = [m for m in evo.enviadas if m["telefone"] == MARCOS]
    assert aviso and aviso[0]["instancia"] == "teste" and "não é o da campanha" in aviso[0]["texto"]
    assert any(e["tipo"] == "instancia_divergente" and e["lead_id"] == lead["id"] for e in repo.eventos)


async def test_guardrail_pede_reescrita_e_envia_a_versao_corrigida(montar):
    repo, evo, claude, at, camp = montar(
        resposta(texto("Custa R$ 897 por mês.")),
        resposta(texto("É uma mensalidade fixa. Te mostro na conversa de 15 minutos?")),
    )
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Quanto custa?", "E1"))
    await at.aguardar_pendentes()
    para_lead = [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE]
    assert para_lead == ["É uma mensalidade fixa. Te mostro na conversa de 15 minutos?"]
    pedido = claude.chamadas[1]["messages"][-1]["content"]
    assert "Instrução interna" in pedido and "preço" in pedido
    assert "tools" not in claude.chamadas[1]


async def test_guardrail_barra_de_vez_e_passa_para_o_marcos(montar):
    repo, evo, claude, at, camp = montar(
        resposta(texto("A gente usa o Claude da Anthropic.")),
        resposta(texto("Usamos a Evolution API.")),
    )
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Que sistema vocês usam?", "E1"))
    await at.aguardar_pendentes()
    assert [m for m in evo.enviadas if m["telefone"] == TESTE] == []
    assert (await repo.obter_ou_criar_conversa(lead["id"]))["modo"] == "humano"
    assert any("guardrail" in m["texto"] for m in evo.enviadas if m["telefone"] == MARCOS)
