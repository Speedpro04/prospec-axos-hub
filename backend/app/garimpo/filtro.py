"""O filtro da base de CNPJ de um produto: atividades (CNAE), atividade secundária e palavras no nome.

A regra de `bate` é a mesma da função public.garimpo_cnpj_candidatas (migration 20261221010000).
"""

from __future__ import annotations

import re
import unicodedata


def para_busca(texto: str) -> str:
    """Maiúsculas, sem acento e sem pontuação: "Náutica & Cia." vira "NAUTICA CIA"."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^A-Za-z0-9]+", " ", sem_acento).upper().split())


def filtro_de(cfg: dict) -> dict:
    """O filtro de uma configuração de garimpo, normalizado (dá para comparar e guardar)."""
    palavras = sorted({p for p in (para_busca(x) for x in cfg.get("palavras") or []) if p})
    return {"cnaes": sorted(set(cfg.get("cnaes") or [])), "secundaria": bool(cfg.get("cnae_secundaria")),
            "palavras": palavras}


def bate(empresa: dict, filtro: dict) -> bool:
    """A empresa da base serve para este filtro?"""
    cnaes = filtro["cnaes"]
    if empresa["cnae_principal"] not in cnaes and not (
            filtro["secundaria"] and set(empresa["cnaes_secundarios"]).intersection(cnaes)):
        return False
    palavras = filtro["palavras"]
    return not palavras or any(p in empresa["nome_busca"] for p in palavras)


def cobre(antigo: dict | None, novo: dict) -> bool:
    """Tudo o que o filtro novo pega já estava no filtro com que a base foi baixada?"""
    if not antigo:
        return False
    if not set(novo["cnaes"]) <= set(antigo["cnaes"]):
        return False
    if novo["secundaria"] and not antigo["secundaria"]:
        return False
    if not antigo["palavras"]:
        return True
    # uma palavra nova só está coberta se alguma palavra antiga estiver dentro dela
    return bool(novo["palavras"]) and all(any(a in n for a in antigo["palavras"]) for n in novo["palavras"])
