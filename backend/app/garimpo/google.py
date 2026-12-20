"""Fonte Google Maps: API oficial do Google Places (Text Search, versão nova).

Cada página traz até 20 empresas e conta como uma busca cobrada. Pedindo telefone e site, a busca
entra na faixa Enterprise do Google (cerca de 1.000 grátis por mês). Conferir a tabela de preços
do Google antes de aumentar o teto mensal (GARIMPO_TETO_BUSCAS_MES).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

import httpx

URL = "https://places.googleapis.com/v1/places:searchText"
CAMPOS = ",".join([
    "places.id", "places.displayName", "places.internationalPhoneNumber", "places.nationalPhoneNumber",
    "places.formattedAddress", "places.addressComponents", "places.websiteUri", "places.businessStatus",
    "places.types", "places.primaryTypeDisplayName", "nextPageToken",
])


@dataclass
class Empresa:
    fonte: str
    id_externo: str
    nome: str
    telefone: str | None = None
    endereco: str | None = None
    cidade: str | None = None
    uf: str | None = None
    site: str | None = None
    categoria: str | None = None
    tipos: list[str] = field(default_factory=list)
    situacao: str | None = None  # OPERATIONAL, CLOSED_TEMPORARILY, CLOSED_PERMANENTLY


@dataclass
class Pagina:
    empresas: list[Empresa]
    proxima: str | None = None


class ErroFonte(Exception):
    """A fonte recusou ou falhou: a rodada para de buscar e guarda o motivo."""


def _componente(componentes: list[dict], tipo: str, campo: str = "longText") -> str | None:
    for c in componentes:
        if tipo in (c.get("types") or []):
            return c.get(campo) or None
    return None


def empresa_do_google(lugar: dict) -> Empresa:
    componentes = lugar.get("addressComponents") or []
    uf = _componente(componentes, "administrative_area_level_1", "shortText")
    return Empresa(
        fonte="google_maps",
        id_externo=lugar["id"],
        nome=(lugar.get("displayName") or {}).get("text") or "",
        telefone=lugar.get("internationalPhoneNumber") or lugar.get("nationalPhoneNumber"),
        endereco=lugar.get("formattedAddress"),
        cidade=_componente(componentes, "administrative_area_level_2") or _componente(componentes, "locality"),
        uf=uf.upper() if uf and len(uf) == 2 else None,
        site=lugar.get("websiteUri"),
        categoria=(lugar.get("primaryTypeDisplayName") or {}).get("text"),
        tipos=list(lugar.get("types") or []),
        situacao=lugar.get("businessStatus"),
    )


class GooglePlaces:
    nome = "google_maps"

    def __init__(self, api_key: str, timeout: float = 20.0, espera_pagina_seg: float = 1.0,
                 http: httpx.AsyncClient | None = None) -> None:
        if not api_key:
            raise RuntimeError("GOOGLE_PLACES_API_KEY precisa estar no ambiente.")
        self._chave = api_key
        self._espera = espera_pagina_seg
        self._http = http or httpx.AsyncClient(timeout=timeout)

    async def buscar(self, consulta: str, pagina: str | None = None) -> Pagina:
        corpo: dict = {"textQuery": consulta, "languageCode": "pt-BR", "regionCode": "BR", "pageSize": 20}
        if pagina:
            corpo["pageToken"] = pagina
            await asyncio.sleep(self._espera)  # a página seguinte pode levar um instante para ficar pronta
        try:
            r = await self._http.post(URL, json=corpo, headers={
                "X-Goog-Api-Key": self._chave, "X-Goog-FieldMask": CAMPOS})
        except httpx.HTTPError as e:
            raise ErroFonte(f"Não consegui falar com o Google ({type(e).__name__}).") from e
        if r.status_code in (401, 403):
            raise ErroFonte("O Google recusou a chave. Confira a GOOGLE_PLACES_API_KEY e se a "
                            "Places API (New) está ligada no projeto do Google Cloud.")
        if r.status_code == 429:
            raise ErroFonte("O Google limitou as buscas por agora (429). A próxima rodada tenta de novo.")
        if r.status_code >= 400:
            raise ErroFonte(f"O Google respondeu com erro {r.status_code}.")
        dados = r.json()
        lugares = [l for l in dados.get("places") or [] if l.get("id")]
        return Pagina([empresa_do_google(l) for l in lugares], dados.get("nextPageToken") or None)

    async def fechar(self) -> None:
        await self._http.aclose()
