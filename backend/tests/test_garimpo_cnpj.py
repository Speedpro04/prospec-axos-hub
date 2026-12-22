"""Garimpo pela base de CNPJ da Receita Federal: leitura dos arquivos, atualização da base e rodadas."""

import io
import threading
import zipfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.auth_painel import exigir_operador
from app.garimpo import painel as garimpo_painel
from app.garimpo.avaliacao import Avaliador
from app.garimpo.cnpj import BaseCnpj, filtros_dos_produtos, formatar_cnpj
from app.garimpo.filtro import cobre, filtro_de, para_busca
from app.garimpo.receita import ErroReceita, Receita, Resultado, telefone_receita, telefones_receita
from app.garimpo.servico import Garimpeiro
from app.main import app
from app.repo import RepoMemoria
from app.servicos.painel import AcaoNegada
from app.whatsapp.base import ProviderProtegido
from tests.fakes import ClaudeFalso
from tests.test_garimpo import EvolutionComConsulta, avaliacao_json

SP = ZoneInfo("America/Sao_Paulo")
MANHA = datetime(2026, 12, 21, 9, 0, tzinfo=SP)
RAIZ = "/public.php/webdav/Dados/Cadastros/CNPJ"


# --- arquivos falsos da Receita ---------------------------------------------------------------
def _csv(linhas: list[list[str]]) -> bytes:
    return "".join(";".join(f'"{c}"' for c in l) + "\n" for l in linhas).encode("latin-1")


def _zip(nome: str, conteudo: bytes) -> bytes:
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(nome, conteudo)
    return saida.getvalue()


def estab(cnpj, principal="7120100", secundarias="", fantasia="", situacao="02", uf="SP", municipio="7107",
          ddd1="12", tel1="99110001", ddd2="", tel2="", matriz="1", cep="12245000"):
    return [cnpj[:8], cnpj[8:12], cnpj[12:], matriz, fantasia, situacao, "20200101", "00", "", "", "20100315",
            principal, secundarias, "RUA", "DAS MARINAS", "10", "", "CENTRO", cep, uf, municipio,
            ddd1, tel1, ddd2, tel2, "", "", "contato@exemplo.com", "", ""]


ESTABELECIMENTOS = [
    estab("11111111000101", fantasia="ENDTEC", tel1="38330001", ddd2="12", tel2="99110001"),  # Axos
    estab("22222222000101", situacao="08"),                                    # baixada
    estab("33333333000101", principal="9312300", tel1="38330003"),             # Iate clube (Atlas, pelo nome)
    estab("44444444000101", principal="9312300", tel1="38330004"),             # clube sem palavra: fica de fora
    estab("55555555000101", tel1="", ddd1=""),                                 # sem telefone
    estab("66666666000101", principal="4321500", secundarias="4329104,7120100", tel1="98880006"),  # secundária
    estab("77777777000101", tel1="98880007"),                                  # empresário individual
    estab("88888888000101", principal="4321500", cep="71201000", tel1="98880008"),  # CNAE só no CEP
    estab("99999999000101", fantasia="NAUTICA DO RIO", principal="9312300", uf="RJ", municipio="6001",
          ddd1="21", tel1="99990009"),                                         # Atlas, pelo nome fantasia
]
EMPRESAS = [
    ["11111111", "ENSAIOS TECNICOS LTDA", "2062", "49", "1000,00", "03", ""],
    ["33333333", "IATE CLUBE DO LITORAL", "3999", "16", "0,00", "05", ""],
    ["44444444", "CLUBE DOS AMIGOS", "3999", "16", "0,00", "05", ""],
    ["66666666", "MONTAGENS E INSPECOES SA", "2054", "10", "0,00", "05", ""],
    ["77777777", "JOAO DA SILVA 12345678900", "2135", "50", "0,00", "01", ""],
    ["88888888", "CONSTRUTORA X", "2062", "49", "0,00", "01", ""],
    ["99999999", "CLUBE DE REGATAS DO RIO", "3999", "16", "0,00", "05", ""],
]


