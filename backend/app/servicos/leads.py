"""Tela de Leads: importar planilha e ações em lote (PAINEL.md, seção 4.4; PRD RF01 e RF02).

A planilha é lida e mapeada no navegador; aqui chegam as linhas já com os campos certos.
O backend confere de novo tudo antes de gravar (o que vem do navegador não é confiável):
- telefone normalizado para E.164 (+55...);
- repetido na própria planilha, já na base ou em opt-out não entra;
- os leads entram em "novo" (só cadastrar) ou "na_fila" (o worker começa a abordar).
"""

from __future__ import annotations

import re

from app.repo import Repo
from app.servicos.painel import AcaoNegada, NaoEncontrado
from app.telefone import normalizar

LIMITE_LINHAS = 5000

# só quem ainda não foi abordado muda de campanha: a conversa fica no número do produto em que começou
STATUS_MOVIVEIS = {"novo", "na_fila"}
ACOES_LOTE = {
    "tirar_da_fila": ({"status": "novo"}, {"na_fila"}),
    "colocar_na_fila": ({"status": "na_fila"}, {"novo"}),
}

_UF = re.compile(r"^[A-Z]{2}$")


def _texto(valor: object, limite: int) -> str | None:
    if valor is None:
        return None
    limpo = " ".join(str(valor).split())[:limite]
    return limpo or None


def _uf(valor: object) -> str | None:
    texto = (_texto(valor, 10) or "").upper()
    return texto if _UF.match(texto) else None


async def importar(repo: Repo, campanha_id: str, linhas: list[dict], gravar: bool, na_fila: bool) -> dict:
    """Confere as linhas e, se `gravar`, grava as válidas. Devolve o resumo e os problemas."""
    if len(linhas) > LIMITE_LINHAS:
        raise AcaoNegada(f"A planilha tem {len(linhas)} linhas. Importe no máximo {LIMITE_LINHAS} por vez.")
    campanha = await repo.campanha(campanha_id)
    if campanha is None:
        raise NaoEncontrado("Campanha não encontrada.")

    problemas: list[dict] = []
    candidatos: list[tuple[int, str, dict]] = []  # (linha, telefone como veio, lead)
    vistos: set[str] = set()
    for indice, linha in enumerate(linhas):
        bruto = _texto(linha.get("telefone"), 100) or ""
        telefone = normalizar(bruto)
        if telefone is None:
            problemas.append({"indice": indice, "telefone": bruto, "motivo": "telefone inválido"})
            continue
        if telefone in vistos:
            problemas.append({"indice": indice, "telefone": bruto, "motivo": "repetido na planilha"})
            continue
        vistos.add(telefone)
        candidatos.append((indice, bruto, {
            "campanha_id": campanha_id,
            "telefone": telefone,
            "nome": _texto(linha.get("nome"), 200),
            "empresa": _texto(linha.get("empresa"), 200),
            "cidade": _texto(linha.get("cidade"), 100),
            "uf": _uf(linha.get("uf")),
            "observacao": _texto(linha.get("observacao"), 1000),
            "origem": "csv",
            "status": "na_fila" if na_fila else "novo",
        }))

    telefones = [c["telefone"] for _, _, c in candidatos]
    na_base = await repo.telefones_na_base(telefones)
    em_optout = await repo.telefones_em_optout(telefones)
    validos: list[dict] = []
    for indice, bruto, c in candidatos:
        if c["telefone"] in em_optout:
            problemas.append({"indice": indice, "telefone": bruto, "motivo": "em opt-out"})
        elif c["telefone"] in na_base:
            problemas.append({"indice": indice, "telefone": bruto, "motivo": "já está na base"})
        else:
            validos.append(c)

    importados = await repo.inserir_leads(validos) if gravar and validos else 0
    problemas.sort(key=lambda p: p["indice"])
    conta = lambda *motivos: sum(1 for p in problemas if p["motivo"] in motivos)  # noqa: E731
    return {
        "total": len(linhas),
        "validos": len(validos),
        "duplicados": conta("repetido na planilha", "já está na base"),
        "invalidos": conta("telefone inválido"),
        "optout": conta("em opt-out"),
        "importados": importados if gravar else None,
        "problemas": problemas,
    }


async def acao_em_lote(repo: Repo, ids: list[str], acao: str, campanha_id: str | None = None) -> dict:
    ids = list(dict.fromkeys(ids))  # sem repetidos, na ordem
    if acao == "mover":
        if not campanha_id or await repo.campanha(campanha_id) is None:
            raise NaoEncontrado("Campanha de destino não encontrada.")
        mudaram = await repo.atualizar_leads_lote(ids, {"campanha_id": campanha_id}, STATUS_MOVIVEIS)
    elif acao in ACOES_LOTE:
        campos, permitidos = ACOES_LOTE[acao]
        mudaram = await repo.atualizar_leads_lote(ids, campos, permitidos)
    else:
        raise AcaoNegada("Ação desconhecida.")
    return {"alterados": mudaram, "ignorados": len(ids) - mudaram}
