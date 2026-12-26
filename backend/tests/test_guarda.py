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
    puxou = bloco_variavel(lead, agora, 0, False, assunto_puxado=True, puxou_agora=True)
    assert "A pessoa perguntou do assunto" in puxou and "apresente-se" in puxou
    assert "apresente-se" not in bloco_variavel(lead, agora, 1, True, assunto_puxado=True, puxou_agora=True)


def test_ordem_do_assunto_profissional():
    # Marcos (21/12/2026): primeiro "você já conhece o Programa Atlas?", o site com interesse e as perguntas da
    # gestão da Marina ("quantas embarcações") só depois da 6ª mensagem.
    from datetime import datetime
    from app.agente.prompt import bloco_variavel
    agora, lead = datetime(2026, 12, 22, 10, 30), {"empresa": "Marina Prata"}
    fase = lambda trocas, **k: bloco_variavel(lead, agora, trocas, True, produto="programa_atlas",
                                              site="https://yachtsatlas.online", **k).split("Fase da conversa: ")[1]
    entrada = fase(2)
    assert entrada.startswith("entrar no assunto profissional") and "já conhece o Programa Atlas" in entrada
    assert "mande o site" not in entrada and "ficam para a sua 6ª mensagem em diante" in entrada
    conversa = fase(3, perguntou_conhece=True)
    assert "conversa sobre o Programa Atlas" in conversa
    assert "escreva o endereço do site (https://yachtsatlas.online)" in conversa
    assert "ficam para a sua 6ª mensagem" in conversa
    assert "O site já foi enviado" in fase(4, perguntou_conhece=True, site_enviado=True)
    gestao = fase(5, perguntou_conhece=True)
    assert "já pode perguntar (quantas embarcações" in gestao and "ficam para" not in gestao
    assert "cumprimente de volta pelo nome" in fase(4, perguntou_conhece=True, cumprimentou=True)
    assert "cumprimente de volta" not in fase(1, cumprimentou=True)  # na introdução não muda nada
    # a 3ª fala que não perguntou se conhece não volta a "entrar no assunto" na 4ª
    assert fase(3).startswith("assunto profissional, conversa sobre o Programa Atlas")
    # perguntou do produto já na gestão: responde e segue
    tarde = fase(6, perguntou_conhece=True, assunto_puxado=True, puxou_agora=True)
    assert "já pode perguntar" in tarde and "responda o que ela perguntou" in tarde
    # o James: perguntou do Programa Atlas na 3ª fala; responde, não pergunta se conhece e pode mandar o site
    james = fase(2, assunto_puxado=True, puxou_agora=True, cita=True)
    assert "entrar no assunto" not in james and "não pergunte se ela conhece" in james and "escreva o endereço" in james
    # a recepção pergunta "em que posso ajudar?" logo na 2ª fala: entra no assunto e pergunta se conhece
    recepcao = fase(1, assunto_puxado=True, puxou_agora=True)
    assert recepcao.startswith("entrar no assunto profissional") and "escreva o endereço" not in recepcao


def test_guardrail_segura_a_pergunta_de_frota_ate_a_hora_certa():
    # O teste de 21/12/2026: na 3ª fala veio "Quantas embarcações ficam sob a guarda de vocês ... 45 pés?"
    from app.agente.guarda import pergunta_gestao
    cedo = ("Boa! Então o assunto é a Marina Prata. Tenho uma ideia de receita nova para a Marina, sem obra. Quantas "
            "embarcações ficam sob a guarda de vocês, mais ou menos, e têm iates acima de 45 pés?")
    assert any("cedo demais" in e for e in problemas(cedo, ATLAS, gestao_liberada=False))
    assert not any("cedo demais" in e for e in problemas(cedo, ATLAS))  # da 6ª fala em diante, pode
    for frase in ["Hoje vocês guardam quantos barcos?", "Quantos iates ficam com vocês?", "Têm iates acima de 45 pés?",
                  "E quantas vagas a Marina tem, mais ou menos?",
                  "Eu tinha perguntado quantas embarcações ficam sob a guarda da Marina Esperanza, mais ou menos."]:
        assert pergunta_gestao(frase, "programa_atlas"), frase
    for frase in ["O Programa Atlas é feito para quem cuida de muitos barcos.", "Você já conhece o Programa Atlas?",
                  "Quantos minutos você teria amanhã para uma conversa?"]:
        assert not pergunta_gestao(frase, "programa_atlas"), frase
    assert pergunta_gestao("Quantos inspetores vocês têm hoje?", "axos_relatorios")
    assert pergunta_gestao("E quantos laudos saem por mês?", "axos_relatorios")
    assert not pergunta_gestao("Quantos inspetores vocês têm hoje?", "programa_atlas")