def arquivos_da_receita() -> dict[str, bytes]:
    arquivos = {
        "Municipios.zip": _zip("F.K03200$Z.D61212.MUNICCSV", _csv([["7107", "SAO JOSE DOS CAMPOS"],
                                                                    ["6001", "RIO DE JANEIRO"]])),
        "Cnaes.zip": _zip("F.K03200$Z.D61212.CNAECSV", _csv([
            ["7120100", "Testes e análises técnicas"], ["9312300", "Clubes sociais, esportivos e similares"],
            ["4321500", "Instalação e manutenção elétrica"], ["4329104", "Montagem e instalação de sistemas"]])),
    }
    for p in range(10):
        arquivos[f"Estabelecimentos{p}.zip"] = _zip(f"ESTABELE{p}", _csv(ESTABELECIMENTOS if p == 3 else []))
        arquivos[f"Empresas{p}.zip"] = _zip(f"EMPRECSV{p}", _csv(EMPRESAS if p == 7 else []))
    return arquivos


class Cortado(httpx.SyncByteStream):
    """Manda metade do arquivo e derruba a conexão."""

    def __init__(self, dados: bytes) -> None:
        self.dados = dados

    def __iter__(self):
        yield self.dados[: len(self.dados) // 2]
        raise httpx.ReadError("conexão caiu")


def servidor_da_receita(arquivos: dict[str, bytes], cair: set[str] = frozenset()):
    pedidos: list[httpx.Request] = []
    ja_caiu: set[str] = set()

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido)
        caminho = pedido.url.path
        if pedido.method == "PROPFIND":
            hrefs = "".join(f"<d:response><d:href>{RAIZ}/{m}/</d:href></d:response>" for m in ("2026-11", "2026-12"))
            return httpx.Response(207, text=f'<d:multistatus xmlns:d="DAV:">{hrefs}</d:multistatus>')
        nome = caminho.rsplit("/", 1)[-1]
        if nome not in arquivos or "/2026-12/" not in caminho:
            return httpx.Response(404)
        dados = arquivos[nome]
        if faixa := pedido.headers.get("Range"):
            inicio = int(faixa.split("=")[1].rstrip("-"))
            return httpx.Response(206, content=dados[inicio:])
        if nome in cair and nome not in ja_caiu:
            ja_caiu.add(nome)
            return httpx.Response(200, stream=Cortado(dados))
        return httpx.Response(200, content=dados)

    return httpx.Client(transport=httpx.MockTransport(responder)), pedidos


FILTROS = {
    "programa_atlas": filtro_de({"cnaes": ["9312300"], "palavras": ["marina", "náutic", "iate"]}),
    "axos_relatorios": filtro_de({"cnaes": ["7120100"], "cnae_secundaria": True}),
}


# --- telefones e filtro -----------------------------------------------------------------------
def test_telefones_da_receita():
    assert telefone_receita("12", "99110001") == "+5512999110001"   # celular sem o nono dígito
    assert telefone_receita("0012", "38330001") == "+551238330001"   # fixo, DDD com zeros na frente
    assert telefone_receita("", "1238330001") == "+551238330001"     # DDD dentro do número
    assert telefone_receita("12", "18330001") is None                # fixo não começa com 1
    assert telefone_receita("12", "00000000") is None
    assert telefone_receita("12", "3833001") is None                 # 7 dígitos, número antigo
    assert telefones_receita([("12", "38330001"), ("12", "99110001"), ("12", "999110001")]) == [
        "+5512999110001", "+551238330001"]                            # celular primeiro, sem repetir


