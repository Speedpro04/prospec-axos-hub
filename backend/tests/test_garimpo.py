import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.auth_painel import exigir_operador
from app.garimpo import painel as garimpo_painel
from app.garimpo.avaliacao import Avaliador
from app.garimpo.google import Empresa, ErroFonte, GooglePlaces, Pagina, empresa_do_google
from app.garimpo.servico import Garimpeiro
from app.garimpo.ufs import proximo_estado
from app.main import app
from app.repo import RepoMemoria
from app.servicos.painel import AcaoNegada
from app.whatsapp.base import ProviderProtegido
from app.whatsapp.evolution import Evolution
from tests.fakes import ClaudeFalso, EvolutionFalsa, resposta, texto

SP = ZoneInfo("America/Sao_Paulo")
MANHA = datetime(2026, 12, 21, 9, 0, tzinfo=SP)


def empresa(id_, nome, telefone="+55 12 99111-0001", **campos) -> Empresa:
    return Empresa(fonte="google_maps", id_externo=id_, nome=nome, telefone=telefone,
                   cidade=campos.pop("cidade", "Ubatuba"), uf=campos.pop("uf", "SP"), **campos)


class FonteFalsa:
    nome = "google_maps"

    def __init__(self, paginas: dict[tuple[str, str | None], Pagina] | None = None, erro: str | None = None):
        self.paginas = paginas or {}
        self.erro = erro
        self.consultas: list[tuple[str, str | None]] = []

    async def buscar(self, consulta, pagina=None):
        self.consultas.append((consulta, pagina))
        if self.erro:
            raise ErroFonte(self.erro)
        return self.paginas.get((consulta, pagina), Pagina([]))


class EvolutionComConsulta(EvolutionFalsa):
    def __init__(self, sem_whatsapp=(), falhar=False):
        super().__init__()
        self.sem = set(sem_whatsapp)
        self.falhar = falhar
        self.consultados: list[str] = []

    async def com_whatsapp(self, instancia, telefones):
        if self.falhar:
            raise httpx.ConnectError("fora do ar")
        self.consultados += telefones
        return {t: t not in self.sem for t in telefones}


def avaliacao_json(*itens):
    corpo = {"avaliacoes": [{"id": i, "perfil": p, "score": s, "motivo": m} for i, p, s, m in itens]}
    return resposta(texto(json.dumps(corpo)))


def montar_garimpo(fonte, *respostas_ia, evo=None, teto_mes=900):
    repo = RepoMemoria()
    claude = ClaudeFalso(*respostas_ia)
    evo = evo or EvolutionComConsulta()
    # modo de teste ligado e nenhum número liberado: a consulta de WhatsApp não envia nada e não é barrada
    whatsapp = ProviderProtegido(evo, modo_teste=True, permitidos=set())
    garimpeiro = Garimpeiro(repo, fonte, Avaliador(claude, "claude-haiku-5-5"), whatsapp, "America/Sao_Paulo",
                            teto_mes=teto_mes, hora=7)
    campanha = repo.nova_campanha(nome="Atlas marinas", instancia_evolution="atlas")
    repo.garimpo["programa_atlas"].update(campanha_id=campanha["id"], estados=["RJ", "SP"],
                                          termos=["marina"], ativo=True, fonte="google_maps")
    return repo, claude, evo, garimpeiro, campanha


def test_rodizio_de_estados():
    assert proximo_estado(["RJ", "SC", "SP"], None) == "RJ"
    assert proximo_estado(["RJ", "SC", "SP"], "RJ") == "SC"
    assert proximo_estado(["RJ", "SC", "SP"], "SP") == "RJ"
    assert proximo_estado(["RJ", "SC"], "BA") == "RJ"  # estado tirado da lista: recomeça
    assert proximo_estado([], "RJ") is None


def test_le_um_lugar_do_google():
    e = empresa_do_google({
        "id": "ChIJ1", "displayName": {"text": "Marina do Saco"},
        "internationalPhoneNumber": "+55 12 3833-1000", "websiteUri": "https://marina.example",
        "formattedAddress": "Av. Beira Mar, 10 - Ubatuba - SP", "businessStatus": "OPERATIONAL",
        "primaryTypeDisplayName": {"text": "Marina"}, "types": ["marina", "point_of_interest"],
        "addressComponents": [
            {"longText": "Ubatuba", "shortText": "Ubatuba", "types": ["administrative_area_level_2", "political"]},
            {"longText": "São Paulo", "shortText": "SP", "types": ["administrative_area_level_1", "political"]},
        ],
    })
    assert (e.nome, e.cidade, e.uf, e.categoria) == ("Marina do Saco", "Ubatuba", "SP", "Marina")
    assert e.telefone == "+55 12 3833-1000" and e.site == "https://marina.example"


