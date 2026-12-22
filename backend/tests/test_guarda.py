import pytest

from app.agente.guarda import problemas

ATLAS = {"produto": "programa_atlas", "site_url": "https://yachtsatlas.online"}
AXOS = {"produto": "axos_relatorios", "site_url": "https://axosrelatorios.com"}


@pytest.mark.parametrize("texto", [
    "Oi, Juliana! Aqui é o Marcos, da Axos Hub. Vale ver em 15 minutos, pode ser quarta às 10h?",
    "É uma mensalidade fixa, igual para todas as Marinas. Te mostro na conversa.",
    "O site é https://yachtsatlas.online, se quiser dar uma olhada.",
    "Usamos uma ferramenta própria da Axos Hub. Hoje vocês guardam quantos barcos?",
])
def test_mensagens_boas_passam(texto):
    assert problemas(texto, ATLAS) == []


@pytest.mark.parametrize("texto, trecho", [
    ("Custa R$ 897 por mês.", "preço"),
    ("São 897 reais/mês.", "preço"),
    ("Consigo 20% de desconto.", "desconto"),
    ("Veja em https://outrosite.com.br", "link"),
    ("Me passa seu CPF para eu cadastrar?", "sensível"),
    ("Pode ficar tranquilo, não sou robô.", "humano"),
    ("Vou usar o transferir_para_humano.", "interno"),
    ("A gente usa o Claude da Anthropic.", "interno"),
    ("Rodamos na Evolution com a voz da ElevenLabs.", "interno"),
    ("O banco é Supabase.", "interno"),
    ("Conheça o Yachts Atlas.", "Yachts"),
    ("Também tenho o Axos Relatórios.", "outro produto"),
    ("Bom dia 😀", "emoji"),
    ("x" * 800, "longo"),
])
def test_mensagens_ruins_sao_barradas(texto, trecho):
    erros = problemas(texto, ATLAS)
    assert any(trecho in e for e in erros), erros


def test_link_nunca_na_primeira_mensagem():
    assert problemas("Veja https://yachtsatlas.online", ATLAS, primeira=True)


def test_axos_nao_fala_do_atlas():
    assert problemas("Conheça o Programa Atlas.", AXOS)
    assert problemas("O laudo sai no campo, até sem internet.", AXOS) == []


@pytest.mark.parametrize("texto", [
    "Boa noite! Aqui é o Marcos, da Axos Hub. Com quem eu falo?",
    "Qual é o seu nome?",
    "Como posso te chamar?",
    "Falo com a Juliana?",
    "Me diz seu nome, por favor?",
    "Bom dia! Aqui é o Marcos, da Axos Hub. Com quem eu tenho o prazer de falar?",
    "Com quem tenho o prazer?",
    "E você, como se chama?",
    "Posso saber com quem falo?",
    "Quem fala?",
    "Com quem eu falo aí?",
])
def test_reconhece_pergunta_do_nome(texto):
    from app.agente.guarda import pergunta_nome
    assert pergunta_nome(texto)


@pytest.mark.parametrize("texto", [
    "Prazer, Juliana! Como está sendo o seu dia?",
    "Quantas embarcações vocês guardam hoje?",
    "Falo com o Marcos ao vivo na conversa de 15 minutos.",
    "Na auditoria, quem fala com o auditor é o responsável técnico.",
    "Falo com quem cuida da manutenção aí?",
    "Com quem é melhor eu falar sobre isso aí na Marina?",
    "Como se chama o sistema que vocês usam?",
])
def test_nao_confunde_outras_frases_com_pergunta_do_nome(texto):
    from app.agente.guarda import pergunta_nome
    assert not pergunta_nome(texto)


def test_nome_so_pode_ser_perguntado_uma_vez():
    from app.agente.guarda import perguntou_nome
    historico = [{"autor": "lead", "texto": "Oi, com quem eu falo?"}]
    assert not perguntou_nome(historico)  # a pergunta do contato não conta
    historico.append({"autor": "ia", "texto": "Oi! Aqui é o Marcos, da Axos Hub. Com quem eu falo?"})
    assert perguntou_nome(historico)
    assert any("nome de novo" in e for e in problemas("Qual é o seu nome?", ATLAS, ja_perguntou_nome=True))
    assert problemas("Qual é o seu nome?", ATLAS) == []


def test_entrada_suave_conta_so_falas_que_tiveram_resposta():
    from app.agente.nucleo import trocas_com_resposta
    ia, lead = {"autor": "ia", "texto": "..."}, {"autor": "lead", "texto": "..."}
    assert trocas_com_resposta([lead]) == 0                      # o contato puxou a conversa
    assert trocas_com_resposta([ia, lead]) == 1                  # respondeu a primeira mensagem
    assert trocas_com_resposta([ia, ia, ia, lead]) == 1          # abertura e dois lembretes: conta uma vez
    assert trocas_com_resposta([lead, ia, lead, ia, lead, ia, lead]) == 3
    assert trocas_com_resposta([ia, lead, {"autor": "humano", "texto": "..."}, lead]) == 2  # o Marcos pelo celular


def test_contato_mostra_a_fase_e_nao_mostra_o_nome_do_cadastro():
    from datetime import datetime
    from app.agente.prompt import bloco_variavel
    agora = datetime(2026, 12, 22, 10, 30)
    lead = {"nome": "Marcos (teste)", "empresa": "Marina Teste"}
    texto = bloco_variavel(lead, agora, 1, False)
    assert "Marcos (teste)" not in texto and "Empresa: Marina Teste" in texto
    assert "apresentação e conhecer a pessoa, só cordialidade (a pessoa respondeu 1 de 2 falas suas)" in texto
    assert "Nome de quem conversa: ainda não perguntado" in texto
    assert "assunto profissional: a apresentação já foi feita" in bloco_variavel(lead, agora, 2, True)
    puxou = bloco_variavel(lead, agora, 0, False, assunto_puxado=True)
    assert "assunto profissional: a pessoa puxou o assunto" in puxou and "apresente-se" in puxou
    assert "apresente-se" not in bloco_variavel(lead, agora, 1, True, assunto_puxado=True)  # nome já perguntado


