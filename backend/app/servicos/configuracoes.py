"""Configurações do painel: número e tipos de aviso, teto do dia somando os números e alerta de gasto.

Modo de teste e números liberados ficam só no servidor (NUMEROS_PERMITIDOS): aqui só aparecem para leitura.
"""

from __future__ import annotations

from app.avisos import TIPOS_AVISO
from app.config import Config
from app.repo import Repo
from app.servicos.painel import AcaoNegada
from app.telefone import normalizar

TETO_MAXIMO = 100  # dois números com o teto de 50 cada (AGENT.md, seção 8)
BOOLEANOS = tuple(TIPOS_AVISO.values())


def validar(campos: dict) -> dict:
    """Limpa e confere o que veio do painel. Levanta AcaoNegada com a explicação."""
    saida: dict = {}
    if "numero_aviso" in campos:
        bruto = (campos["numero_aviso"] or "").strip()
        numero = normalizar(bruto) if bruto else None
        if bruto and not numero:
            raise AcaoNegada("Número de aviso inválido. Use DDD e número, por exemplo (11) 98888-7777.")
        saida["numero_aviso"] = numero
    for chave in BOOLEANOS:
        if campos.get(chave) is not None:
            saida[chave] = bool(campos[chave])
    if campos.get("teto_envios_dia") is not None:
        teto = campos["teto_envios_dia"]
        if not isinstance(teto, int) or not 1 <= teto <= TETO_MAXIMO:
            raise AcaoNegada(f"O teto do dia vai de 1 a {TETO_MAXIMO} abordagens.")
        saida["teto_envios_dia"] = teto
    if "alerta_gasto_reais" in campos:
        valor = campos["alerta_gasto_reais"]
        if valor is None:
            saida.update(alerta_gasto_reais=None, alerta_cotacao=None)
        else:
            cotacao = campos.get("alerta_cotacao")
            if not valor or valor <= 0 or valor > 100_000:
                raise AcaoNegada("O alerta de gasto precisa ser um valor em reais maior que zero.")
            if not cotacao or cotacao <= 0 or cotacao > 100:
                raise AcaoNegada("Falta a cotação do dólar para converter o alerta.")
            saida.update(alerta_gasto_reais=round(float(valor), 2), alerta_cotacao=round(float(cotacao), 4))
    return saida


async def editar(repo: Repo, campos: dict, quem: str) -> dict:
    mudancas = validar(campos)
    if not mudancas:
        return await repo.configuracoes()
    atual = await repo.configuracoes()
    if "alerta_gasto_reais" in mudancas and mudancas["alerta_gasto_reais"] != atual.get("alerta_gasto_reais"):
        mudancas["alerta_gasto_avisado_em"] = None  # alerta novo: pode avisar de novo neste mês
    return await repo.salvar_configuracoes({**mudancas, "atualizado_por": quem})


def servidor(cfg: Config) -> dict:
    """O que só o servidor define (o painel mostra, mas não muda)."""
    return {
        "modo_teste": cfg.modo_teste,
        "numeros_permitidos": sorted(cfg.permitidos),
        "numero_aviso_servidor": cfg.numero_aviso_marcos or None,
        "modelo": cfg.modelo,
        "worker_ativo": cfg.worker_ativo,
    }