def test_sinais_da_conversa():
    from app.agente.guarda import cumprimenta, falas_finais_do_lead, perguntou_se_conhece, site_enviado
    ia = lambda t: {"autor": "ia", "texto": t}
    lead = lambda t: {"autor": "lead", "texto": t}
    hist = [ia("Prazer, Maria! Tudo bem por aí?"), lead("Sou da Marina Prata"), lead("Tudo ótimo")]
    assert falas_finais_do_lead(hist) == "Sou da Marina Prata Tudo ótimo"
    assert not perguntou_se_conhece(hist)
    assert perguntou_se_conhece([ia("Te procurei por uma receita nova sem obra. Você já conhece o Programa Atlas?")])
    assert perguntou_se_conhece([ia("Já ouviu falar dele?")])
    assert perguntou_se_conhece([ia("Que bom, Marina Prata! Tenho uma novidade. Vocês já conhecem o Programa Atlas?")])
    assert perguntou_se_conhece([ia("Você já conhecia o Programa Atlas ou é a primeira vez que ouve falar dele?")])
    from app.agente.guarda import cita_produto
    assert cita_produto([lead("quero saber sobre o programa atlas, para que serve?")], "programa_atlas")
    assert not cita_produto([lead("Sou da Marina Prata")], "programa_atlas")
    assert not cita_produto([lead("Faço relatório no Word")], "axos_relatorios")
    assert cita_produto([lead("O que é o Axos Relatórios?")], "axos_relatorios")
    assert cita_produto([lead("Me fale sobre a o Relatório Axos")], "axos_relatorios")
    assert not site_enviado(hist, "https://yachtsatlas.online")
    assert site_enviado([ia("Dá uma olhada: https://yachtsatlas.online")], "https://yachtsatlas.online")
    assert site_enviado([ia("O site é yachtsatlas.online")], "https://yachtsatlas.online")
    assert not site_enviado([ia("Dá uma olhada no site")], None)
    # o e-mail de suporte tem o domínio do site, mas não é o site: não pode disparar o convite de 10 minutos
    axos = "https://axosrelatorios.com"
    assert not site_enviado([ia("Escreva para suporte@axosrelatorios.com.")], axos)
    assert site_enviado([ia("Escreva para suporte@axosrelatorios.com ou veja axosrelatorios.com")], axos)
    for frase in ["Boa noite", "Boa noite Marcos", "Oi", "Olá, tudo bem?", "Bom dia!", "Boa tarde, Marcos"]:
        assert cumprimenta(frase), frase
    for frase in ["Sou da Marina Prata", "Uns 60 barcos", "Obrigado, quero saber do programa", "Opa, tudo ótimo!",
                  "E aí, conheço sim"]:
        assert not cumprimenta(frase), frase


def test_quem_volta_e_so_cumprimenta_nao_ouve_pergunta_de_frota():
    # O teste de 22/12/2026: "Bom dia" no dia seguinte e a resposta foi "quantas embarcações ficam sob a guarda?"
    from datetime import datetime
    from app.agente.guarda import so_cumprimenta
    from app.agente.nucleo import retomada
    from app.agente.prompt import bloco_fixo, bloco_variavel
    for frase in ["Bom dia", "Oi", "Oi, Marcos, tudo bem?", "Boa noite Marcos!", "Olá, bom dia! Como vai você?"]:
        assert so_cumprimenta(frase), frase
    for frase in ["Bom dia, temos 40 barcos", "Boa tarde, pode ser amanhã às 10h?", "Tudo bem", "Oi, quanto custa?"]:
        assert not so_cumprimenta(frase), frase
    conversa = [{"autor": "lead", "texto": "Boa noite"}]
    for i in range(5):
        conversa += [{"autor": "ia", "texto": f"fala {i}"}, {"autor": "lead", "texto": "Quero sim"}]
    assert not retomada(conversa)
    assert retomada(conversa[:-1] + [{"autor": "lead", "texto": "Bom dia"}])
    assert not retomada([conversa[0], conversa[1], {"autor": "lead", "texto": "Boa noite"}])  # ainda na introdução
    texto = bloco_variavel({}, datetime(2026, 12, 22, 7, 24), 5, True, produto="programa_atlas", cumprimentou=True,
                           retomada=True)
    assert "Fase da conversa: retomada" in texto and "já pode perguntar" not in texto
    assert "siga fielmente" in bloco_fixo(ATLAS | {"objetivo": "marcar"})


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


def test_pergunta_se_e_ia_recebe_so_a_resposta_do_marcos():
    """Marcos (24/12/2026): dizer que sim, que faz os primeiros contatos, e oferecer uma ligação, sem vídeo."""
    from datetime import datetime
    from app.agente.guarda import pergunta_se_e_ia
    from app.agente.nucleo import _system
    from app.agente.prompt import resposta_sou_ia
    for frase in ["Vc é uma IA ?", "você é um robô?", "É robô?", "Isso é um bot?", "vc não é robô não né?", "É IA?",
                  "Estou falando com uma pessoa de verdade?", "tô falando com robô?", "Você é humano?", "É uma IA?",
                  "Oi, é mensagem automática?", "vc é uma inteligência artificial", "Tem alguém aí?", "Marcos é uma pessoa real?",
                  "vc é uma pessoa ou robô?", "Você é IA"]:
        assert pergunta_se_e_ia(frase), frase
    for frase in ["Eu ia te ligar", "vc ia me mandar o site?", "E ia te perguntar o preço", "Queremos usar uma IA nos laudos",
                  "Quero falar com uma pessoa", "Posso falar com um humano?", "Quem é?", "Você é o Marcos?", "Isso é automático?",
                  "O laudo sai automático?", "Você é a pessoa responsável?", "Minha sócia é uma pessoa ocupada",
                  "Aqui é o João Paulo", "Tenho máquina de ultrassom"]:
        assert not pergunta_se_e_ia(frase), frase
    fala = resposta_sou_ia("Marcos")
    assert fala == ("Sim, sou uma IA e estou fazendo os primeiros contatos. Se quiser, marco uma ligação de 15 minutos com o "
                    "Marcos. Posso marcar?")
    ate_aqui = [{"autor": "ia", "texto": "Bom dia! Aqui é o Marcos. Com quem eu falo?"}, {"autor": "lead", "texto": "Vc é uma IA ?"}]
    for produto in ("axos_relatorios", "programa_atlas"):
        assert problemas(fala, {"produto": produto}, ja_perguntou_nome=True, respondendo_assunto=True, gestao_liberada=False) == []
        fixo, variavel = (b["text"] for b in _system({"produto": produto, "objetivo": "marcar"}, {}, datetime(2026, 12, 28, 9, 0),
                                                     historico=ate_aqui, nome_perguntado=True))
        assert fala in fixo and "ferramenta de IA" not in fixo
        assert "perguntou se você é uma IA" in variavel and "só cordialidade" not in variavel
        assert f'"{fala}"' in variavel  # no meio da conversa: sem cumprimento e sem o nome da empresa


