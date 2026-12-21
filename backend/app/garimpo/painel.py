"""O que o painel faz no garimpo: editar a configuração de um produto e ver o que só o servidor sabe."""

from __future__ import annotations

import re

from app.garimpo.filtro import para_busca
from app.garimpo.servico import Garimpeiro
from app.garimpo.ufs import ESTADOS
from app.horario import agora
from app.repo import Repo
from app.servicos.painel import AcaoNegada

MAX_TERMOS = 10
MAX_BUSCAS_DIA = 60
MAX_CNAES = 20
MAX_PALAVRAS = 20
EMPRESAS_DIA = (10, 500)
FONTES = ("cnpj", "google_maps")
_PALAVRA = re.compile(r"^[0-9A-Za-zÀ-ÿ' -]+$")


def _sem_repetir(itens: list[str], chave=str.lower) -> list[str]:
    saida: list[str] = []
    for item in itens:
        if chave(item) not in (chave(s) for s in saida):
            saida.append(item)
    return saida


async def validar(repo: Repo, produto: str, campos: dict, atual: dict) -> dict:
    saida: dict = {}
    if campos.get("fonte") is not None:
        if campos["fonte"] not in FONTES:
            raise AcaoNegada("Fonte desconhecida.")
        saida["fonte"] = campos["fonte"]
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
            termos.append(termo)
        termos = _sem_repetir(termos)
        if len(termos) > MAX_TERMOS:
            raise AcaoNegada(f"Use no máximo {MAX_TERMOS} termos de busca.")
        saida["termos"] = termos
    if "cnaes" in campos and campos["cnaes"] is not None:
        cnaes = []
        for bruto in campos["cnaes"]:
            codigo = re.sub(r"\D", "", str(bruto))
            if len(codigo) != 7:
                raise AcaoNegada(f"Atividade inválida: {bruto}. O código CNAE tem 7 números, como 7120-1/00.")
            if codigo not in cnaes:
                cnaes.append(codigo)
        if len(cnaes) > MAX_CNAES:
            raise AcaoNegada(f"Use no máximo {MAX_CNAES} atividades.")
        conhecidos = await repo.cnaes_conhecidos(cnaes)
        if desconhecidos := [c for c in cnaes if c not in conhecidos]:
            raise AcaoNegada(f"Atividade desconhecida na tabela da Receita: {', '.join(desconhecidos)}.")
        saida["cnaes"] = cnaes
    if "palavras" in campos and campos["palavras"] is not None:
        palavras = []
        for bruto in campos["palavras"]:
            palavra = " ".join(str(bruto).split())
            if not palavra:
                continue
            if not (2 <= len(palavra) <= 40 and _PALAVRA.match(palavra) and para_busca(palavra)):
                raise AcaoNegada("Cada palavra precisa ter de 2 a 40 letras, sem símbolos.")
            palavras.append(palavra)
        palavras = _sem_repetir(palavras, chave=para_busca)
        if len(palavras) > MAX_PALAVRAS:
            raise AcaoNegada(f"Use no máximo {MAX_PALAVRAS} palavras.")
        saida["palavras"] = palavras
    if campos.get("cnae_secundaria") is not None:
        saida["cnae_secundaria"] = bool(campos["cnae_secundaria"])
    if campos.get("buscas_por_dia") is not None:
        n = campos["buscas_por_dia"]
        if not isinstance(n, int) or not 1 <= n <= MAX_BUSCAS_DIA:
            raise AcaoNegada(f"As buscas por dia vão de 1 a {MAX_BUSCAS_DIA}.")
        saida["buscas_por_dia"] = n
    if campos.get("empresas_por_dia") is not None:
        n = campos["empresas_por_dia"]
        if not isinstance(n, int) or not EMPRESAS_DIA[0] <= n <= EMPRESAS_DIA[1]:
            raise AcaoNegada(f"As empresas por dia vão de {EMPRESAS_DIA[0]} a {EMPRESAS_DIA[1]}.")
        saida["empresas_por_dia"] = n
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
        if final.get("fonte") == "cnpj" and not final.get("cnaes"):
            raise AcaoNegada("Para ligar o garimpo pela Receita, escolha pelo menos uma atividade (CNAE).")
        if final.get("fonte") != "cnpj" and not final.get("termos"):
            raise AcaoNegada("Para ligar o garimpo pelo Google Maps, escreva pelo menos um termo de busca.")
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
    """Chaves, limites, hora da rodada, a base da Receita e, por produto, o que está rodando e o próximo estado."""
    momento = agora(garimpeiro.fuso)
    hoje, mes = await garimpeiro.usados(momento)
    cnpj = garimpeiro.cnpj
    produtos = {}
    for cfg in await garimpeiro.repo.garimpo_config():
        produto = cfg["produto"]
        usados = hoje.get(produto, {})
        info = {
            "rodando": produto in garimpeiro.rodando,
            "buscas_hoje": usados.get("buscas", 0),
            "empresas_hoje": usados.get("empresas", 0),
            "restantes": None,
            "base_cobre": None,
        }
        if cfg.get("fonte") == "cnpj" and cnpj is not None:
            restantes = await cnpj.restantes(produto, cfg)
            info["restantes"] = {uf: restantes.get(uf, 0) for uf in cfg["estados"]}
            info["base_cobre"] = await cnpj.cobre(produto, cfg)
            info["proximo_uf"] = await garimpeiro.proximo_uf(produto, cfg, restantes)
        else:
            info["proximo_uf"] = await garimpeiro.proximo_uf(produto, cfg)
        produtos[produto] = info
    return {
        "chave_google": garimpeiro.google is not None,
        "teto_mes": garimpeiro.teto_mes,
        "buscas_mes": mes,
        "hora": garimpeiro.hora,
        "cnpj": await cnpj.situacao() if cnpj is not None else None,
        "produtos": produtos,
    }


async def atualizar_base(garimpeiro: Garimpeiro) -> dict:
    """Começa a atualização da base da Receita em segundo plano (pedido do painel)."""
    if garimpeiro.cnpj is None:
        raise AcaoNegada("A base da Receita Federal não está ligada neste servidor.")
    garimpeiro.cnpj.iniciar("painel", await garimpeiro.repo.garimpo_config())
    return {"iniciada": True}