def test_filtro_e_cobertura():
    assert para_busca("Náutica & Cia.") == "NAUTICA CIA"
    base = filtro_de({"cnaes": ["9312300", "9329899"], "palavras": ["náutic", "iate"]})
    assert cobre(base, filtro_de({"cnaes": ["9312300"], "palavras": ["nautico"]}))      # mais estreito
    assert not cobre(base, filtro_de({"cnaes": ["9312300"], "palavras": ["marina"]}))   # palavra nova
    assert not cobre(base, filtro_de({"cnaes": ["7120100"], "palavras": ["iate"]}))     # atividade nova
    assert not cobre(base, filtro_de({"cnaes": ["9312300"], "palavras": []}))           # sem palavra pega mais
    assert not cobre(base, filtro_de({"cnaes": ["9312300"], "cnae_secundaria": True, "palavras": ["iate"]}))
    assert cobre(filtro_de({"cnaes": ["7120100"]}), filtro_de({"cnaes": ["7120100"], "palavras": ["solda"]}))
    assert not cobre(None, base)


# --- leitura da Receita ---------------------------------------------------------------------
def test_baixa_e_filtra_a_base_mesmo_com_a_conexao_caindo():
    http, pedidos = servidor_da_receita(arquivos_da_receita(), cair={"Estabelecimentos3.zip"})
    receita = Receita(http=http, espera_seg=0)
    assert receita.ultimo_mes() == "2026-12"
    r = receita.baixar_base(FILTROS)

    assert r.referencia == "2026-12" and r.cnaes["7120100"] == "Testes e análises técnicas"
    por_cnpj = {e["cnpj"]: e for e in r.empresas}
    assert sorted(por_cnpj) == ["11111111000101", "33333333000101", "66666666000101", "99999999000101"]
    endtec = por_cnpj["11111111000101"]
    assert endtec["telefones"] == ["+5512999110001", "+551238330001"]
    assert (endtec["razao_social"], endtec["nome_fantasia"], endtec["cidade"]) == (
        "ENSAIOS TECNICOS LTDA", "ENDTEC", "Sao Jose dos Campos")
    assert endtec["endereco"] == "RUA DAS MARINAS, 10, CENTRO" and endtec["porte"] == "03"
    assert endtec["nome_busca"] == "ENSAIOS TECNICOS LTDA ENDTEC" and endtec["inicio"].isoformat() == "2010-03-15"
    assert por_cnpj["66666666000101"]["cnaes_secundarios"] == ["4329104", "7120100"]
    assert r.estatisticas["sem_telefone"] == 1 and r.estatisticas["empresario_individual"] == 1
    assert r.estatisticas["fora_das_palavras"] == 1 and r.estatisticas["gravadas"] == 4
    # o download que caiu continuou do byte onde parou
    retomadas = [p for p in pedidos if p.url.path.endswith("Estabelecimentos3.zip") and "Range" in p.headers]
    assert len(retomadas) == 1 and retomadas[0].headers["Range"] != "bytes=0-"
    assert all(p.headers.get("Authorization") for p in pedidos)  # o código do compartilhamento vai junto


async def test_completa_a_tabela_de_atividades():
    http, _ = servidor_da_receita(arquivos_da_receita())
    repo = RepoMemoria()
    base = BaseCnpj(repo, Receita(http=http, espera_seg=0))
    assert await base.completar_cnaes() == 4
    assert repo.cnaes["4329104"] == "Montagem e instalação de sistemas"
    repo.cnaes.update({f"{i:07d}": "x" for i in range(1400)})
    assert await base.completar_cnaes() == 0  # já está completa: não baixa de novo


def test_arquivo_que_falta_vira_erro_em_portugues():
    arquivos = arquivos_da_receita()
    del arquivos["Empresas4.zip"]
    http, _ = servidor_da_receita(arquivos)
    with pytest.raises(ErroReceita, match="Arquivo não encontrado na Receita: Empresas4.zip"):
        Receita(http=http, espera_seg=0).baixar_base(FILTROS)
    with pytest.raises(ErroReceita, match="Nenhuma atividade"):
        Receita(http=http).baixar_base({"axos_relatorios": filtro_de({})})