async def test_rodada_completa_descarta_e_grava_so_quem_serve():
    sp = "marina em São Paulo"
    fonte = FonteFalsa({(sp, None): Pagina([
        empresa("a", "Marina do Saco", "+55 12 99111-0001", categoria="Marina", site="https://saco.example"),
        empresa("b", "Restaurante Marina", "+55 12 99111-0002"),
        empresa("c", "Iate Clube Sem Fone", None),
        empresa("d", "Marina Saiu", "+55 12 99111-0004"),
        empresa("e", "Marina Já Cadastrada", "+55 12 99111-0005"),
        empresa("f", "Marina Fixo", "+55 12 3833-0006"),
        empresa("g", "Marina Fechada", "+55 12 99111-0007", situacao="CLOSED_PERMANENTLY"),
    ])})
    ia = avaliacao_json(("e1", "sim", 90, "Marina com vagas molhadas"),
                        ("e2", "nao", 5, "Restaurante"),
                        ("e3", "sim", 70, "Marina"))
    repo, claude, evo, garimpeiro, campanha = montar_garimpo(
        fonte, ia, evo=EvolutionComConsulta(sem_whatsapp={"+551238330006"}))
    await repo.registrar_optout("+5512991110004", "palavra-chave")
    repo.novo_lead(campanha["id"], "+5512991110005")
    repo.garimpo["programa_atlas"]["estados"] = ["SP"]

    preparo = await garimpeiro.preparar("programa_atlas", "painel", MANHA)
    rodada = await garimpeiro.executar(preparo)

    assert rodada["uf"] == "SP" and rodada["buscas"] == 1 and rodada["encontradas"] == 7
    assert (rodada["novos"], rodada["fora_do_perfil"], rodada["sem_telefone"], rodada["optout"],
            rodada["repetidos"], rodada["sem_whatsapp"]) == (1, 2, 1, 1, 1, 1)
    assert rodada["erro"] is None and rodada["custo_ia_usd"] > 0
    novo = next(l for l in repo.leads.values() if l["telefone"] == "+5512991110001")
    assert (novo["status"], novo["origem"], novo["score"], novo["empresa"]) == ("novo", "garimpo_maps", 90, "Marina do Saco")
    assert "Google Maps (Marina)" in novo["observacao"] and "Site: https://saco.example" in novo["observacao"]
    # a IA só viu quem passou pelos filtros baratos (a, b, f), e o WhatsApp só de quem a IA aprovou
    assert "Restaurante Marina" in claude.chamadas[0]["messages"][0]["content"]
    assert "Marina Saiu" not in claude.chamadas[0]["messages"][0]["content"]
    assert claude.chamadas[0]["output_config"]["format"]["type"] == "json_schema"
    assert claude.chamadas[0]["output_config"]["effort"] == "low"
    assert sorted(evo.consultados) == ["+551238330006", "+5512991110001"]
    assert evo.enviadas == []  # nada é enviado no garimpo
    assert repo.usos[-1]["campanha_id"] == campanha["id"]
    assert repo.vistos[("google_maps", "b", "programa_atlas")] == "fora_do_perfil"

    # segunda rodada no mesmo estado: tudo já visto, nenhuma chamada à IA
    segunda = await garimpeiro.executar(await garimpeiro.preparar("programa_atlas", "agenda", MANHA))
    assert segunda["novos"] == 0 and segunda["repetidos"] == 7  # todas as 7 ficaram marcadas como vistas
    assert len(claude.chamadas) == 1


async def test_limite_do_dia_e_ordem_das_paginas():
    rj = lambda t: f"{t} em Rio de Janeiro"  # noqa: E731
    fonte = FonteFalsa({
        (rj("marina"), None): Pagina([empresa("a1", "Marina A", "+5521991110001", uf="RJ")], proxima="p2"),
        (rj("clube náutico"), None): Pagina([empresa("b1", "Clube B", "+5521991110002", uf="RJ")], proxima="q2"),
        (rj("marina"), "p2"): Pagina([empresa("a2", "Marina A2", "+5521991110003", uf="RJ")]),
    })
    ia = avaliacao_json(("e1", "talvez", 50, "?"), ("e2", "sim", 80, "Clube náutico"))
    repo, claude, evo, garimpeiro, _ = montar_garimpo(fonte, ia)
    repo.garimpo["programa_atlas"].update(termos=["marina", "clube náutico"], buscas_por_dia=2)

    rodada = await garimpeiro.executar(await garimpeiro.preparar("programa_atlas", "painel", MANHA))
    # primeira página de cada termo antes da segunda página de qualquer um
    assert fonte.consultas == [(rj("marina"), None), (rj("clube náutico"), None)]
    assert rodada["buscas"] == 2 and rodada["novos"] == 2

    with pytest.raises(AcaoNegada, match="buscas de hoje"):
        await garimpeiro.preparar("programa_atlas", "painel", MANHA)
    # no dia seguinte volta, e o rodízio passa para SP
    amanha = await garimpeiro.preparar("programa_atlas", "agenda", MANHA + timedelta(days=1))
    assert amanha.uf == "SP"


