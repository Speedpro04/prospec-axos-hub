from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.agente.nucleo import limpar_texto, montar_mensagens
from app.agente.prompt import bloco_fixo
from app.horario import dentro_da_janela
from app.telefone import normalizar
from app.whatsapp.evolution import interpretar_webhook

SP = ZoneInfo("America/Sao_Paulo")
CAMPANHA = {"janela_inicio": "09:00", "janela_fim": "18:00",
            "pausa_almoco_inicio": "12:00", "pausa_almoco_fim": "14:00"}


@pytest.mark.parametrize("bruto,esperado", [
    ("(12) 99999-0000", "+5512999990000"),
    ("12999990000", "+5512999990000"),
    ("+55 12 99999-0000", "+5512999990000"),
    ("5512999990000@s.whatsapp.net", "+5512999990000"),
    ("1233334444", "+551233334444"),
    ("999", None),
    ("", None),
    ("+1 415 555 0100", "+14155550100"),
])
def test_normalizar(bruto, esperado):
    assert normalizar(bruto) == esperado


@pytest.mark.parametrize("quando,dentro", [
    (datetime(2026, 12, 16, 10, 0, tzinfo=SP), True),    # quarta, manhã
    (datetime(2026, 12, 16, 12, 30, tzinfo=SP), False),  # almoço
    (datetime(2026, 12, 16, 18, 0, tzinfo=SP), False),   # fim da janela
    (datetime(2026, 12, 16, 8, 59, tzinfo=SP), False),
    (datetime(2026, 12, 19, 10, 0, tzinfo=SP), False),   # sábado
])
def test_janela(quando, dentro):
    assert dentro_da_janela(quando, CAMPANHA) is dentro


def test_webhook_texto_e_filtros():
    base = {"event": "messages.upsert", "instance": "atlas"}
    msgs = interpretar_webhook({**base, "data": {
        "key": {"remoteJid": "5512999990000@s.whatsapp.net", "fromMe": False, "id": "ABC"},
        "pushName": "Carlos", "message": {"conversation": " Oi, tudo bem? "}}})
    assert len(msgs) == 1
    assert msgs[0].telefone == "+5512999990000" and msgs[0].texto == "Oi, tudo bem?" and not msgs[0].de_mim
    grupo = {**base, "data": {"key": {"remoteJid": "123@g.us", "id": "X"}, "message": {"conversation": "oi"}}}
    assert interpretar_webhook(grupo) == []
    assert interpretar_webhook({"event": "connection.update", "data": {}}) == []
    audio = interpretar_webhook({**base, "event": "MESSAGES_UPSERT", "data": {
        "key": {"remoteJid": "5512999990000@s.whatsapp.net", "id": "Y"}, "message": {"audioMessage": {}}}})
    assert audio[0].texto.startswith("[o contato enviou um áudio")


def test_montar_mensagens_comeca_com_user_e_alterna():
    hist = [
        {"direcao": "saida", "autor": "ia", "texto": "Oi, Carlos?"},
        {"direcao": "entrada", "autor": "lead", "texto": "Oi"},
        {"direcao": "entrada", "autor": "lead", "texto": "quem é?"},
        {"direcao": "saida", "autor": "humano", "texto": "Sou o Marcos"},
    ]
    msgs = montar_mensagens(hist)
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[2]["content"] == "Oi\nquem é?"
    assert msgs[3]["content"].startswith("[Marcos escreveu]")


def test_limpar_markdown():
    assert limpar_texto("**Oi**, tudo bem?\n- item") == "Oi, tudo bem?\nitem"


def test_prompt_programa_atlas():
    texto = bloco_fixo({"produto": "programa_atlas", "objetivo": "call", "site_url": "https://yachtsatlas.online",
                        "nome_atendente": "assistente do Marcos", "roteiro": "x"})
    assert "Programa Atlas" in texto and 'Nunca escreva "Yachts Atlas"' in texto
    assert "https://yachtsatlas.online" in texto
    assert "Este número trata só do Programa Atlas" in texto
    assert "US, LP, PM, Data Book" in texto


def test_prompt_axos_relatorios_isola_escopo():
    texto = bloco_fixo({"produto": "axos_relatorios", "objetivo": "demo", "site_url": None,
                        "nome_atendente": "assistente do Marcos", "roteiro": "x"})
    assert "Este número trata só do Axos Relatórios" in texto
    assert "Data Book): são de outro produto" not in texto
