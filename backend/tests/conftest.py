import pytest

from app.agente.nucleo import Agente
from app.repo import RepoMemoria
from app.servicos.atendimento import Atendimento
from app.whatsapp.base import ProviderProtegido
from tests.fakes import ClaudeFalso, EvolutionFalsa

TESTE = "+5512999990000"
MARCOS = "+5512988880000"


@pytest.fixture(autouse=True)
def digitando_rapido(request, monkeypatch):
    """Nos testes o "digitando..." não espera de verdade (de 2,5 a 3,5 s por resposta), a não ser com a marca."""
    if request.node.get_closest_marker("digitando_real") is None:
        from app.servicos import atendimento
        monkeypatch.setattr(atendimento, "DIGITANDO_MIN_MS", 0)
        monkeypatch.setattr(atendimento, "DIGITANDO_MAX_MS", 0)


@pytest.fixture
def montar():
    """Cria repo, Evolution falsa, Claude falso e o Atendimento já ligados."""

    def _montar(*respostas, permitidos=(TESTE, MARCOS), modo_teste=True):
        repo = RepoMemoria()
        evo = EvolutionFalsa()
        claude = ClaudeFalso(*respostas)
        agente = Agente(claude, "claude-haiku-5-5", "low", 4)
        whatsapp = ProviderProtegido(evo, modo_teste, set(permitidos))
        atendimento = Atendimento(repo=repo, whatsapp=whatsapp, agente=agente, fuso="America/Sao_Paulo",
                                  numero_aviso=MARCOS, espera_seg=0.01)
        campanha = repo.nova_campanha(nome="Atlas marinas", site_url="https://yachtsatlas.online",
                                      roteiro="Qualificar marinas com barcos acima de 45 pés.")
        return repo, evo, claude, atendimento, campanha

    return _montar