async def test_teto_do_mes_vale_para_os_dois_produtos():
    repo, _, _, garimpeiro, _ = montar_garimpo(FonteFalsa(), teto_mes=5)
    await repo.criar_rodada_garimpo({"produto": "axos_relatorios", "uf": "MG", "buscas": 5})
    with pytest.raises(AcaoNegada, match="teto de 5 buscas do mês"):
        await garimpeiro.preparar("programa_atlas", "painel", datetime.now(SP))


async def test_preparar_explica_o_que_falta():
    repo, _, _, garimpeiro, campanha = montar_garimpo(FonteFalsa())
    sem_fonte = Garimpeiro(repo, None, garimpeiro.avaliador, garimpeiro.whatsapp, "America/Sao_Paulo")
    with pytest.raises(AcaoNegada, match="GOOGLE_PLACES_API_KEY"):
        await sem_fonte.preparar("programa_atlas", "painel")
    outra = repo.nova_campanha(nome="Axos", produto="axos_relatorios")
    repo.garimpo["programa_atlas"]["campanha_id"] = outra["id"]
    with pytest.raises(AcaoNegada, match="outro produto"):
        await garimpeiro.preparar("programa_atlas", "painel")
    repo.garimpo["programa_atlas"].update(campanha_id=campanha["id"], estados=[])
    with pytest.raises(AcaoNegada, match="pelo menos um estado"):
        await garimpeiro.preparar("programa_atlas", "painel")


async def test_agenda_roda_uma_vez_por_dia_depois_da_hora():
    repo, _, _, garimpeiro, _ = montar_garimpo(FonteFalsa())
    assert await garimpeiro.agenda(MANHA.replace(hour=6)) == []
    feito = await garimpeiro.agenda(MANHA)
    assert feito == ["programa_atlas: RJ, 0 novos"]  # o Axos está desligado
    assert await garimpeiro.agenda(MANHA.replace(hour=15)) == []
    assert len(repo.rodadas) == 1 and repo.rodadas[0]["origem"] == "agenda"


async def test_erro_do_google_fica_gravado_na_rodada():
    repo, claude, _, garimpeiro, _ = montar_garimpo(FonteFalsa(erro="O Google recusou a chave."))
    rodada = await garimpeiro.executar(await garimpeiro.preparar("programa_atlas", "painel", MANHA))
    assert rodada["buscas"] == 0 and rodada["erro"] == "O Google recusou a chave."
    assert rodada["terminada_em"] is not None and claude.chamadas == []


async def test_sem_conferencia_de_whatsapp_entra_com_anotacao():
    rj = "marina em Rio de Janeiro"
    fonte = FonteFalsa({(rj, None): Pagina([empresa("a", "Marina A", "+5521991110001", uf="RJ")])})
    repo, _, _, garimpeiro, _ = montar_garimpo(
        fonte, avaliacao_json(("e1", "sim", 80, "Marina")), evo=EvolutionComConsulta(falhar=True))
    rodada = await garimpeiro.executar(await garimpeiro.preparar("programa_atlas", "painel", MANHA))
    assert rodada["novos"] == 1 and "Não deu para conferir o WhatsApp" in rodada["erro"]
    lead = next(iter(repo.leads.values()))
    assert lead["observacao"].endswith("WhatsApp não conferido.")


async def test_ia_sem_resposta_deixa_para_a_proxima_rodada():
    rj = "marina em Rio de Janeiro"
    fonte = FonteFalsa({(rj, None): Pagina([empresa("a", "Marina A", "+5521991110001", uf="RJ")])})
    repo, _, _, garimpeiro, _ = montar_garimpo(fonte, resposta(texto(""), stop_reason="max_tokens"))
    rodada = await garimpeiro.executar(await garimpeiro.preparar("programa_atlas", "painel", MANHA))
    assert rodada["novos"] == 0 and "A IA não avaliou 1 empresa" in rodada["erro"]
    assert ("google_maps", "a", "programa_atlas") not in repo.vistos


