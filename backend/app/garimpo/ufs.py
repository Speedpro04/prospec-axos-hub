"""Os 27 estados, na ordem alfabética das siglas."""

ESTADOS: dict[str, str] = {
    "AC": "Acre", "AL": "Alagoas", "AM": "Amazonas", "AP": "Amapá", "BA": "Bahia", "CE": "Ceará",
    "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão",
    "MG": "Minas Gerais", "MS": "Mato Grosso do Sul", "MT": "Mato Grosso", "PA": "Pará",
    "PB": "Paraíba", "PE": "Pernambuco", "PI": "Piauí", "PR": "Paraná", "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte", "RO": "Rondônia", "RR": "Roraima", "RS": "Rio Grande do Sul",
    "SC": "Santa Catarina", "SE": "Sergipe", "SP": "São Paulo", "TO": "Tocantins",
}


def proximo_estado(estados: list[str], ultimo: str | None) -> str | None:
    """Rodízio: o estado depois do último que rodou; volta ao primeiro no fim da lista."""
    if not estados:
        return None
    if ultimo in estados:
        return estados[(estados.index(ultimo) + 1) % len(estados)]
    return estados[0]
