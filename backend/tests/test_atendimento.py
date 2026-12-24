import pytest


@pytest.mark.digitando_real
def test_tempo_digitando_fica_entre_2_5_e_3_5_segundos():
    from app.servicos.atendimento import tempo_digitando_ms
    assert all(tempo_digitando_ms("Oi") == 2500 for _ in range(20))
    assert all(tempo_digitando_ms("x" * 2000) == 3500 for _ in range(20))
    medios = [tempo_digitando_ms("x" * 67) for _ in range(50)]
    assert all(2500 <= t <= 3500 for t in medios) and len(set(medios)) > 1


async def test_protegido_marca_lidas_so_para_permitidos():
    from app.whatsapp.base import ProviderProtegido

    class Real:
        def __init__(self):
            self.lidas = []

        async def marcar_lidas(self, instancia, telefone, ids):
            self.lidas.append((telefone, ids))

    real = Real()
    p = ProviderProtegido(real, modo_teste=True, permitidos={"+5512978138934"})
    await p.marcar_lidas("inst", "+5512978138934", ["A1"])
    await p.marcar_lidas("inst", "+5511999990000", ["B1"])
    assert real.lidas == [("+5512978138934", ["A1"])]


def test_nome_de_pessoa_do_perfil_do_whatsapp():
    from app.servicos.atendimento import nome_de_pessoa
    assert nome_de_pessoa("Juliana Souza") == "Juliana"
    assert nome_de_pessoa("joão 🚤") == "João"
    assert nome_de_pessoa("Marina Porto Azul") is None
    assert nome_de_pessoa("Inspeções Vale LTDA") is None
    assert nome_de_pessoa("ATENDIMENTO") is None
    assert nome_de_pessoa("") is None
    assert nome_de_pessoa(None) is None