def test_pergunta_se_e_ia_logo_na_primeira_mensagem():
    """Texto do Marcos (24/12/2026): quem pergunta antes da apresentação ouve o cumprimento e de onde a IA fala."""
    from datetime import datetime
    from app.agente.guarda import disse_ser_ia, marcando_sem_saber, nome_usado_recentemente
    from app.agente.nucleo import _system
    fim = "e estou fazendo os primeiros contatos. Se quiser, marco uma ligação de 15 minutos com o Marcos. Posso marcar?"
    for produto, hora, fala in [
            ("axos_relatorios", 22, f"Boa noite! Sim, sou uma IA da Axos Relatórios {fim}"),
            ("axos_relatorios", 9, f"Bom dia! Sim, sou uma IA da Axos Relatórios {fim}"),
            ("programa_atlas", 15, f"Boa tarde! Sim, sou uma IA do Programa Atlas {fim}")]:
        perguntou = [{"autor": "lead", "texto": "Boa noite Marcos, me diga se vc é uma IA"}]
        variavel = _system({"produto": produto, "objetivo": "marcar"}, {}, datetime(2026, 12, 28, hora, 0), historico=perguntou,
                           nome_perguntado=False)[1]["text"]
        assert f'"{fala}"' in variavel
        assert problemas(fala, {"produto": produto}, respondendo_assunto=True, gestao_liberada=False) == []
        depois = [*perguntou, {"autor": "ia", "texto": fala}, {"autor": "lead", "texto": "Pode"}]
        assert disse_ser_ia(depois) and marcando_sem_saber(depois, produto) and not nome_usado_recentemente(depois)
        # daí em diante, o Marcos é outra pessoa: a IA não volta a dizer que é ele
        seguinte = _system({"produto": produto, "objetivo": "marcar"}, {}, datetime(2026, 12, 28, hora, 0), historico=depois,
                           nome_perguntado=False)[1]["text"]
        assert "não se apresente como Marcos" in seguinte and "Quem fala" not in variavel
        quem = _system({"produto": produto, "objetivo": "marcar"}, {}, datetime(2026, 12, 28, hora, 0), nome_perguntado=True,
                       historico=[*depois[:2], {"autor": "lead", "texto": "Quem fala?"}])[1]["text"]
        assert "Por aqui é a IA d" in quem and "Aqui é o Marcos" not in quem


def test_quem_marca_sem_conhecer_ouve_o_que_a_ligacao_mostra():
    """Marcos (24/12/2026, "Pode incluir"): o Paulo marcou a ligação sem saber o que é o Axos Relatórios."""
    from datetime import datetime
    from app.agente.nucleo import _system
    from app.agente.prompt import resposta_sou_ia

    def fase(*falas, produto="axos_relatorios", agendado=None):
        historico = [{"autor": "ia" if i % 2 == 0 else "lead", "texto": t} for i, t in enumerate(falas)]
        return _system({"produto": produto, "objetivo": "marcar"}, {}, datetime(2026, 12, 28, 9, 0), historico=historico,
                       nome_perguntado=True, agendado=agendado)[1]["text"]

    inicio = ["Bom dia! Aqui é o Marcos, da Axos Relatórios. Com quem eu falo?", "Fala com o Paulo", "Prazer, Paulo! Tudo bem por aí?"]
    sou_ia = resposta_sou_ia("Marcos")
    aceitou = fase(*inicio, "Vc é uma IA", sou_ia, "Sim esta")
    assert '"Nela o Marcos te mostra como o laudo sai pronto ainda no campo."' in aceitou
    # a fase normal continua lá, para quem não quer marcar agora
    assert "siga a fase normal, que é: assunto profissional" in aceitou and "{" not in aceitou
    assert '"Nela eu te mostro como o laudo sai pronto ainda no campo."' in fase(*inicio, "Tudo, quero marcar uma ligação")
    # sem convite, com o produto já apresentado, na própria pergunta da IA ou com a conversa marcada, a frase não entra
    assert "Nela" not in fase(*inicio, "Tudo ótimo, e você?")
    assert "Nela" not in fase(*inicio, "Tudo", "O laudo sai pronto no campo. Você já conhece?", "Não", sou_ia, "Sim, quero marcar")
    assert "Nela" not in fase(*inicio, "Vc é uma IA")
    assert "Nela" not in fase(*inicio, "Vc é uma IA", sou_ia, "Obrigado", agendado={"quando": "terça", "canal": "ligacao"})
    assert "Nela" not in fase(*inicio, "Quero marcar", produto="programa_atlas")  # texto do Atlas espera aprovação


