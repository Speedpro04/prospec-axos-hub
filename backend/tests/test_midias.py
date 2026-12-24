"""Mídias da campanha: conferência do arquivo, aba Mídias, envio pela IA na conversa e rotas."""

from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.agente.nucleo import Agente
from app.auth_painel import exigir_operador
from app.main import app
from app.repo import RepoMemoria
from app.servicos import midias
from app.servicos.painel import AcaoNegada
from app.servicos.simulacao import simular
from app.whatsapp.base import EnvioBloqueado, MensagemRecebida, ProviderProtegido
from tests.conftest import TESTE
from tests.fakes import ClaudeFalso, EvolutionFalsa, ferramenta, resposta, texto

SP = ZoneInfo("America/Sao_Paulo")
PDF = b"%PDF-1.7\n" + b"x" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 200
MP4 = b"\x00\x00\x00\x18ftypisom" + b"x" * 200


def recebida(t, id_, de_mim=False):
    return MensagemRecebida(telefone=TESTE, texto=t, evolution_id=id_, de_mim=de_mim, instancia="teste")


@pytest.mark.parametrize("dados, nome, esperado", [
    (b"\xff\xd8\xff\xe0" + b"x" * 20, "foto.jpeg", ("imagem", "image/jpeg", "jpg")),
    (PNG, "a.png", ("imagem", "image/png", "png")),
    (PDF, "apresentacao.pdf", ("documento", "application/pdf", "pdf")),
    (b"OggS" + b"x" * 20, "voz.ogg", ("audio", "audio/ogg", "ogg")),
    (b"ID3" + b"x" * 20, "a.mp3", ("audio", "audio/mpeg", "mp3")),
    (b"\xff\xfb\x90" + b"x" * 20, "sem_id3.mp3", ("audio", "audio/mpeg", "mp3")),
    (b"\x00\x00\x00\x20ftypM4A " + b"x" * 20, "a.m4a", ("audio", "audio/mp4", "m4a")),
    (b"\x00\x00\x00\x20ftypisom" + b"x" * 20, "gravado.m4a", ("audio", "audio/mp4", "m4a")),
    (MP4, "video.mp4", ("video", "video/mp4", "mp4")),
])
def test_identifica_pelo_conteudo(dados, nome, esperado):
    assert midias.identificar(dados, nome) == esperado


def test_recusa_arquivo_renomeado_e_mov():
    with pytest.raises(AcaoNegada, match="não é aceito"):
        midias.identificar(b"isto e um texto qualquer", "contrato.pdf")
    with pytest.raises(AcaoNegada, match="MP4"):
        midias.identificar(b"\x00\x00\x00\x14ftypqt  " + b"x" * 20, "iphone.mov")


def test_limpa_nome():
    assert midias.limpar_nome("C:\\Users\\x\\Apresentação\u0000 Atlas.pdf") == "Apresentação Atlas.pdf"
    assert len(midias.limpar_nome("a" * 300)) == 120


async def test_enviar_editar_e_apagar():
    repo = RepoMemoria()
    c = repo.nova_campanha()
    m = await midias.enviar(repo, c["id"], PDF, "Apresentação Atlas.pdf", "quando pedirem material", "x.pdf")
    assert m["tipo"] == "documento" and m["nome"] == "Apresentação Atlas" and m["tamanho_bytes"] == len(PDF)
    assert m["caminho"] == f"{c['id']}/{m['id']}.pdf" and repo.arquivos[m["caminho"]] == (PDF, "application/pdf")

    with pytest.raises(AcaoNegada, match="quando a IA"):
        await midias.enviar(repo, c["id"], PDF, "Outro", "oi")
    with pytest.raises(AcaoNegada, match="5 MB"):
        await midias.enviar(repo, c["id"], PNG + b"x" * (5 * midias.MB), "Foto", "quando pedirem fotos")
    with pytest.raises(AcaoNegada, match="vazio"):
        await midias.enviar(repo, c["id"], b"", "Foto", "quando pedirem fotos")

    editada = await midias.editar(repo, m["id"], "  Apresentação   2026 ", None)
    assert editada["nome"] == "Apresentação 2026" and editada["quando_usar"] == "quando pedirem material"

    conversa = await repo.obter_ou_criar_conversa(repo.novo_lead(c["id"], TESTE)["id"])
    await repo.inserir_mensagem(conversa["id"], "saida", "ia", "[arquivo enviado]", midia_id=m["id"])
    assert await midias.apagar(repo, m["id"]) == {"ok": True}
    assert repo.arquivos == {} and repo.tabela_midias == {}
    assert repo.mensagens[0]["midia_id"] is None  # a mensagem fica, sem o anexo


