import json

import httpx

from app.whatsapp.evolution import Evolution


def _evolution(chamadas, falhar_presenca=False):
    def responder(req: httpx.Request):
        chamadas.append((req.url.raw_path.decode(), json.loads(req.content or b"{}")))
        if falhar_presenca and "sendPresence" in req.url.path:
            return httpx.Response(500)
        return httpx.Response(200, json={"key": {"id": "ABC"}})

    e = Evolution("https://evo.teste", "chave")
    e._http = httpx.AsyncClient(base_url="https://evo.teste", transport=httpx.MockTransport(responder))
    return e


async def test_digitando_aparece_antes_do_texto():
    chamadas = []
    e = _evolution(chamadas)
    assert await e.enviar_texto("Marcos | PROGRAMA ATLAS", "+5512978138934", "Oi!", 5000) == "ABC"
    # offline logo antes do "digitando...", para o número (teste ao vivo de 21/12/2026)
    assert chamadas[0][0] == "/chat/sendPresence/Marcos%20%7C%20PROGRAMA%20ATLAS"
    assert chamadas[0][1] == {"number": "5512978138934", "presence": "unavailable", "delay": 0}
    assert chamadas[1][1] == {"number": "5512978138934", "presence": "composing", "delay": 5000}
    assert chamadas[2][0].startswith("/message/sendText/")
    assert "delay" not in chamadas[2][1]


async def test_audio_mostra_gravando():
    chamadas = []
    e = _evolution(chamadas)
    await e.enviar_midia("inst", "+5512978138934", "audio", "https://x/a.ogg", "a.ogg", "audio/ogg")
    assert [c[1]["presence"] for c in chamadas[:2]] == ["unavailable", "recording"]
    assert 2000 <= chamadas[1][1]["delay"] <= 5000
    assert chamadas[2][0] == "/message/sendWhatsAppAudio/inst"


async def test_falha_na_presenca_nao_impede_o_envio():
    chamadas = []
    e = _evolution(chamadas, falhar_presenca=True)
    assert await e.enviar_texto("inst", "+5512978138934", "Oi!", 4000) == "ABC"


async def test_sem_digitando_vai_direto_para_o_texto():
    chamadas = []
    e = _evolution(chamadas)
    await e.enviar_texto("inst", "+5512978138934", "Oi!", 0)
    assert [c[0] for c in chamadas] == ["/message/sendText/inst"]


def test_webhook_de_contato_lid_usa_o_numero_do_campo_alternativo():
    from app.whatsapp.evolution import interpretar_webhook

    def evento(chave):
        return {"event": "messages.upsert", "instance": "inst",
                "data": {"key": {"id": "X1", "fromMe": False, **chave}, "pushName": "Juliana",
                         "message": {"conversation": "Oi"}}}

    trocado = interpretar_webhook(evento({"remoteJid": "5512978138934@s.whatsapp.net",
                                          "remoteJidAlt": "5512978138934@s.whatsapp.net"}))
    sem_troca = interpretar_webhook(evento({"remoteJid": "57716391309546@lid",
                                            "remoteJidAlt": "5512978138934@s.whatsapp.net"}))
    sem_numero = interpretar_webhook(evento({"remoteJid": "57716391309546@lid"}))
    grupo = interpretar_webhook(evento({"remoteJid": "1203630@g.us"}))
    assert [m.telefone for m in trocado] == ["+5512978138934"]
    assert [m.telefone for m in sem_troca] == ["+5512978138934"]
    assert sem_numero == [] and grupo == []
