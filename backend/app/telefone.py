"""Normalização de telefone para E.164 (padrão Brasil)."""

import re

_SO_DIGITOS = re.compile(r"\D+")


def normalizar(bruto: str | None) -> str | None:
    """Devolve o telefone em E.164 (+55...) ou None se não der para entender.

    Aceita formatos como "(11) 98888-7777", "11988887777", "+55 11 98888-7777",
    "5511988887777" e o JID da Evolution "5511988887777@s.whatsapp.net".
    """
    if not bruto:
        return None
    texto = bruto.split("@", 1)[0].strip()
    internacional = texto.startswith("+")
    digitos = _SO_DIGITOS.sub("", texto)
    if not digitos:
        return None
    if internacional or (digitos.startswith("55") and len(digitos) in (12, 13)):
        numero = digitos
    elif len(digitos) in (10, 11):  # DDD + número
        numero = "55" + digitos
    else:
        return None
    if numero.startswith("55"):
        local = numero[2:]
        if len(local) not in (10, 11) or local[0] == "0":
            return None
    if not 8 <= len(numero) <= 15:
        return None
    return "+" + numero


def para_evolution(e164: str) -> str:
    """A Evolution espera só os dígitos (5511988887777)."""
    return e164.lstrip("+")