async def test_limite_de_arquivos_por_campanha():
    repo = RepoMemoria()
    c = repo.nova_campanha()
    for i in range(midias.MAX_POR_CAMPANHA):
        await midias.enviar(repo, c["id"], PDF, f"Arquivo {i}", "quando pedirem material")
    with pytest.raises(AcaoNegada, match="10 arquivos"):
        await midias.enviar(repo, c["id"], PDF, "Mais um", "quando pedirem material")


async def test_ia_envia_o_arquivo_depois_do_texto_e_nao_repete(montar):
    repo, evo, claude, at, camp = montar()
    m = await midias.enviar(repo, camp["id"], PDF, "Apresentação Atlas", "quando pedirem material")
    lead = repo.novo_lead(camp["id"], TESTE, status="abordado")
    claude._fila += [
        resposta(ferramenta("enviar_midia", {"midia": m["id"]})),
        resposta(texto("Te mando a apresentação.")),
    ]

    await at.receber(recebida("Tem algum material?", "E1"))
    await at.aguardar_pendentes()

    para_lead = [e for e in evo.enviadas if e["telefone"] == TESTE]
    assert para_lead[0]["texto"] == "Te mando a apresentação."
    arquivo = para_lead[1]
    assert arquivo["midia"] == "documento" and arquivo["nome_arquivo"] == "Apresentação Atlas.pdf"
    assert arquivo["mime"] == "application/pdf" and arquivo["url"].startswith("https://storage.teste/midias/")
    gravada = repo.mensagens[-1]
    assert gravada["midia_id"] == m["id"] and gravada["texto"] == "[arquivo enviado: Apresentação Atlas (PDF)]"

    req = claude.chamadas[0]
    ferramenta_midia = next(f for f in req["tools"] if f["name"] == "enviar_midia")
    assert ferramenta_midia["strict"] and ferramenta_midia["input_schema"]["properties"]["midia"]["enum"] == [m["id"]]
    assert "<materiais>" in req["system"][0]["text"] and "quando pedirem material" in req["system"][0]["text"]

    # o eco do arquivo no webhook não vira "o Marcos respondeu pelo celular"
    assert await at.receber(recebida("[o contato enviou um(a) documento]", arquivo["id"], de_mim=True)) == "eco"
    assert repo.conversas[next(iter(repo.conversas))]["modo"] == "ia"

    # pede de novo: a ferramenta recusa e nada mais sai
    claude._fila += [
        resposta(ferramenta("enviar_midia", {"midia": m["id"]}, id_="tu_2")),
        resposta(texto("Já te mandei a apresentação acima.")),
    ]
    await at.receber(recebida("manda de novo", "E2"))
    await at.aguardar_pendentes()
    resultado = claude.chamadas[-1]["messages"][-1]["content"][0]
    assert "já foi enviado" in resultado["content"]
    assert len([e for e in evo.enviadas if e.get("midia")]) == 1
    assert repo.leads[lead["id"]]["status"] == "respondeu"


