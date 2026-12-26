"""Fluxo completo com Claude e Evolution falsos: abordagem, resposta, ferramentas, handoff e opt-out."""

import pytest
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


async def test_resposta_com_agendamento_avisa_marcos(montar, monkeypatch):
    monkeypatch.setattr("app.servicos.atendimento.agora", lambda _f: QUARTA_10H)
    repo, evo, claude, at, camp = montar(
        resposta(ferramenta("agendar_call", {"inicio": "2026-12-17T15:00", "canal": "video", "observacao": ""})),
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
    repo, evo, claude, at, camp = montar(resposta(texto("Você já conhece o Programa Atlas?")))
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


async def test_transferencia_que_o_proprio_motivo_nega_nao_para_a_ia(montar):
    # Simulação de 21/12/2026: pediram o site e o modelo chamou a transferência com "Não aplicável: ... seguir".
    repo, evo, claude, at, camp = montar(
        resposta(ferramenta("transferir_para_humano", {"motivo": "Não aplicável: contato pediu o site, interesse "
                                                                 "positivo. Enviar site e seguir.", "urgencia": "normal"})),
        resposta(texto("Tem sim: https://yachtsatlas.online. Dá uma olhada no vídeo de 1 minuto e me conta o que achou?")),
    )
    lead = repo.novo_lead(camp["id"], TESTE, status="respondeu")
    await at.receber(recebida("Parece bom. Tem site?", "E1"))
    await at.aguardar_pendentes()
    assert (await repo.obter_ou_criar_conversa(lead["id"]))["modo"] == "ia"
    assert [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE] == [
        "Tem sim: https://yachtsatlas.online. Dá uma olhada no vídeo de 1 minuto e me conta o que achou?"]
    assert not [m for m in evo.enviadas if m["telefone"] == MARCOS]  # nada de aviso de conversa passada
    assert "Nada foi transferido" in str(claude.chamadas[1]["messages"][-1]["content"])


async def test_duvida_registrada_nao_transfere_a_conversa_junto(montar):
    # Simulação de 26/12/2026: o pedido de questionário de segurança registrou a dúvida e também tirou a IA da conversa.
    from app.agente.ferramentas import _TRANSFERENCIA_REAL, _motivo_limpo as limpo
    duvida = ferramenta("registrar_duvida", {"pergunta": "Pode responder um questionário de segurança?"})
    fala = "Vou confirmar isso e te retorno."
    repo, evo, claude, at, camp = montar(
        resposta(duvida),
        resposta(ferramenta("transferir_para_humano", {"motivo": "Questionário de segurança é com a equipe", "urgencia": "normal"})),
        resposta(texto(fala)),
    )
    lead = repo.novo_lead(camp["id"], TESTE, status="respondeu")
    await at.receber(recebida("Preciso que respondam um questionário de segurança", "E1"))
    await at.aguardar_pendentes()
    assert (await repo.obter_ou_criar_conversa(lead["id"]))["modo"] == "ia"
    assert [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE] == [fala]
    avisos = [m["texto"] for m in evo.enviadas if m["telefone"] == MARCOS]
    assert len(avisos) == 1 and avisos[0].startswith("Dúvida para você confirmar")
    for motivo in ["Pediu preço e quer negociar", "Contato quer falar com uma pessoa agora", "Reclamação do atendimento",
                   "Assunto jurídico", "Pronto para fechar", "Pediu atendente humano", "Quer falar com o Marcos"]:
        assert _TRANSFERENCIA_REAL.search(limpo(motivo)), motivo
    for motivo in ["Questionário de segurança é com a equipe", "Contato perguntou em que país ficam os dados",
                   "Dúvida sobre integração com o SAP"]:
        assert not _TRANSFERENCIA_REAL.search(limpo(motivo)), motivo


async def test_resposta_vazia_depois_da_ferramenta_pede_o_texto_de_novo(montar):
    # Simulação de 22/12/2026: o modelo registrou a qualificação e encerrou sem escrever; o contato ficaria sem resposta.
    quali = ferramenta("registrar_qualificacao", {"respostas": [], "score": 50, "resumo": "Paulo, 40 barcos."})
    repo, evo, claude, at, camp = montar(resposta(quali), resposta(texto("")), resposta(texto("Boa frota, Paulo!")),
                                         resposta(texto("")), resposta(texto("")))
    lead = repo.novo_lead(camp["id"], TESTE, status="respondeu")
    await at.receber(recebida("Temos umas 40 embarcações", "E1"))
    await at.aguardar_pendentes()
    assert [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE] == ["Boa frota, Paulo!"]
    assert "tools" not in claude.chamadas[2]
    # vazia duas vezes: vai para o Marcos, com aviso
    await at.receber(recebida("E aí?", "E2"))
    await at.aguardar_pendentes()
    assert (await repo.obter_ou_criar_conversa(lead["id"]))["modo"] == "humano"
    assert [m for m in evo.enviadas if m["telefone"] == MARCOS]


def test_trava_so_segura_a_transferencia_que_se_nega():
    from app.agente.ferramentas import _TRANSFERENCIA_NEGADA, _motivo_limpo as limpo
    for motivo in ["Não aplicável", "Não aplicável: contato pediu o site, o que é permitido. Mensagem segue normal.",
                   "Não aplicável; contato pediu site e está em fluxo normal. (Nota: sem transferência)",
                   "Não é o caso de transferir; apenas registrando sem ação. Ignorar.",
                   "Contato pediu site e demonstra interesse; seguir conversa normalmente.",
                   "Não usar. Apenas registro de qualificação em andamento.", "Não usar", "Não usar, placeholder.", "Não usado", "Não", "NAO_TRANSFERIR",
                   "Não — apenas conduzindo. Ignorar esta chamada.", "Não – seguir",
                   "Não tenho motivo para transferir; esta chamada não deve ser feita.",
                   "Nenhum. Mensagem de continuidade, não é caso para transferir.", "Nenhum", "N/A", ""]:
        assert _TRANSFERENCIA_NEGADA.search(limpo(motivo)), motivo
    for motivo in ["Pediu preço que o playbook não responde", "Contato quer fechar agora",
                   "A dúvida técnica não se aplica ao playbook; precisa do Marcos",
                   "Contato disse que não é necessária a reunião, quer o preço agora",
                   "Reclamação sobre cobrança", "Não quer usar o sistema sem falar com uma pessoa", "Não-conformidade no laudo, quer reclamar",
                   "Não soube responder a dúvida de integração", "Nenhuma resposta do playbook serve para a dúvida"]:
        assert not _TRANSFERENCIA_NEGADA.search(limpo(motivo)), motivo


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
    repo, evo, claude, at, camp = montar()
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
    assert claude.chamadas == [] and repo.usos == []  # a primeira mensagem é sorteada, sem custo de IA
    assert "Carlos" not in evo.enviadas[0]["texto"]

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


@pytest.mark.parametrize("instancia", ["chip-atlas", "chip-axos"])
async def test_quem_esta_fora_da_base_nao_gera_aviso_nem_tem_o_texto_guardado(montar, caplog, instancia):
    repo, evo, claude, at, camp = montar()  # nenhuma chamada ao modelo é esperada
    caplog.set_level("INFO")

    msg = recebida("assunto pessoal", "E1", tel="+5512911112222")
    msg.instancia = instancia
    assert await at.receber(msg) == "desconhecido"

    evento = next(e for e in repo.eventos if e["tipo"] == "contato_desconhecido")
    assert evento["dados"]["telefone"] == "+5512911112222"
    assert "assunto pessoal" not in str(repo.eventos) + str(repo.mensagens) + caplog.text
    assert evo.enviadas == []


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
    pedido = claude.chamadas[1]["system"][-1]["text"]
    assert "Revisão antes do envio" in pedido and "preço" in pedido and "Custa R$ 897 por mês." in pedido
    assert "tools" not in claude.chamadas[1]
    assert claude.chamadas[1]["messages"] == [{"role": "user", "content": "Quanto custa?"}]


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


@pytest.mark.digitando_real
async def test_resposta_mostra_digitando_no_numero_do_lead_antes_do_texto(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Que bom! Aqui é o Marcos, da Axos Hub. Com quem eu falo?")))
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    assert [p["tipo"] for p in evo.presencas] == ["composing"]
    assert evo.presencas[0]["telefone"] == TESTE and evo.presencas[0]["ms"] == 5000
    assert [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE] == [
        "Que bom! Aqui é o Marcos, da Axos Hub. Com quem eu falo?"]


async def test_prompt_nao_leva_o_nome_do_cadastro_e_conta_a_pergunta_do_nome(montar):
    repo, evo, claude, at, camp = montar(
        resposta(texto("Boa noite! Aqui é o Marcos, da Axos Hub. Com quem eu falo?")),
        resposta(texto("Prazer, Juliana! Como está sendo o seu dia?")),
    )
    repo.novo_lead(camp["id"], TESTE, nome="Marcos (teste)", status="abordado")
    await at.receber(recebida("Boa noite", "E1"))
    await at.aguardar_pendentes()
    contato = claude.chamadas[0]["system"][1]["text"]
    assert "Marcos (teste)" not in contato
    assert "Nome de quem conversa: ainda não perguntado" in contato
    assert "Fase da conversa: apresentação e conhecer a pessoa, só cordialidade (a pessoa respondeu 0 de 2" in contato

    await at.receber(recebida("É a Juliana", "E2"))
    await at.aguardar_pendentes()
    contato = claude.chamadas[1]["system"][1]["text"]
    assert "Nome de quem conversa: você já perguntou" in contato
    assert "Fase da conversa: apresentação e conhecer a pessoa, só cordialidade (a pessoa respondeu 1 de 2" in contato


async def test_guardrail_impede_perguntar_o_nome_pela_segunda_vez(montar):
    repo, evo, claude, at, camp = montar(
        resposta(texto("Oi! Aqui é o Marcos, da Axos Hub. Com quem eu falo?")),
        resposta(texto("Legal! Mas qual é o seu nome?")),
        resposta(texto("Legal! Que bom falar com você por aqui.")),
    )
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    await at.receber(recebida("Do que se trata?", "E2"))
    await at.aguardar_pendentes()
    para_lead = [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE]
    assert para_lead[-1] == "Legal! Que bom falar com você por aqui."
    assert "nome de novo" in claude.chamadas[2]["system"][-1]["text"]


async def test_pergunta_do_produto_segue_no_assunto_sem_voltar_para_cordialidade(montar):
    # A conversa do teste de 21/12/2026: o James perguntou do Programa Atlas, a IA respondeu bem e terminou
    # com "E aí, como foi o seu dia?". Agora o guardrail barra e a mensagem sai reescrita, no assunto.
    repo, evo, claude, at, camp = montar(
        resposta(texto("Boa noite! Aqui é o Marcos, da Axos Hub. Com quem eu falo?")),
        resposta(texto("Prazer, James! Tudo bem por aí? Espero que sua noite esteja tranquila.")),
        resposta(texto("O Programa Atlas organiza o histórico de cada barco que a Marina guarda. Isso vale mais ver "
                       "rodando do que explicar por mensagem. E aí, como foi o seu dia?")),
        resposta(texto("O Programa Atlas organiza o histórico de cada barco que a Marina guarda. Isso vale mais ver "
                       "rodando do que explicar por mensagem. Hoje, como vocês guardam o histórico de manutenção?")),
    )
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    for i, fala in enumerate(["Boa noite", "Fala com o James",
                              "Obrigado, quero saber sobre o programa atlas, vc pode me falar dele e  para que serve ?"]):
        await at.receber(recebida(fala, f"E{i}"))
        await at.aguardar_pendentes()

    para_lead = [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE]
    assert para_lead[1] == "Prazer, James! Tudo bem por aí? Espero que sua noite esteja tranquila."  # ainda conhecendo
    assert para_lead[-1].endswith("Hoje, como vocês guardam o histórico de manutenção?")
    assert "Fase da conversa: apresentação e conhecer a pessoa" in claude.chamadas[1]["system"][1]["text"]
    assert "Fase da conversa: assunto profissional" in claude.chamadas[2]["system"][1]["text"]
    assert "conversa de cordialidade" in claude.chamadas[3]["system"][-1]["text"]
    assert len(claude.chamadas) == 4


async def test_bom_dia_do_dia_seguinte_barra_a_pergunta_de_frota(montar):
    # O teste de 22/12/2026: a conversa do Henrique já tinha cinco falas respondidas, e a frota estava liberada.
    repo, evo, claude, at, camp = montar(
        *[resposta(texto(f"Resposta curta número {n}.")) for n in ("um", "dois", "três", "quatro", "cinco")],
        resposta(texto("Bom dia, Henrique! Quantas embarcações ficam sob a guarda da Marina, mais ou menos?")),
        resposta(texto("Bom dia, Henrique! Que bom te ver por aqui. Conseguiu ver o vídeo do site?")),
        resposta(texto("Boa! Quantas embarcações ficam sob a guarda da Marina, mais ou menos?")),
    )
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    for i, fala in enumerate(["Boa noite", "Fala com o Henrique", "Estou bem", "Entendi", "Quero sim", "Bom dia",
                              "Vi sim, gostei"]):
        await at.receber(recebida(fala, f"E{i}"))
        await at.aguardar_pendentes()
    para_lead = [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE]
    assert para_lead[-2] == "Bom dia, Henrique! Que bom te ver por aqui. Conseguiu ver o vídeo do site?"
    assert para_lead[-1].startswith("Boa! Quantas embarcações")  # na mensagem seguinte, a frota volta a ser liberada
    assert "Fase da conversa: retomada" in claude.chamadas[5]["system"][1]["text"]


async def test_cumprimento_no_meio_da_conversa_volta_o_nome_e_retoma_com_calma(montar):
    # O teste de 21/12/2026: um "Boa noite" no meio da conversa recebeu pergunta de barco, sem nome e sem calor.
    repo, evo, claude, at, camp = montar(
        resposta(texto("Boa noite! Aqui é o Marcos, da Axos Hub. Com quem eu falo?")),
        resposta(texto("Prazer, Maria! Tudo bem por aí?")),
        resposta(texto("Que bom! Te procurei por uma receita nova para a Marina, sem obra. Você já conhece o "
                       "Programa Atlas?")),
        resposta(texto("Boa noite, Maria! Tudo bem por aí? Ficou curiosa com o Programa Atlas?")),
    )
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    for i, fala in enumerate(["Boa noite Marcos", "Fala com Maria", "Sou da Marina Prata", "Boa noite"]):
        await at.receber(recebida(fala, f"E{i}"))
        await at.aguardar_pendentes()

    entrada = claude.chamadas[2]["system"][1]["text"]
    assert "Fase da conversa: entrar no assunto profissional" in entrada and "já conhece o Programa Atlas" in entrada
    contato = claude.chamadas[3]["system"][1]["text"]
    assert "Cumprimente de volta pelo nome" in contato
    assert "desta vez, não use o nome" not in contato  # quem cumprimenta ouve o próprio nome
    para_lead = [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE]
    assert para_lead[-1] == "Boa noite, Maria! Tudo bem por aí? Ficou curiosa com o Programa Atlas?"  # sem barreira
    assert len(claude.chamadas) == 4


async def test_recomecar_faz_a_ia_esquecer_a_conversa_sem_apagar(montar):
    from app.servicos.painel import AcoesPainel

    repo, evo, claude, at, camp = montar(
        resposta(texto("Oi! Aqui é o Marcos, da Axos Hub. Com quem eu falo?")),
        resposta(texto("Boa noite! Aqui é o Marcos, da Axos Hub. Com quem eu falo?")),
    )
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado", resumo="Juliana, gerente da Marina.")
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await repo.atualizar_conversa(conversa["id"], modo="humano", respostas_ia=7)

    await AcoesPainel(repo, at).recomecar(conversa["id"])
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    assert conversa["modo"] == "ia" and conversa["respostas_ia"] == 0
    total_antes = len([m for m in repo.mensagens if m["conversa_id"] == conversa["id"]])

    await at.receber(recebida("Boa noite", "E2"))
    await at.aguardar_pendentes()
    enviado = claude.chamadas[1]["messages"]
    assert [m["content"] for m in enviado] == ["Boa noite"]  # a IA não vê o "Oi" nem a resposta antiga
    assert "Nome de quem conversa: ainda não perguntado" in claude.chamadas[1]["system"][1]["text"]
    assert len([m for m in repo.mensagens if m["conversa_id"] == conversa["id"]]) == total_antes + 2  # nada apagado
    evento = next(e for e in repo.eventos if e["tipo"] == "recomecada_ia")
    assert evento["dados"] == {"modo_anterior": "humano", "resumo_anterior": "Juliana, gerente da Marina."}
    assert repo.leads[lead["id"]]["resumo"] is None  # a IA não descobre o nome pelo resumo antigo
    assert "Juliana" not in claude.chamadas[1]["system"][1]["text"]


async def test_conversa_longa_nao_pergunta_o_nome_de_novo(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Faz sentido! E como vocês fazem isso hoje?")))
    at.max_historico = 4
    lead = repo.novo_lead(camp["id"], TESTE, status="respondeu")
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    for i in range(3):  # a pergunta do nome ficou lá atrás, fora do histórico que a IA lê
        await repo.inserir_mensagem(conversa["id"], "saida", "ia", f"Fala {i}")
        await repo.inserir_mensagem(conversa["id"], "entrada", "lead", f"Resposta {i}")
    await at.receber(recebida("E aí?", "E9"))
    await at.aguardar_pendentes()
    assert "Nome de quem conversa: você já perguntou" in claude.chamadas[0]["system"][1]["text"]


async def test_reescrita_depois_de_ferramenta_vai_sem_blocos_de_raciocinio(montar):
    """Regressão (simulação de 21/12/2026): a API recusava a reescrita com o thinking da resposta barrada."""
    from types import SimpleNamespace

    pensamento = SimpleNamespace(type="thinking", thinking="...", signature="assinatura")
    repo, evo, claude, at, camp = montar(
        resposta(pensamento, ferramenta("registrar_qualificacao",
                                        {"respostas": [], "score": 60, "resumo": "Juliana, 80 barcos."})),
        resposta(pensamento, texto("Ótimo! Te dou 20% de desconto se fechar hoje.")),
        resposta(texto("Ótimo! Vale ver isso funcionando com a frota de vocês. Te mostro em 15 minutos?")),
    )
    repo.novo_lead(camp["id"], TESTE, status="respondeu")
    await at.receber(recebida("Uns 80 barcos", "E1"))
    await at.aguardar_pendentes()
    reescrita = claude.chamadas[2]
    assert "tools" not in reescrita
    assert all(isinstance(m["content"], str) for m in reescrita["messages"])  # só texto, nada de blocos
    assert "registrou o que a pessoa contou" in reescrita["system"][-1]["text"]
    assert [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE] == [
        "Ótimo! Vale ver isso funcionando com a frota de vocês. Te mostro em 15 minutos?"]


@pytest.mark.parametrize("nome, entrada, evento", [
    ("transferir_para_humano", {"motivo": "Quer assinar o teste agora", "urgencia": "normal"}, "handoff"),
    ("registrar_duvida", {"pergunta": "Integra com o SAP?"}, "duvida"),
    ("registrar_optout", {"motivo": "pediu para parar"}, "optout"),
    ("marcar_perdido", {"motivo": "não emite laudo"}, "perdido"),
])
async def test_ferramenta_repetida_na_mesma_resposta_grava_e_avisa_uma_vez(montar, nome, entrada, evento):
    # 24/12/2026: a IA chamou a transferência duas vezes, e o painel e o aviso do Marcos saíram repetidos
    repo, evo, claude, at, camp = montar(
        resposta(ferramenta(nome, entrada, "tu_1"), ferramenta(nome, entrada, "tu_2")),
        resposta(texto("Já vejo isso com calma e te respondo em seguida.")))
    repo.novo_lead(camp["id"], TESTE, status="respondeu")
    await at.receber(recebida("Me manda o site e já assino", "E1"))
    await at.aguardar_pendentes()
    assert len([e for e in repo.eventos if e["tipo"] == evento]) == 1
    assert len([m for m in evo.enviadas if m["telefone"] == MARCOS]) == (1 if evento in ("handoff", "duvida") else 0)
    assert len([m for m in evo.enviadas if m["telefone"] == TESTE]) == 1


async def test_duvida_avisa_o_marcos_e_a_conversa_continua(montar):
    """Marcos, 24/12/2026 ("Sim, continuar"): "Vcs são certificados?" parou a conversa, e o "Aguardo" ficou sem resposta."""
    promessa = "Boa pergunta! Vou confirmar isso e te retorno. Vocês fazem mais ultrassom ou líquido penetrante?"
    repo, evo, claude, at, camp = montar(
        resposta(ferramenta("registrar_duvida", {"pergunta": "O sistema integra com o SAP?"})), resposta(texto(promessa)),
        resposta(texto("Vou confirmar o SAP e te retorno. E como vocês fazem o laudo hoje?")),
        resposta(texto("Isso eu vou confirmar e te retorno, tá?")))
    lead = repo.novo_lead(camp["id"], TESTE, status="respondeu", nome="Amarildo")
    await at.receber(recebida("Integra com o SAP?", "E1"))
    await at.aguardar_pendentes()
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    assert conversa["modo"] == "ia"
    avisos = [m["texto"] for m in evo.enviadas if m["telefone"] == MARCOS]
    assert len(avisos) == 1 and "Amarildo" in avisos[0] and "O sistema integra com o SAP?" in avisos[0]
    # a mensagem seguinte tem resposta, e a IA sabe que a dúvida já está com o Marcos
    await at.receber(recebida("Aguardo. Fazemos ultrassom", "E2"))
    await at.aguardar_pendentes()
    assert "Dúvidas já passadas para confirmar: O sistema integra com o SAP?" in claude.chamadas[2]["system"][1]["text"]
    # prometeu confirmar sem usar a ferramenta: o código avisa o Marcos
    await at.receber(recebida("E tem aplicativo para iPad?", "E3"))
    await at.aguardar_pendentes()
    assert [e["dados"]["pergunta"] for e in repo.eventos if e["tipo"] == "duvida"] == [
        "O sistema integra com o SAP?", "E tem aplicativo para iPad?"]
    assert len([m for m in evo.enviadas if m["telefone"] == TESTE]) == 3
    assert not [e for e in repo.eventos if e["tipo"] == "handoff"]


async def test_pergunta_de_gestao_antes_da_hora_nao_encerra_a_conversa(montar):
    """Simulação de 24/12/2026: "Quantos usuários por empresa?" parava a conversa por causa de "quantas embarcações?"."""
    for insistiu, enviado in [
            ("Isso eu te mostro nos 15 minutos. Quantas embarcações ficam aí?", "Isso eu te mostro nos 15 minutos."),
            ("E quantas embarcações ficam aí?", "E quantas embarcações ficam aí?")]:
        repo, evo, claude, at, camp = montar(resposta(texto("Depende. Quantas embarcações vocês têm?")), resposta(texto(insistiu)))
        lead = repo.novo_lead(camp["id"], TESTE, status="respondeu")
        await at.receber(recebida("Quantos usuários por empresa?", "E1"))
        await at.aguardar_pendentes()
        assert [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE] == [enviado]
        assert (await repo.obter_ou_criar_conversa(lead["id"]))["modo"] == "ia"


async def test_qualificacao_repetida_junta_na_ficha_com_uma_linha_no_painel(montar):
    def anotar(pergunta, dito, id_):
        return ferramenta("registrar_qualificacao", {"respostas": [{"pergunta": pergunta, "resposta": dito}],
                                                     "score": 70, "resumo": "Emite laudos"}, id_)
    repo, evo, claude, at, camp = montar(
        resposta(anotar("inspetores", "6", "tu_1"), anotar("laudos por mês", "30", "tu_2")), resposta(texto("Anotado!")))
    lead = repo.novo_lead(camp["id"], TESTE, status="respondeu")
    await at.receber(recebida("Somos 6 e fazemos uns 30", "E1"))
    await at.aguardar_pendentes()
    assert repo.leads[lead["id"]]["qualificacao"] == {"inspetores": "6", "laudos por mês": "30"}
    assert len([e for e in repo.eventos if e["tipo"] == "qualificou"]) == 1


# --- "quem é?" logo depois da abertura (simulação de 24/12/2026: a pessoa ficava sem resposta) ----------------------
async def _responde_a_abertura(montar, fala, *respostas):
    repo, evo, claude, at, camp = montar(*respostas)
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    conversa = await repo.obter_ou_criar_conversa(lead["id"])
    await repo.inserir_mensagem(conversa["id"], "saida", "ia", "Bom dia! Aqui é o Marcos, do Programa Atlas. Com quem eu falo?")
    await at.receber(recebida(fala, "E1"))
    await at.aguardar_pendentes()
    return [m["texto"] for m in evo.enviadas if m["telefone"] == TESTE], repo.conversas[conversa["id"]]["modo"], claude


async def test_quem_e_nunca_fica_sem_resposta(montar):
    insiste = "Aqui é o Marcos, do Programa Atlas. Com quem eu falo?"
    enviadas, modo, claude = await _responde_a_abertura(montar, "Bom dia, quem é?", resposta(texto(insiste)),
                                                        resposta(texto(insiste)))
    assert enviadas == ["Aqui é o Marcos, do Programa Atlas."] and modo == "ia"
    fase = str(claude.chamadas[0]["system"])
    assert "A pessoa perguntou quem é você" in fase and "Termine perguntando como ela está" in fase


async def test_so_a_pergunta_do_nome_continua_indo_para_o_marcos(montar):
    enviadas, modo, _ = await _responde_a_abertura(montar, "Oi", resposta(texto("Com quem eu falo?")),
                                                   resposta(texto("Com quem eu falo?")))
    assert enviadas == [] and modo == "humano"