def test_promessa_de_retorno():
    from app.agente.guarda import prometeu_retorno
    for frase in ["Vou confirmar isso com o Marcos e te retorno.", "Boa pergunta! Isso eu vou verificar e te respondo.",
                  "Deixa eu confirmar essa parte e já te falo."]:
        assert prometeu_retorno(frase), frase
    for frase in ["Posso confirmar terça, às 15h?", "Vou confirmar o horário com ele.", "O contratante pode conferir pelo QR Code.",
                  "Ainda estou confirmando isso e te retorno."]:
        assert not prometeu_retorno(frase), frase
    from app.agente.guarda import retorno_em_primeira_pessoa
    assert retorno_em_primeira_pessoa("Vou confirmar isso com o Marcos e te retorno.", "Marcos") == "Vou confirmar isso e te retorno."
    assert retorno_em_primeira_pessoa("A conversa é com o Marcos.", "Marcos") == "A conversa é com o Marcos."


def test_oferta_de_horario_sem_a_frase_da_ligacao_e_completada():
    """A instrução falhou em parte das simulações: o código põe a frase depois da reação curta."""
    from app.agente import guarda
    frase = "Nela o Marcos te mostra como o laudo sai pronto ainda no campo."

    def completa(texto, ultima="Sim esta"):
        return guarda.com_frase_da_ligacao(texto, frase, [{"autor": "ia", "texto": "Tudo bem?"},
                                                          {"autor": "lead", "texto": ultima}], "axos_relatorios")

    assert completa("Ótimo, Paulo! Que tal segunda, às 10h, ou terça, às 15h?") == (
        f"Ótimo, Paulo! {frase} Que tal segunda, às 10h, ou terça, às 15h?")
    assert completa("Terça tem horário às 15h, no dia 29. Fica bom para você?") == (
        f"Ótimo! {frase} Terça tem horário às 15h, no dia 29. Fica bom para você?")
    assert completa("Hoje é véspera de Natal. Prefere segunda às 10h?").startswith(f"Ótimo! {frase} Hoje é")
    # se o texto já fala da ligação, a frase vem logo depois ("Quem é Marcos?", simulação de 24/12/2026)
    assert completa("Marcos é o vendedor, quem faz a ligação de 15 minutos. Prefere segunda às 10h?", "Quem é Marcos?") == (
        f"Marcos é o vendedor, quem faz a ligação de 15 minutos. {frase} Prefere segunda às 10h?")
    assert completa("Segunda às 10h, por ligação. Fica bom?") == f"Ótimo! {frase} Segunda às 10h, por ligação. Fica bom?"
    for igual in (f"Ótimo! {frase} Prefere segunda às 10h?", "Que bom! Fico à disposição."):
        assert completa(igual) == igual  # já tem a frase; não oferece horário
    for hora in ("Terça às 14:30", "Pode ser 14h"):  # quem já disse a hora só ouve a confirmação
        assert completa("Terça, 29/12, às 14h30. Posso confirmar?", hora) == "Terça, 29/12, às 14h30. Posso confirmar?"


def test_cumprimento_que_so_cita_o_produto_fica_na_cordialidade():
    """Marcos (24/12/2026), sobre "Bom dia Axos Relatórios": "Só cordialidade" (a IA já falava do laudo)."""
    from datetime import datetime
    from app.agente.guarda import assunto_puxado, cita_produto, puxa_assunto, so_cumprimenta
    from app.agente.nucleo import _system

    def lead(texto):
        return {"autor": "lead", "texto": texto}

    for produto, frases in {
        "axos_relatorios": ["Bom dia Axos Relatórios", "Axos Relatórios, bom dia!", "Oi, Marcos da Axos Relatórios, tudo bem?",
                            "Boa tarde pessoal da Axos", "Olá Axos Relatórios", "Bom dia Relatórios Axos"],
        "programa_atlas": ["Bom dia Programa Atlas", "Oi Marcos, do Programa Atlas!", "Boa noite, Atlas"],
    }.items():
        for frase in frases:
            assert so_cumprimenta(frase) and not puxa_assunto(frase, produto), frase
            assert not assunto_puxado([lead(frase)], produto) and not cita_produto([lead(frase)], produto), frase
            fase = _system({"produto": produto, "objetivo": "marcar"}, {}, datetime(2026, 12, 28, 9, 0),
                           historico=[lead(frase)], nome_perguntado=False)[1]["text"]
            assert "só cordialidade" in fase and "assunto profissional" not in fase, frase
    # com pergunta ou assunto junto, continua valendo como assunto puxado
    for frase in ["Bom dia, o que é a Axos Relatórios?", "Oi, quero saber do Axos Relatórios", "Axos Relatórios?",
                  "Bom dia Axos Relatórios, como funciona?", "Bom dia, já conheço o Axos Relatórios"]:
        assert puxa_assunto(frase, "axos_relatorios"), frase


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
    assert any("cordialidade" in e for e in problemas(final_perdido, ATLAS, respondendo_assunto=True))
    assert problemas("Prazer, James! Tudo bem por aí?", ATLAS) == []  # ainda conhecendo a pessoa
    assert problemas("Boa noite, Maria! Tudo bem por aí?", ATLAS) == []  # cumprimento no meio da conversa passa
    assert problemas("Hoje, como vocês guardam o histórico de manutenção?", ATLAS, respondendo_assunto=True) == []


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


