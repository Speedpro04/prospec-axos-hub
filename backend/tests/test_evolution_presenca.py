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
    assert chamadas[0][0] == "/chat/sendPresence/Marcos%20%7C%20PROGRAMA%20ATLAS"
    assert chamadas[0][1] == {"number": "5512978138934", "presence": "composing", "delay": 5000}
    assert chamadas[1][0].startswith("/message/sendText/")


async def test_audio_mostra_gravando():
    chamadas = []
    e = _evolution(chamadas)
    await e.enviar_midia("inst", "+5512978138934", "audio", "https://x/a.ogg", "a.ogg", "audio/ogg")
    assert chamadas[0][1]["presence"] == "recording"
    assert chamadas[1][0] == "/message/sendWhatsAppAudio/inst"


async def test_falha_na_presenca_nao_impede_o_envio():
    chamadas = []
    e = _evolution(chamadas, falhar_presenca=True)
    assert await e.enviar_texto("inst", "+5512978138934", "Oi!", 4000) == "ABC"