async def test_sem_arquivos_nao_tem_ferramenta_e_abertura_so_texto(montar):
    repo, evo, claude, at, camp = montar(resposta(texto("Você já conhece o Programa Atlas?")))
    repo.novo_lead(camp["id"], TESTE, status="abordado")
    await at.receber(recebida("Oi", "E1"))
    await at.aguardar_pendentes()
    assert "enviar_midia" not in {f["name"] for f in claude.chamadas[0]["tools"]}
    assert "<materiais>" not in claude.chamadas[0]["system"][0]["text"]

    await midias.enviar(repo, camp["id"], PDF, "Apresentação", "quando pedirem material")
    claude._fila.append(resposta(texto("Oi, Carlos, tudo bem?")))
    lead = repo.novo_lead(camp["id"], "+5512977770000", nome="Carlos")
    antes = len(claude.chamadas)
    abertura = await at.agente.primeira_mensagem(camp, lead, datetime(2026, 12, 16, 10, tzinfo=SP))
    assert "Carlos" not in abertura.texto and len(claude.chamadas) == antes  # sorteada pelo código, sem o modelo
    await at.agente.primeira_mensagem(camp, lead, datetime(2026, 12, 16, 10, tzinfo=SP), "followup1", [])
    assert "tools" not in claude.chamadas[-1] and "<materiais>" not in claude.chamadas[-1]["system"][0]["text"]


async def test_modo_teste_bloqueia_arquivo():
    evo = EvolutionFalsa()
    protegido = ProviderProtegido(evo, True, {TESTE})
    with pytest.raises(EnvioBloqueado):
        await protegido.enviar_midia("teste", "+5511900000000", "imagem", "https://x", "a.png", "image/png")
    assert await protegido.enviar_midia("teste", TESTE, "imagem", "https://x", "a.png", "image/png") == "SAIDA1"


async def test_simulador_mostra_o_arquivo_sem_enviar():
    repo = RepoMemoria()
    c = repo.nova_campanha()
    m = await midias.enviar(repo, c["id"], MP4, "Demonstração", "quando quiserem ver o sistema funcionando")
    claude = ClaudeFalso(resposta(ferramenta("enviar_midia", {"midia": m["id"]})), resposta(texto("Olha o vídeo.")))
    agente = Agente(claude, "claude-haiku-5-5", "low", 4)
    r = await simular(repo, agente, "claude-haiku-5-5", c, {}, [{"autor": "lead", "texto": "como funciona?"}],
                      datetime(2026, 12, 16, 10, tzinfo=SP))
    assert r["texto"] == "Olha o vídeo." and r["midias"][0]["nome"] == "Demonstração"
    assert r["acoes"] == [{"ferramenta": "enviar_midia", "entrada": {"midia": m["id"], "nome": "Demonstração",
                                                                     "tipo": "video"}}]
    assert repo.mensagens == []


async def test_rotas_de_midia():
    repo = RepoMemoria()
    c = repo.nova_campanha()
    app.state.repo = repo
    app.dependency_overrides[exigir_operador] = lambda: "marcos"
    cabecalhos = {"Content-Type": "application/pdf", "X-Nome": quote("Apresentação Atlas"),
                  "X-Arquivo": quote("apresentação.pdf"), "X-Quando-Usar": quote("quando pedirem material")}
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            r = await cli.post(f"/api/campanhas/{c['id']}/midias", content=PDF, headers=cabecalhos)
            assert r.status_code == 200, r.text
            m = r.json()
            assert m["nome"] == "Apresentação Atlas" and m["tipo"] == "documento"

            r = await cli.post(f"/api/campanhas/{c['id']}/midias", content=b"texto", headers=cabecalhos)
            assert r.status_code == 409 and "não é aceito" in r.json()["detail"]
            grande = b"%PDF-" + b"x" * midias.LIMITE_UPLOAD
            r = await cli.post(f"/api/campanhas/{c['id']}/midias", content=grande, headers=cabecalhos)
            assert r.status_code == 413
            r = await cli.post("/api/campanhas/nao-existe/midias", content=PDF, headers=cabecalhos)
            assert r.status_code == 404

            r = await cli.patch(f"/api/midias/{m['id']}", json={"quando_usar": "quando perguntarem do sistema"})
            assert r.status_code == 200 and r.json()["quando_usar"] == "quando perguntarem do sistema"
            assert (await cli.delete(f"/api/midias/{m['id']}")).json() == {"ok": True}
            assert (await cli.delete(f"/api/midias/{m['id']}")).status_code == 404
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            r = await cli.post(f"/api/campanhas/{c['id']}/midias", content=PDF, headers=cabecalhos)
            assert r.status_code == 401
    finally:
        app.dependency_overrides.clear()