async def test_editar_valida_e_arruma():
    repo = RepoMemoria()
    atlas = repo.nova_campanha(nome="Atlas")
    axos = repo.nova_campanha(nome="Axos", produto="axos_relatorios")
    salvo = await garimpo_painel.editar(repo, "programa_atlas", {
        "estados": ["sp", "RJ", "SP"], "termos": ["  marina ", "Marina", "iate   clube"],
        "campanha_id": atlas["id"], "buscas_por_dia": 12, "ativo": True}, "user-1")
    assert salvo["estados"] == ["RJ", "SP"] and salvo["termos"] == ["marina", "iate clube"]
    assert salvo["ativo"] is True and salvo["atualizado_por"] == "user-1"
    with pytest.raises(AcaoNegada, match="Estado desconhecido"):
        await garimpo_painel.editar(repo, "programa_atlas", {"estados": ["XX"]}, "u")
    with pytest.raises(AcaoNegada, match="outro produto"):
        await garimpo_painel.editar(repo, "programa_atlas", {"campanha_id": axos["id"]}, "u")
    with pytest.raises(AcaoNegada, match="Para ligar o garimpo, escolha a campanha"):
        await garimpo_painel.editar(repo, "axos_relatorios", {"ativo": True, "estados": ["MG"]}, "u")


async def test_rotas_do_garimpo():
    repo, _, _, garimpeiro, campanha = montar_garimpo(FonteFalsa())
    app.state.repo, app.state.garimpeiro = repo, garimpeiro
    app.dependency_overrides[exigir_operador] = lambda: "user-1"
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            r = await cli.get("/api/garimpo/servidor")
            assert r.status_code == 200
            dados = r.json()
            assert dados["chave_google"] is True and dados["teto_mes"] == 900
            assert dados["produtos"]["programa_atlas"]["proximo_uf"] == "RJ"

            r = await cli.patch("/api/garimpo/programa_atlas", json={"buscas_por_dia": 5, "estados": ["SC"]})
            assert r.status_code == 200 and r.json()["estados"] == ["SC"]
            assert (await cli.patch("/api/garimpo/programa_atlas", json={"estados": ["ZZ"]})).status_code == 409
            assert (await cli.patch("/api/garimpo/outro", json={})).status_code == 422

            r = await cli.post("/api/garimpo/programa_atlas/rodar")
            assert r.status_code == 200 and r.json()["uf"] == "SC"
            for tarefa in list(garimpeiro._tarefas):
                await tarefa
            assert repo.rodadas[-1]["origem"] == "painel" and repo.rodadas[-1]["terminada_em"]

            app.state.garimpeiro = Garimpeiro(repo, None, garimpeiro.avaliador, garimpeiro.whatsapp,
                                              "America/Sao_Paulo")
            r = await cli.post("/api/garimpo/programa_atlas/rodar")
            assert r.status_code == 409 and "GOOGLE_PLACES_API_KEY" in r.json()["detail"]
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            assert (await cli.get("/api/garimpo/servidor")).status_code == 401
    finally:
        app.dependency_overrides.clear()


async def test_google_places_manda_a_chave_e_os_campos():
    pedidos = []

    def responder(pedido: httpx.Request):
        pedidos.append(pedido)
        if pedido.headers["X-Goog-Api-Key"] == "errada":
            return httpx.Response(403, json={"error": {"status": "PERMISSION_DENIED"}})
        return httpx.Response(200, json={"places": [{"id": "p1", "displayName": {"text": "Marina X"}}],
                                         "nextPageToken": "t2"})

    http = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    pagina = await GooglePlaces("certa", http=http, espera_pagina_seg=0).buscar("marina em Bahia")
    assert pagina.proxima == "t2" and pagina.empresas[0].nome == "Marina X"
    corpo = json.loads(pedidos[0].content)
    assert corpo["textQuery"] == "marina em Bahia" and corpo["regionCode"] == "BR"
    assert "places.internationalPhoneNumber" in pedidos[0].headers["X-Goog-FieldMask"]
    with pytest.raises(ErroFonte, match="recusou a chave"):
        await GooglePlaces("errada", http=http).buscar("marina em Bahia")


async def test_evolution_confere_whatsapp_mesmo_sem_o_nono_digito():
    def responder(pedido: httpx.Request):
        numeros = json.loads(pedido.content)["numbers"]
        assert pedido.url.path == "/chat/whatsappNumbers/atlas"
        # a Evolution devolve o primeiro número sem o 9 (conta antiga)
        return httpx.Response(200, json=[
            {"exists": True, "number": "551291110001", "jid": "551291110001@s.whatsapp.net"},
            {"exists": False, "number": numeros[1]},
        ])

    evo = Evolution("https://evo.exemplo", "chave")
    evo._http = httpx.AsyncClient(transport=httpx.MockTransport(responder), base_url="https://evo.exemplo")
    r = await evo.com_whatsapp("atlas", ["+5512991110001", "+551238330006"])
    assert r == {"+5512991110001": True, "+551238330006": False}