# --- atualização da base -----------------------------------------------------------------------
class ReceitaFalsa:
    def __init__(self, mes="2026-12", empresas=None, erro=None, espera: threading.Event | None = None):
        self.mes, self.empresas, self.erro, self.espera = mes, empresas or [], erro, espera
        self.pedidos: list[dict] = []

    def ultimo_mes(self):
        return self.mes

    def baixar_base(self, filtros, mes=None, progresso=None, cancelar=None):
        self.pedidos.append(filtros)
        if self.espera is not None:
            self.espera.wait(5)
        if self.erro:
            raise ErroReceita(self.erro)
        return Resultado(self.mes, [dict(e) for e in self.empresas], {"7120100": "Testes e análises técnicas"},
                         {"gravadas": len(self.empresas)})


def empresa_base(cnpj, uf="SP", principal="7120100", nome="ENSAIOS X", telefones=("+5512999110001",),
                 secundarios=(), fantasia=None, matriz=True):
    return {"cnpj": cnpj, "razao_social": nome, "nome_fantasia": fantasia, "nome_busca": para_busca(
                f"{nome} {fantasia or ''}"), "matriz": matriz, "cnae_principal": principal,
            "cnaes_secundarios": list(secundarios), "uf": uf, "cidade": "Taubate", "endereco": "Rua A, 1",
            "cep": "12000000", "telefones": list(telefones), "natureza": "2062", "porte": "03",
            "inicio": None, "referencia": "2026-12"}


async def test_atualizar_troca_a_base_e_guarda_o_filtro():
    repo = RepoMemoria()
    repo.garimpo["axos_relatorios"].update(fonte="cnpj", cnaes=["7120100"])
    repo.garimpo["programa_atlas"].update(fonte="google_maps")
    base = BaseCnpj(repo, ReceitaFalsa(empresas=[empresa_base("11111111000101"), empresa_base("22222222000101")]))
    feita = await base.atualizar("painel", filtros_dos_produtos(await repo.garimpo_config()))
    assert feita["erro"] is None and feita["empresas"] == 2 and feita["referencia"] == "2026-12"
    assert feita["filtros"] == {"axos_relatorios": {"cnaes": ["7120100"], "secundaria": False, "palavras": []}}
    assert repo.cnaes["7120100"] == "Testes e análises técnicas" and not base.atualizando

    # o mês seguinte tem só uma das duas: a outra sai da base
    base._receita = ReceitaFalsa(mes="2027-01", empresas=[empresa_base("22222222000101")])
    segunda = await base.atualizar("agenda", feita["filtros"])
    assert sorted(repo.cnpj_empresas) == ["22222222000101"] and segunda["estatisticas"]["apagadas"] == 1
    situacao = await base.situacao()
    assert situacao["referencia"] == "2027-01" and situacao["empresas"] == 1 and situacao["atualizando"] is None

    # se falhar, a base anterior continua valendo e o erro fica gravado
    base._receita = ReceitaFalsa(erro="A Receita respondeu 503 ao listar os arquivos.")
    falha = await base.atualizar("painel", feita["filtros"])
    assert falha["erro"].startswith("A Receita respondeu 503") and sorted(repo.cnpj_empresas) == ["22222222000101"]
    situacao = await base.situacao()
    assert situacao["referencia"] == "2027-01" and situacao["ultimo_erro"]["erro"].startswith("A Receita")