def test_primeira_mensagem_variada_e_so_cordialidade():
    """Marcos (24/12/2026, "Pode fazer"): a mesma abertura para muitos números aumenta o risco de bloqueio do chip."""
    from collections import deque
    from datetime import datetime
    from app.agente import guarda
    from app.agente.abertura import aberturas, sortear
    for produto, nome in (("programa_atlas", "o Marcos, do Programa Atlas."), ("axos_relatorios", "o Marcos, da Axos Relatórios.")):
        for hora, saudacao in ((9, "bom dia!"), (15, "boa tarde!"), (19, "boa noite!")):
            momento = datetime(2026, 12, 28, hora, 0)
            todas = aberturas(produto, momento)
            assert len(set(todas)) == len(todas) == 54
            for fala in todas:
                assert nome in fala and saudacao in fala.lower() and len(fala) <= 110
                assert guarda.pergunta_nome(fala) and guarda.problemas(fala, {"produto": produto}, primeira=True) == []
                conversa = [{"autor": "ia", "texto": fala}]
                assert guarda.perguntou_nome(conversa) and not guarda.nome_usado_recentemente(conversa)
                assert not guarda.falou_do_produto(conversa, produto) and not guarda.convidou_para_conversa(conversa)
                assert not guarda.perguntou_se_conhece(conversa) and not guarda.assunto_puxado(conversa, produto)
        ultimas = deque(maxlen=40)
        for _ in range(200):
            nova = sortear(produto, momento, ultimas)
            assert nova not in ultimas
            ultimas.append(nova)


def test_apresentacao_de_cada_produto():
    """Marcos (22/12/2026): nas Marinas, "Marcos, do Programa Atlas"; no Axos Relatórios, "Marcos, da Axos Relatórios" (24/12)."""
    from app.agente import guarda
    from app.agente.prompt import bloco_fixo
    atlas = bloco_fixo({"produto": "programa_atlas", "objetivo": "marcar"})
    axos = bloco_fixo({"produto": "axos_relatorios", "objetivo": "marcar"})
    assert "Aqui é o Marcos, do Programa Atlas" in atlas and "Marcos, da Axos Hub" not in atlas
    assert "Aqui é o Marcos, da Axos Relatórios" in axos and "Programa Atlas" not in axos and "Axos Hub" not in axos
    assert "ferramenta própria da Axos Relatórios" in axos
    fala = "Bom dia! Aqui é o Marcos, da Axos Relatórios. Com quem eu falo?"
    assert guarda.problemas(fala, {"produto": "axos_relatorios"}, primeira=True) == []
    assert not guarda.nome_usado_recentemente([{"autor": "ia", "texto": fala}])
    fala = "Boa noite! Aqui é o Marcos, do Programa Atlas. Com quem eu falo?"
    assert guarda.problemas(fala, {"produto": "programa_atlas"}, primeira=True) == []
    assert not guarda.nome_usado_recentemente([{"autor": "ia", "texto": fala}])


def test_o_que_e_o_programa_atlas_tem_resposta_pronta():
    from app.agente.guarda import pergunta_o_que_e, problemas
    from app.agente.prompt import _fase
    for t in ["O que é o Programa Atlas?", "Não conheço não. Do que se trata?", "vc pode me falar dele e para que serve?",
              "me explica sobre o programa atlas", "O que é isso?", "quero saber sobre o programa atlas"]:
        assert pergunta_o_que_e(t), t
    for t in ["Não conheço", "Tem site?", "Quanto custa?", "Sou da Marina Prata", "Em que posso ajudar?",
              "O que é preciso para começar?", "Vou falar do barco com meu sócio"]:
        assert not pergunta_o_que_e(t), t
    base = dict(assunto_puxado=True, nome_perguntado=True, site="https://yachtsatlas.online", site_enviado=False,
                puxou_agora=True, perguntou_conhece=True, cumprimentou=False, cita=False, o_que_e=True)
    assert "Use a resposta pronta do playbook" in _fase(3, produto="programa_atlas", **base)
    assert "Use a resposta pronta do playbook" in _fase(3, produto="axos_relatorios", **base)
    # chegou perguntando, sem apresentação: apresenta-se e pergunta o nome, como antes
    assert "resposta pronta" not in _fase(0, produto="programa_atlas", **{**base, "nome_perguntado": False})
    # o texto aprovado do roteiro passa pelos guardrails como está
    from pathlib import Path
    roteiro = (Path(__file__).parents[2] / "docs/roteiros/programa-atlas.txt").read_text(encoding="utf-8")
    pronta = roteiro.split('não conhece)\n"')[1].split('"\n')[0]
    assert pronta.startswith("O Programa Atlas foi desenvolvido") and pronta.endswith("concorda?")
    assert problemas(pronta, {"produto": "programa_atlas"}, ja_perguntou_nome=True, respondendo_assunto=True,
                     gestao_liberada=False) == []


