"""O backend entrega as telas do painel no Docker da raiz (um serviço só)."""

import httpx
import pytest

from app.config import config
from app.main import app, painel


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    raiz = tmp_path / "painel"
    (raiz / "assets").mkdir(parents=True)
    (raiz / "index.html").write_text("<!doctype html><title>Prospector</title>", encoding="utf-8")
    (raiz / "assets" / "app-123.js").write_text("console.log(1)", encoding="utf-8")
    (raiz / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "segredo.txt").write_text("não pode sair", encoding="utf-8")
    monkeypatch.setattr(config(), "painel_dir", str(raiz))
    return raiz


def cliente():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste")


async def test_telas_e_rotas_do_react(pasta):
    async with cliente() as cli:
        inicio = await cli.get("/")
        rota = await cli.get("/campanhas/abc?aba=midias")
        arquivo = await cli.get("/assets/app-123.js")
        icone = await cli.get("/favicon.svg")
    assert inicio.status_code == 200 and "Prospector" in inicio.text
    assert inicio.headers["cache-control"] == "no-cache"
    assert inicio.headers["x-frame-options"] == "DENY" and inicio.headers["x-content-type-options"] == "nosniff"
    assert rota.status_code == 200 and "Prospector" in rota.text
    assert arquivo.status_code == 200 and "immutable" in arquivo.headers["cache-control"]
    assert icone.status_code == 200 and icone.text == "<svg/>"


async def test_api_e_arquivo_que_falta_dao_404(pasta):
    async with cliente() as cli:
        assert (await cli.get("/assets/nao-existe.js")).status_code == 404
        assert (await cli.get("/api/nao-existe")).status_code == 404
        assert (await cli.get("/webhook/qualquer")).status_code == 404
        saude = await cli.get("/saude")
    assert saude.status_code == 200 and saude.json()["ok"] is True


async def test_nao_sai_da_pasta_do_painel(pasta):
    resposta = await painel("../segredo.txt")
    assert str(resposta.path) == str(pasta.resolve() / "index.html")


async def test_sem_pasta_so_a_api(monkeypatch):
    monkeypatch.setattr(config(), "painel_dir", "")
    async with cliente() as cli:
        assert (await cli.get("/")).status_code == 404