async def test_verificar_so_atualiza_quando_precisa():
    repo = RepoMemoria()
    repo.garimpo["axos_relatorios"].update(fonte="cnpj")
    repo.garimpo["programa_atlas"].update(fonte="google_maps")
    receita = ReceitaFalsa()
    base = BaseCnpj(repo, receita)
    configs = await repo.garimpo_config()
    agora = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)

    assert await base.verificar(configs, agora) == "a base ainda não existe"
    await base._tarefa
    assert len(receita.pedidos) == 1
    assert await base.verificar(configs, agora + timedelta(hours=1)) is None      # conferiu há pouco
    assert await base.verificar(configs, agora + timedelta(hours=7)) is None      # nada mudou na Receita
    receita.mes = "2027-01"
    assert await base.verificar(configs, agora + timedelta(hours=14)) == "a Receita publicou 2027-01"
    await base._tarefa
    # o Marcos incluiu uma atividade: a base precisa ser baixada de novo
    repo.garimpo["axos_relatorios"]["cnaes"] = ["7120100", "3311200"]
    motivo = await base.verificar(await repo.garimpo_config(), agora + timedelta(hours=21))
    assert motivo == "o filtro de um produto pede empresas que a base não tem"
    await base._tarefa
    # desligado no servidor (máquina de desenvolvimento): não baixa sozinho
    assert await BaseCnpj(repo, receita, automatico=False).verificar(configs, agora) is None


# --- rodada pela Receita -----------------------------------------------------------------------
def montar_cnpj(*respostas_ia, evo=None, empresas=()):
    repo = RepoMemoria()
    claude = ClaudeFalso(*respostas_ia)
    evo = evo or EvolutionComConsulta()
    whatsapp = ProviderProtegido(evo, modo_teste=True, permitidos=set())
    base = BaseCnpj(repo, ReceitaFalsa())
    garimpeiro = Garimpeiro(repo, None, Avaliador(claude, "claude-haiku-5-5"), whatsapp, "America/Sao_Paulo",
                            hora=7, cnpj=base)
    campanha = repo.nova_campanha(nome="Axos inspeção", produto="axos_relatorios", instancia_evolution="axos")
    repo.garimpo["axos_relatorios"].update(campanha_id=campanha["id"], estados=["MG", "SP", "TO"], ativo=True,
                                           fonte="cnpj", cnaes=["7120100"], empresas_por_dia=10)
    importacao = {"id": "imp-1", "referencia": "2026-12", "origem": "painel", "cnaes": ["7120100"],
                  "filtros": {"axos_relatorios": filtro_de(repo.garimpo["axos_relatorios"])},
                  "iniciada_em": datetime(2026, 12, 20, tzinfo=timezone.utc),
                  "terminada_em": datetime(2026, 12, 20, 1, tzinfo=timezone.utc),
                  "empresas": len(empresas), "estatisticas": {}, "erro": None}
    repo.importacoes.append(importacao)
    for e in empresas:
        repo.cnpj_empresas[e["cnpj"]] = {**e, "importacao": "imp-1"}
    return repo, claude, evo, garimpeiro, campanha


