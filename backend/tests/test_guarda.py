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
