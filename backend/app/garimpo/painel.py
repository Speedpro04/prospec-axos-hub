"""O que o painel faz no garimpo: editar a configuração de um produto e ver o que só o servidor sabe."""

from __future__ import annotations

from app.garimpo.servico import Garimpeiro
from app.garimpo.ufs import ESTADOS
from app.horario import agora
from app.repo import Repo
from app.servicos.painel import AcaoNegada

MAX_TERMOS = 10
MAX_BUSCAS_DIA = 60


async def validar(repo: Repo, produto: str, campos: dict, atual: dict) -> dict:
    saida: dict = {}
    if "estados" in campos and campos["estados"] is not None:
        estados = []
        for uf in campos["estados"]:
            uf = str(uf).strip().upper()
            if uf not in ESTADOS:
                raise AcaoNegada(f"Estado desconhecido: {uf}.")
            if uf not in estados:
                estados.append(uf)
        saida["estados"] = sorted(estados)
    if "termos" in campos and campos["termos"] is not None:
        termos = []
        for termo in campos["termos"]:
            termo = " ".join(str(termo).split())
            if not termo:
                continue
            if not 2 <= len(termo) <= 60:
                raise AcaoNegada("Cada termo de busca precisa ter de 2 a 60 letras.")
            if termo.lower() not in (t.lower() for t in termos):
                termos.append(termo)
        if len(termos) > MAX_TERMOS:
            raise AcaoNegada(f"Use no máximo {MAX_TERMOS} termos de busca.")
        saida["termos"] = termos
    if campos.get("buscas_por_dia") is not None:
        n = campos["buscas_por_dia"]
        if not isinstance(n, int) or not 1 <= n <= MAX_BUSCAS_DIA:
            raise AcaoNegada(f"As buscas por dia vão de 1 a {MAX_BUSCAS_DIA}.")
        saida["buscas_por_dia"] = n
    if "campanha_id" in campos:
        campanha_id = campos["campanha_id"] or None
        if campanha_id:
            campanha = await repo.campanha(campanha_id)
            if not campanha or campanha["produto"] != produto:
                raise AcaoNegada("A campanha escolhida não existe ou é de outro produto.")
        saida["campanha_id"] = campanha_id
    if campos.get("ativo") is not None:
        saida["ativo"] = bool(campos["ativo"])
    final = {**atual, **saida}
    if final.get("ativo"):
        if not final.get("campanha_id"):
            raise AcaoNegada("Para ligar o garimpo, escolha a campanha que recebe os leads.")
        if not final.get("estados"):
            raise AcaoNegada("Para ligar o garimpo, escolha pelo menos um estado.")
        if not final.get("termos"):
            raise AcaoNegada("Para ligar o garimpo, escreva pelo menos um termo de busca.")
    return saida


async def editar(repo: Repo, produto: str, campos: dict, quem: str) -> dict:
    atual = await repo.garimpo_produto(produto)
    if atual is None:
        raise AcaoNegada("Produto desconhecido.")
    mudancas = await validar(repo, produto, campos, atual)
    if not mudancas:
        return atual
    return await repo.salvar_garimpo(produto, {**mudancas, "atualizado_por": quem})


async def servidor(garimpeiro: Garimpeiro) -> dict:
    """Chave do Google, teto do mês, hora da rodada, o que está rodando e o próximo estado de cada produto."""
    momento = agora(garimpeiro.fuso)
    hoje, mes = await garimpeiro.buscas_usadas(momento)
    produtos = {}
    for cfg in await garimpeiro.repo.garimpo_config():
        produto = cfg["produto"]
        produtos[produto] = {
            "proximo_uf": await garimpeiro.proximo_uf(produto, cfg["estados"]),
            "buscas_hoje": hoje.get(produto, 0),
            "rodando": produto in garimpeiro.rodando,
        }
    return {
        "chave_google": garimpeiro.fonte is not None,
        "teto_mes": garimpeiro.teto_mes,
        "buscas_mes": mes,
        "hora": garimpeiro.hora,
        "produtos": produtos,
    }