async def test_rodada_pela_receita_pula_estado_vazio_e_escolhe_o_numero_com_whatsapp(monkeypatch):
    monkeypatch.setattr(garimpo_painel, "agora", lambda fuso: MANHA)  # "hoje" é o dia da rodada
    empresas = [
        empresa_base("11111111000101", fantasia="ENDTEC", telefones=("+551238330001", "+5512999110001")),
        empresa_base("22222222000101", nome="VISTORIA VEICULAR Y", telefones=("+5512999110002",)),
        empresa_base("33333333000101", nome="INSPECOES Z", telefones=("+551238330003",)),
        empresa_base("44444444000101", principal="4321500", secundarios=("7120100",), telefones=("+5512999110004",)),
        empresa_base("55555555000101", uf="TO", telefones=("+5563999110005",)),
    ]
    ia = avaliacao_json(("e1", "sim", 85, "Ensaios técnicos"), ("e2", "nao", 5, "Vistoria de veículos"),
                        ("e3", "talvez", 60, "Inspeções"))
    evo = EvolutionComConsulta(sem_whatsapp={"+551238330001", "+551238330003"})
    repo, claude, evo, garimpeiro, campanha = montar_cnpj(ia, evo=evo, empresas=empresas)

    preparo = await garimpeiro.preparar("axos_relatorios", "painel", MANHA)
    assert (preparo.fonte, preparo.uf, preparo.limite) == ("cnpj", "SP", 10)  # MG não tem ninguém
    rodada = await garimpeiro.executar(preparo)

    assert (rodada["fonte"], rodada["buscas"], rodada["encontradas"]) == ("cnpj", 0, 3)  # secundária desligada
    assert (rodada["novos"], rodada["fora_do_perfil"], rodada["sem_whatsapp"]) == (1, 1, 1)
    lead = next(iter(repo.leads.values()))
    assert lead["telefone"] == "+5512999110001"  # o fixo não tem WhatsApp, o celular tem
    assert (lead["origem"], lead["empresa"], lead["score"]) == ("garimpo_cnpj", "ENDTEC", 85)
    assert lead["observacao"].startswith(
        f"Achado na Receita Federal (CNPJ {formatar_cnpj('11111111000101')}, Testes e análises técnicas). "
        "Razão social: ENSAIOS X.")
    pedido_ia = claude.chamadas[0]["messages"][0]["content"]
    assert "atividade principal: Testes e análises técnicas" in pedido_ia and "porte: empresa de pequeno porte" in pedido_ia
    assert repo.vistos[("cnpj", "33333333000101", "axos_relatorios")] == "sem_whatsapp"

    # SP acabou para o filtro atual; a próxima rodada vai para TO (ainda tem 1)
    proxima = await garimpeiro.preparar("axos_relatorios", "painel", MANHA)
    assert proxima.uf == "TO" and proxima.limite == 7
    info = (await garimpo_painel.servidor(garimpeiro))["produtos"]["axos_relatorios"]
    assert info["restantes"] == {"MG": 0, "SP": 0, "TO": 1} and info["empresas_hoje"] == 3
    assert info["base_cobre"] is True and info["proximo_uf"] == "TO"


async def test_preparar_pela_receita_explica_o_que_falta():
    repo, _, _, garimpeiro, _ = montar_cnpj(empresas=[empresa_base("11111111000101")])
    repo.garimpo["axos_relatorios"]["cnaes"] = []
    with pytest.raises(AcaoNegada, match="pelo menos uma atividade"):
        await garimpeiro.preparar("axos_relatorios", "painel", MANHA)
    repo.garimpo["axos_relatorios"]["cnaes"] = ["7120100", "3311200"]
    with pytest.raises(AcaoNegada, match="Atualize a base"):
        await garimpeiro.preparar("axos_relatorios", "painel", MANHA)
    repo.garimpo["axos_relatorios"]["cnaes"] = ["7120100"]
    repo.vistos[("cnpj", "11111111000101", "axos_relatorios")] = "novo"
    with pytest.raises(AcaoNegada, match="já foram avaliadas"):
        await garimpeiro.preparar("axos_relatorios", "painel", MANHA)
    repo.importacoes.clear()
    with pytest.raises(AcaoNegada, match="ainda não foi baixada"):
        await garimpeiro.preparar("axos_relatorios", "painel", MANHA)
    # sem a chave do Google, a Receita roda; o Google não
    repo.garimpo["programa_atlas"].update(fonte="google_maps", campanha_id=None)
    with pytest.raises(AcaoNegada, match="GOOGLE_PLACES_API_KEY"):
        await garimpeiro.preparar("programa_atlas", "painel", MANHA)


async def test_limite_de_empresas_por_dia():
    empresas = [empresa_base(f"{i:08d}000101", telefones=(f"+55129991100{i:02d}",)) for i in range(1, 16)]
    ia = avaliacao_json(*[(f"e{i}", "sim", 70, "Ensaios") for i in range(1, 11)])
    repo, claude, _, garimpeiro, _ = montar_cnpj(ia, empresas=empresas)
    rodada = await garimpeiro.executar(await garimpeiro.preparar("axos_relatorios", "painel", MANHA))
    assert rodada["encontradas"] == 10 and rodada["novos"] == 10
    with pytest.raises(AcaoNegada, match="10 empresas de hoje"):
        await garimpeiro.preparar("axos_relatorios", "painel", MANHA)
    amanha = await garimpeiro.preparar("axos_relatorios", "agenda", MANHA + timedelta(days=1))
    assert amanha.uf == "SP" and amanha.limite == 10  # SP ainda tem 5; MG e TO não têm ninguém