def test_o_que_e_o_axos_relatorios_tem_resposta_pronta():
    # Marcos, 24/12/2026: o texto é dele, com o Programa Atlas de base
    from pathlib import Path
    from app.agente.guarda import pergunta_o_que_e, problemas
    for t in ["O que é o Axos Relatórios?", "o que e axos", "me fala do Axos Relatórios", "O que é o Relatórios Axos?",
              "Do que se trata?", "quero saber sobre o axos", "O que é a Axos Relatórios?", "me fala da Axos Relatórios",
              "Me fale sobre a o Relatório Axos", "O que são os Relatórios Axos?", "fale mais dos Relatórios Axos"]:
        assert pergunta_o_que_e(t), t
    for t in ["O que é a Axos Hub?", "o que é axos hub", "Vou mandar o relatório hoje", "Tem site?",
              "Fazemos ultrassom e LP"]:
        assert not pergunta_o_que_e(t), t
    roteiro = (Path(__file__).parents[2] / "docs/roteiros/axos-relatorios.txt").read_text(encoding="utf-8")
    pronta = roteiro.split('não conhece)\n"')[1].split('"\n')[0]
    assert pronta.startswith("O Axos Relatórios foi desenvolvido") and pronta.endswith("modelo moderno, concorda?")
    assert "banco de dados com criptografia" in pronta and "QR Code" in pronta
    assert problemas(pronta, {"produto": "axos_relatorios", "roteiro": roteiro}, ja_perguntou_nome=True,
                     respondendo_assunto=True, gestao_liberada=False) == []


def test_respostas_de_certificacao_passam_pelos_guardrails():
    # Marcos, 25/12/2026: material de certificação, com respostas prontas
    import re
    from pathlib import Path
    from app.agente.guarda import problemas
    roteiro = (Path(__file__).parents[2] / "docs/roteiros/axos-relatorios.txt").read_text(encoding="utf-8")
    secao = roteiro.split("CERTIFICAÇÃO, NORMAS E SEGURANÇA")[1].split("OBJEÇÕES")[0]
    linhas = secao.split("Respostas prontas:")[1].split("Passe para a equipe:")[0].strip().splitlines()
    respostas = [max(re.findall(r'"([^"]+)"', linha), key=len) for linha in linhas]
    assert len(respostas) == 11
    campanha = {"produto": "axos_relatorios", "roteiro": roteiro, "site_url": "https://axosrelatorios.com"}
    for r in [*respostas, "Isso é com a equipe, pelo suporte@axosrelatorios.com."]:
        assert problemas(r, campanha, ja_perguntou_nome=True, respondendo_assunto=True, gestao_liberada=False) == [], r
    assert respostas[0].startswith("Hoje, não.")
    assert "já está toda pronta para as futuras certificações" not in roteiro


def test_nao_se_corrige_no_meio_da_mensagem_nem_troca_a_norma():
    # simulação de 26/12/2026
    from app.agente.guarda import problemas
    axos = {"produto": "axos_relatorios"}
    erros = problemas("Estamos preparando nosso sistema de gestão com base na ISO 9001 e na ISO 9712... perdão, na ISO/IEC "
                      "27001 e na ISO 9001.", axos)
    assert any("se corrige" in e for e in erros) and any("troca a norma" in e for e in erros)
    for t in ["Atendemos 15, ou melhor, 16 métodos.", "É na ISO 9712... Desculpa, na 27001.", "São 15 métodos. Perdão, são 16.",
              "Nosso sistema de gestão segue a ISO 9712."]:
        assert problemas(t, axos), t
    for t in ["Peço perdão pelo incômodo, Henrique.", "Entendido, Henrique, me desculpa pelo incômodo.",
              "Perdão pela demora! Vou confirmar isso e te retorno.", "Isso quer dizer que o laudo não muda.",
              "O sistema de gestão se baseia na ISO/IEC 27001 e na ISO 9001. O inspetor tem a ISO 9712.",
              "Nosso sistema de gestão está em preparação, e o certificado do inspetor é o da ISO 9712.",
              "Hoje, não... mas o laudo já sai com QR Code."]:
        assert problemas(t, axos) == [], t


def test_faz_sentido_nao_se_repete_na_conversa():
    from app.agente.guarda import sem_fecho_repetido
    antes = [{"autor": "ia", "texto": "Sim, serve. Faz sentido para a operação de vocês?"}, {"autor": "lead", "texto": "Sim"}]
    texto = "Não temos data para prometer. Isso faz sentido para vocês?"
    assert sem_fecho_repetido(texto, antes) == "Não temos data para prometer."
    assert sem_fecho_repetido(texto, []) == texto  # a primeira vez pode
    assert sem_fecho_repetido(texto, [{"autor": "lead", "texto": "Faz sentido?"}]) == texto  # quem disse foi o contato
    for outro in ["Faz sentido para vocês?", "Não temos data. O seu contrato pede essa norma?", "Faz sentido sim! Te mostro como?"]:
        assert sem_fecho_repetido(outro, antes) == outro


