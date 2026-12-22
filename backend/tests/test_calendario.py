from datetime import date, datetime

from app.agente.calendario import dia_sem_conversa, pascoa, por_extenso, proximos_dias_uteis


def test_pascoa():
    assert pascoa(2026) == date(2026, 4, 5)
    assert pascoa(2027) == date(2027, 3, 28)


def test_fim_de_ano_pula_fim_de_semana_feriado_e_vespera():
    dias = proximos_dias_uteis(datetime(2026, 12, 21, 20, 50))  # segunda à noite
    assert [por_extenso(d) for d in dias] == [
        "terça-feira 22/12", "quarta-feira 23/12", "segunda-feira 28/12", "terça-feira 29/12",
        "quarta-feira 30/12", "segunda-feira 04/01"]


def test_carnaval_cinzas_sexta_santa_e_corpus_christi_nao_entram():
    for dia in (date(2027, 2, 8), date(2027, 2, 9), date(2027, 2, 10), date(2027, 3, 26), date(2027, 5, 27)):
        assert dia_sem_conversa(dia)
    assert not dia_sem_conversa(date(2027, 2, 11))  # quinta depois das Cinzas


def test_prompt_leva_os_dias_uteis():
    from app.agente.prompt import bloco_variavel
    texto = bloco_variavel({"empresa": "Marina Teste"}, datetime(2026, 12, 22, 15, 10))
    assert "Próximos dias úteis: quarta-feira 23/12, segunda-feira 28/12" in texto
    assert "sexta-feira 25/12" not in texto and "sábado" not in texto.split("Agora:")[0]