async def test_editar_a_fonte_e_o_filtro():
    repo = RepoMemoria()
    axos = repo.nova_campanha(nome="Axos", produto="axos_relatorios")
    salvo = await garimpo_painel.editar(repo, "axos_relatorios", {
        "fonte": "cnpj", "cnaes": ["7120-1/00", "7120100", "9312300"], "palavras": [" Solda ", "solda", "Inspeção"],
        "cnae_secundaria": True, "empresas_por_dia": 50, "campanha_id": axos["id"], "estados": ["SP"],
        "ativo": True}, "user-1")
    assert salvo["cnaes"] == ["7120100", "9312300"] and salvo["palavras"] == ["Solda", "Inspeção"]
    assert salvo["cnae_secundaria"] is True and salvo["empresas_por_dia"] == 50 and salvo["ativo"] is True
    with pytest.raises(AcaoNegada, match="7 números"):
        await garimpo_painel.editar(repo, "axos_relatorios", {"cnaes": ["71201"]}, "u")
    with pytest.raises(AcaoNegada, match="desconhecida na tabela da Receita: 1234567"):
        await garimpo_painel.editar(repo, "axos_relatorios", {"cnaes": ["1234567"]}, "u")
    with pytest.raises(AcaoNegada, match="sem símbolos"):
        await garimpo_painel.editar(repo, "axos_relatorios", {"palavras": ["50%"]}, "u")
    with pytest.raises(AcaoNegada, match="de 10 a 500"):
        await garimpo_painel.editar(repo, "axos_relatorios", {"empresas_por_dia": 5}, "u")
    with pytest.raises(AcaoNegada, match="pelo menos uma atividade"):
        await garimpo_painel.editar(repo, "axos_relatorios", {"cnaes": []}, "u")
    with pytest.raises(AcaoNegada, match="termo de busca"):
        await garimpo_painel.editar(repo, "axos_relatorios", {"fonte": "google_maps", "termos": []}, "u")


async def test_rotas_da_base_cnpj():
    repo, _, _, garimpeiro, _ = montar_cnpj(empresas=[empresa_base("11111111000101")])
    app.state.repo, app.state.garimpeiro = repo, garimpeiro
    app.dependency_overrides[exigir_operador] = lambda: "user-1"
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://teste") as cli:
            dados = (await cli.get("/api/garimpo/servidor")).json()
            assert dados["chave_google"] is False and dados["cnpj"]["referencia"] == "2026-12"
            assert dados["cnpj"]["atualizando"] is None
            assert dados["produtos"]["axos_relatorios"]["restantes"]["SP"] == 1

            r = await cli.patch("/api/garimpo/axos_relatorios", json={"cnaes": ["7120100"], "palavras": ["inspe"]})
            assert r.status_code == 200 and r.json()["palavras"] == ["inspe"]
            assert (await cli.patch("/api/garimpo/axos_relatorios", json={"fonte": "outra"})).status_code == 422

            liberar = threading.Event()
            garimpeiro.cnpj._receita = ReceitaFalsa(espera=liberar)
            r = await cli.post("/api/garimpo/cnpj/atualizar")
            assert r.status_code == 200 and r.json() == {"iniciada": True}
            assert (await cli.post("/api/garimpo/cnpj/atualizar")).status_code == 409  # já está atualizando
            em_andamento = (await cli.get("/api/garimpo/servidor")).json()["cnpj"]["atualizando"]
            assert em_andamento is not None
            liberar.set()
            await garimpeiro.cnpj._tarefa
            assert repo.importacoes[-1]["origem"] == "painel" and repo.importacoes[-1]["terminada_em"]
    finally:
        app.dependency_overrides.clear()