def test_pergunta_que_a_pessoa_nao_respondeu_nao_se_repete_na_hora():
    # simulação de 26/12/2026: "Quais métodos de ensaio vocês fazem hoje?" saiu em quatro respostas seguidas
    from app.agente.guarda import sem_fecho_repetido
    ia, lead = (lambda t: {"autor": "ia", "texto": t}), (lambda t: {"autor": "lead", "texto": t})
    antes = [ia("Não. A certificação é da sua empresa. Vocês fazem quais métodos de ensaio hoje?"), lead("E a LGPD?")]
    assert sem_fecho_repetido("Não temos selo de LGPD. Quais métodos de ensaio vocês fazem hoje?", antes) == "Não temos selo de LGPD."
    assert sem_fecho_repetido("Não temos selo de LGPD. Quantos inspetores emitem laudo aí?", antes).endswith("laudo aí?")
    papel = [ia("Ninguém garante isso. Hoje vocês fazem o laudo em papel, planilha ou Word?"), lead("E a LGPD?")]
    assert sem_fecho_repetido("Temos política. Como vocês fazem o laudo hoje, em papel, planilha ou Word?", papel) == "Temos política."
    for sem_sinal in ["serve pra nr13", "da pra alterar o laudo depois", "como o contratante confere", "e quando sai", "vcs tem iso"]:
        assert sem_fecho_repetido("Sim. Quais métodos de ensaio vocês fazem hoje?", [antes[0], lead(sem_sinal)]) == "Sim.", sem_sinal
    # a pessoa não perguntou nada: a pergunta pode voltar, senão a conversa morre
    for resposta in ["Entendi", "legal", "a gente usa word", "ta bom"]:
        assert sem_fecho_repetido("Legal! Quais métodos de ensaio vocês fazem hoje?", [antes[0], lead(resposta)]).endswith("hoje?")
    # oferta de horário não é repetição, e a pergunta antiga pode voltar mais adiante
    hora = [ia("Te mostro em 15 minutos. Prefere segunda às 10h ou terça às 15h?"), lead("É por vídeo?")]
    assert sem_fecho_repetido("Pode ser. Prefere segunda às 10h ou terça às 15h?", hora).endswith("15h?")
    longe = [antes[0], lead("a?"), ia("b."), lead("c?"), ia("d."), lead("e?"), ia("f."), lead("g?")]
    assert sem_fecho_repetido("Sim. Quais métodos de ensaio vocês fazem hoje?", longe).endswith("hoje?")


def test_nome_nao_se_repete_em_mensagens_seguidas():
    from app.agente.guarda import sem_nome_repetido
    ia, lead = (lambda t: {"autor": "ia", "texto": t}), (lambda t: {"autor": "lead", "texto": t})
    antes = [ia("Com quem eu falo?"), lead("henrique, uso word"), ia("Não temos data, Henrique."), lead("Serve pra NR-13?")]
    for frase, certo in [("Serve sim, Henrique, para registrar.", "Serve sim, para registrar."), ("Sim, Henrique. Os dados sobem.", "Sim. Os dados sobem."),
                         ("Isso é com a equipe, Henrique: vou confirmar.", "Isso é com a equipe: vou confirmar."),
                         ("Henrique, os dados sobem sozinhos.", "Os dados sobem sozinhos."), ("Boa pergunta, Henrique!", "Boa pergunta!"),
                         # estes ficam
                         ("Boa noite, Henrique! Podemos continuar?", None), ("Prazer, Henrique!", None),
                         ("Você já conhece o Axos Relatórios, Henrique?", None), ("Fazem em papel, planilha, Word?", None),
                         ("O Henrique da qualidade confere.", None)]:
        assert sem_nome_repetido(frase, antes) == (certo or frase), frase
    # saiu há três mensagens: pode voltar; nome que a pessoa não disse: não mexe
    longe = [*antes[:3], lead("a"), ia("b."), lead("c"), ia("d."), lead("e")]
    assert sem_nome_repetido("Sim, Henrique.", longe) == "Sim, Henrique."
    assert sem_nome_repetido("Sim, Paulo.", [ia("Certo, Paulo."), lead("ok")]) == "Sim, Paulo."
    word = [ia("Usam papel, planilha, Word?"), lead("word"), ia("Certo, Word."), lead("sim")]
    assert sem_nome_repetido("Vocês usam papel, Word.", word) == "Vocês usam papel, Word."


def test_pergunta_de_lgpd_sobre_o_produto_nao_e_pedido_de_saida():
    from app.agente.prompt import bloco_fixo
    texto = bloco_fixo({"produto": "axos_relatorios", "objetivo": "marcar 15 minutos", "roteiro": "x"})
    assert "Perguntar como o Axos Relatórios trata a LGPD" in texto and "não pedido de saída" in texto


def test_nao_comenta_transferencia_com_o_contato():
    from app.agente.guarda import problemas
    assert problemas("Entendi que a transferência foi acionada por engano, sigo com você.", {"produto": "programa_atlas"})
    assert not problemas("A transferência de propriedade do barco entra no histórico.", {"produto": "programa_atlas"})