def test_percebe_quando_o_contato_puxa_o_assunto():
    from app.agente.guarda import assunto_puxado, puxa_assunto
    for frase in ["Obrigado, quero saber sobre o programa atlas, vc pode me falar dele e  para que serve ?",
                  "Do que se trata?", "O que é isso?", "Qual é o assunto?", "O que vocês vendem?", "Como funciona?",
                  "Quanto custa?", "Me fala mais sobre isso", "Pode me explicar melhor o que é?", "Tenho interesse",
                  "Boa noite, em que posso ajudar?", "Pois não?", "Tudo ótimo, pode falar", "Qual o motivo do contato?",
                  "Esse programa é pra quê?"]:
        assert puxa_assunto(frase, "programa_atlas"), frase
    assert puxa_assunto("Vocês fazem relatório de inspeção?", "axos_relatorios")
    for frase in ["Fala com o James", "Boa noite", "Tudo ótimo, e você?", "Quem é?", "Quem fala?", "É a Juliana",
                  "Estou no serviço agora", "Obrigado", "Tudo certo por aqui", "Quero saber quem é você",
                  "Pode falar comigo amanhã", "Sim"]:
        assert not puxa_assunto(frase, "programa_atlas"), frase
    ia = {"autor": "ia", "texto": "Do que se trata? Já te conto."}  # fala da IA não conta
    assert not assunto_puxado([ia, {"autor": "lead", "texto": "Fala com o James"}], "programa_atlas")
    assert assunto_puxado([ia, {"autor": "lead", "texto": "Do que se trata?"}], "programa_atlas")


def test_percebe_pergunta_de_cordialidade():
    from app.agente.guarda import pergunta_cordialidade
    for frase in ["E aí, como foi o seu dia?", "Tudo bem por aí?", "Como está sendo a sua noite, tranquila?",
                  "Oi James, tudo bem?", "E você, tudo certo?", "E você?", "Como vai?", "Como você está?",
                  "Como foram as festas?", "Seu dia foi bom?", "Como estão as coisas por aí?"]:
        assert pergunta_cordialidade(frase), frase
    for frase in ["Como está o dia a dia da equipe com os barcos?",
                  "Hoje, como vocês guardam o histórico de manutenção de cada barco?",
                  "Pode ser na quarta às 10h, tudo bem?", "Tudo certo com o horário?", "Como anda a semana de "
                  "manutenções aí?", "Quantos barcos vocês guardam hoje?", "Como funciona a guarda dos barcos aí?",
                  "Isso faz sentido pra marina e pra você?", "Como está a operação aí?"]:
        assert not pergunta_cordialidade(frase), frase


def test_guardrail_barra_cordialidade_so_depois_da_apresentacao():
    final_perdido = ("O Programa Atlas organiza o histórico de cada barco que a Marina guarda. Isso vale mais ver "
                     "rodando do que explicar por mensagem. E aí, como foi o seu dia?")
    assert any("cordialidade" in e for e in problemas(final_perdido, ATLAS, fase_profissional=True))
    assert problemas("Prazer, James! Tudo bem por aí?", ATLAS) == []  # ainda conhecendo a pessoa
    assert problemas("Hoje, como vocês guardam o histórico de manutenção?", ATLAS, fase_profissional=True) == []


def test_porcentagem_do_roteiro_pode_e_desconto_nao():
    camp = {**ATLAS, "roteiro": "Receita nova sem obra: 100% dessa receita fica com a Marina, sem divisão."}
    assert problemas("E 100% dessa receita fica com a Marina!", camp) == []
    assert problemas("Fechando hoje, 20% de desconto.", camp)
    assert problemas("Tem 10% a menos no primeiro mês.", camp)
    assert problemas("E 100% dessa receita fica com a Marina!", {**ATLAS, "roteiro": ""})


def test_percebe_o_nome_nas_duas_ultimas_falas():
    from app.agente.guarda import nome_usado_recentemente
    ia = lambda t: {"autor": "ia", "texto": t}
    lead = lambda t: {"autor": "lead", "texto": t}
    abertura = ia("Boa noite! Aqui é o Marcos, da Axos Hub. Com quem eu falo?")
    assert not nome_usado_recentemente([abertura, lead("Juliana")])  # agora é a hora do "Prazer, Juliana!"
    conversa = [abertura, lead("Juliana"), ia("Prazer, Juliana! Tudo bem por aí?"), lead("Tudo ótimo")]
    assert nome_usado_recentemente(conversa)
    conversa += [ia("Que bom! Como foi o dia na marina?"), lead("Corrido")]
    assert nome_usado_recentemente(conversa)  # o "Prazer, Juliana!" ainda está entre as duas últimas
    conversa += [ia("Imagino! Fim de ano é puxado mesmo."), lead("Pois é")]
    assert not nome_usado_recentemente(conversa)
    for frase in ("Entendi, Rafael.", "Imagino, parada é correria total, Rafael.", "Faz sentido, Rafael, e o Word?"):
        assert nome_usado_recentemente([ia(frase)])
    for frase in ("Imagino, fim de ano é puxado!", "Combinado, então: segunda, 28/12.", "Boa, tudo certo por aqui."):
        assert not nome_usado_recentemente([ia(frase)])
