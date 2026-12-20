import logging

from app.logs import EsconderTokenWebhook, mascarar


def test_mascara_o_token_no_caminho():
    assert mascarar("/webhook/evolution/abc-123_X") == "/webhook/evolution/***"
    assert mascarar("/webhook/evolution/abc?x=1") == "/webhook/evolution/***?x=1"
    assert mascarar("/api/verificacoes") == "/api/verificacoes"


def test_filtro_troca_o_token_na_linha_do_uvicorn():
    # Mesmo formato que o uvicorn usa no log de acesso.
    registro = logging.LogRecord(
        "uvicorn.access", logging.INFO, __file__, 1,
        '%s - "%s %s HTTP/%s" %d',
        ("10.0.0.1:5000", "POST", "/webhook/evolution/segredo-de-verdade", "1.1", 200),
        None,
    )
    assert EsconderTokenWebhook().filter(registro) is True
    linha = registro.getMessage()
    assert "segredo-de-verdade" not in linha
    assert "/webhook/evolution/***" in linha


def test_main_liga_o_filtro_no_log_de_acesso():
    import app.main  # noqa: F401

    filtros = logging.getLogger("uvicorn.access").filters
    assert any(isinstance(f, EsconderTokenWebhook) for f in filtros)