def test_pergunta_se_conhece_com_o_nome_e_resposta_pronta_no_nao_conheco():
    """Marcos (22/12/2026): "você já conhece o Programa Atlas, João?" provoca a resposta pronta."""
    from datetime import datetime
    from app.agente.guarda import respondeu_que_nao_conhece
    from app.agente.nucleo import _system
    ia = lambda t: {"autor": "ia", "direcao": "saida", "texto": t}
    lead = lambda t: {"autor": "lead", "direcao": "entrada", "texto": t}
    inicio = [lead("Boa noite"), ia("Boa noite! Aqui é o Marcos, do Programa Atlas. Com quem eu falo?"), lead("Sérgio"),
              ia("Prazer, Sérgio! Tudo bem por aí?"), lead("Tudo certo")]
    camp = {"produto": "programa_atlas", "objetivo": "marcar", "site_url": "https://yachtsatlas.online"}
    fase = lambda h: _system(camp, {}, datetime(2026, 12, 22, 20, 0), None, h, True)[1]["text"]
    assert "com o nome da pessoa no lugar" in fase(inicio) and "não use o nome" not in fase(inicio)
    pergunta = ia("Que bom! Você já conhece o Programa Atlas, Sérgio?")
    for nao in ("Não", "Não conheço não", "Nunca ouvi falar", "Ainda não", "É a primeira vez que ouço"):
        assert respondeu_que_nao_conhece([*inicio, pergunta, lead(nao)]), nao
        assert "Use a resposta pronta do playbook" in fase([*inicio, pergunta, lead(nao)])
    for sim in ("Já ouvi falar", "Conheço sim", "Sim, vi no Instagram"):
        assert not respondeu_que_nao_conhece([*inicio, pergunta, lead(sim)]), sim
    assert not respondeu_que_nao_conhece([*inicio[:-1], lead("Não muito bem")])  # a pergunta era outra


def _laudos(resposta_do_contato, pergunta="Quantos laudos vocês emitem, mais ou menos?"):
    from app.agente.guarda import quantidades_do_contato
    return quantidades_do_contato([{"autor": "ia", "texto": pergunta}, {"autor": "lead", "texto": resposta_do_contato}],
                                  "axos_relatorios")


def test_quantidade_de_laudos_nao_e_preco():
    # 22/12/2026: "uns 30 por mês", falando de laudos, parava a conversa e passava para o Marcos
    assert problemas("Uns 30 por mês já é bastante coisa!", AXOS, quantidades=_laudos("uns 30 por mês")) == []
    assert problemas("Entendi, 40/mês.", AXOS, quantidades=_laudos("30 a 40")) == []
    assert problemas("Boa, 1.200 por mês é volume!", AXOS, quantidades=_laudos("fazemos 1.200 laudos", "Oi")) == []


@pytest.mark.parametrize("texto, contato, pergunta", [
    ("Uns 30 por mês já é bastante!", "bastante", "Quantos laudos por mês?"),        # a pessoa não disse 30
    ("O plano sai 147 por mês.", "uns 30", "Quantos laudos por mês?"),
    ("Com 30 laudos, fica por 397 por mês.", "uns 30", "Quantos laudos por mês?"),
    ("Isso, 147 por mês.", "O plano é 147?", "Quantos laudos por mês?"),              # a pessoa falou de dinheiro
    ("Isso, 147 por mês.", "147?", "Já viu o site?"),                                # ninguém falava de laudos
    ("São 30 reais.", "uns 30", "Quantos laudos por mês?"),
    ("O plano é 30 por mês.", "uns 30", "Quantos laudos por mês?"),
])
def test_valor_continua_barrado_no_axos(texto, contato, pergunta):
    assert any("preço" in e for e in problemas(texto, AXOS, quantidades=_laudos(contato, pergunta)))


def test_no_atlas_a_trava_de_preco_nao_muda():
    from app.agente.guarda import quantidades_do_contato
    conversa = [{"autor": "ia", "texto": "Quantos laudos?"}, {"autor": "lead", "texto": "uns 30 laudos"}]
    assert not quantidades_do_contato(conversa, "programa_atlas")


@pytest.mark.parametrize("hora, minuto, certa", [(9, 7, "Bom dia"), (11, 26, "Bom dia"), (12, 0, "Boa tarde"),
                                                 (17, 59, "Boa tarde"), (18, 0, "Boa noite")])
def test_saudacao_da_abertura_sai_do_relogio(hora, minuto, certa):
    from datetime import datetime

    from app.agente.guarda import acertar_saudacao
    momento = datetime(2026, 12, 23, hora, minuto)
    for escrita in ("Bom dia", "Boa tarde", "Boa noite"):
        assert acertar_saudacao(f"{escrita}! Aqui é o Marcos.", momento) == f"{certa}! Aqui é o Marcos."
    assert acertar_saudacao("Oi, boa noite! Aqui é o Marcos.", momento) == f"Oi, {certa.lower()}! Aqui é o Marcos."
    assert acertar_saudacao("Oi! Com quem eu falo?", momento) == "Oi! Com quem eu falo?"


def test_contato_pergunta_quem_e():
    from app.agente.guarda import pergunta_quem_e, sem_pergunta_do_nome
    for t in ["Bom dia, quem é?", "Quem é", "quem fala?", "Quem tá falando?", "vc é quem?", "com quem falo?", "Oi, qual seu nome?",
              "É de onde?", "de onde fala?", "Quem é você?", "quem seria?"]:
        assert pergunta_quem_e(t), t
    for t in ["Quem é o responsável não está", "Quem decide é o dono", "Aqui é o Carlos", "Sou de Ubatuba",
              "Quem emite o laudo sou eu", "Tudo bem e você?"]:
        assert not pergunta_quem_e(t), t
    assert sem_pergunta_do_nome("Aqui é o Marcos, da Axos Hub! Tudo bem? Com quem eu falo?") == "Aqui é o Marcos, da Axos Hub! Tudo bem?"
    assert sem_pergunta_do_nome("Com quem eu falo?") == ""
