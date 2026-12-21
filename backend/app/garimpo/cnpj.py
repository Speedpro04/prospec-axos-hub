"""Fonte CNPJ: a base da Receita Federal, guardada no banco (public.cnpj_empresas) e atualizada por mês.

A base só tem as empresas ativas, com telefone, que servem ao filtro de algum produto que usa esta
fonte (atividades, atividade secundária e palavras no nome). A Receita publica um mês novo por volta
do meio do mês; o garimpeiro confere de tempos em tempos e, se tiver mês novo (ou se o filtro de um
produto pede empresas que a base não tem), baixa de novo. Uma atualização lê cerca de 7 GB e leva
perto de uma hora. Enquanto isso, a base anterior continua valendo.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from app.garimpo.empresa import Empresa
from app.garimpo.filtro import cobre, filtro_de
from app.garimpo.receita import ErroReceita, Progresso, Receita
from app.repo import Repo
from app.servicos.painel import AcaoNegada

log = logging.getLogger(__name__)

NOME = "cnpj"
VERIFICAR_A_CADA = timedelta(hours=6)
ESPERA_DEPOIS_DE_FALHA = timedelta(hours=24)
CNAES_NA_RECEITA = 1300  # a tabela oficial tem 1.359; a migration traz só as dos dois produtos
PORTES = {"01": "micro empresa", "03": "empresa de pequeno porte", "05": "média ou grande"}


def formatar_cnpj(cnpj: str) -> str:
    c = cnpj.zfill(14)
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


def filtros_dos_produtos(configs: list[dict]) -> dict[str, dict]:
    """O filtro de cada produto que usa a Receita e tem atividade escolhida."""
    return {cfg["produto"]: filtro_de(cfg) for cfg in configs if cfg.get("fonte") == NOME and cfg.get("cnaes")}


def empresa_da_base(linha: dict) -> Empresa:
    fantasia, razao = linha.get("nome_fantasia"), linha.get("razao_social")
    telefones = list(linha.get("telefones") or [])
    return Empresa(
        fonte=NOME, id_externo=linha["cnpj"], nome=fantasia or razao or "",
        telefone=telefones[0] if telefones else None, telefones=telefones,
        endereco=linha.get("endereco"), cidade=linha.get("cidade"), uf=linha.get("uf"),
        categoria=linha.get("atividade"), atividades=list(linha.get("outras_atividades") or []),
        razao_social=razao if fantasia and razao and razao != fantasia else None,
        documento=formatar_cnpj(linha["cnpj"]), porte=PORTES.get(linha.get("porte") or ""),
        situacao="ATIVA",
    )


class BaseCnpj:
    nome = NOME

    def __init__(self, repo: Repo, receita: Receita | None = None, automatico: bool = True) -> None:
        self.repo = repo
        self._receita = receita
        self.automatico = automatico
        self.progresso: Progresso | None = None   # preenchido só enquanto atualiza
        self.publicado: str | None = None         # último mês visto na Receita
        self._verificado_em: datetime | None = None
        self._tarefa: asyncio.Task | None = None

    @property
    def receita(self) -> Receita:
        if self._receita is None:
            self._receita = Receita()
        return self._receita

    @property
    def atualizando(self) -> bool:
        return self.progresso is not None

    # --- situação ------------------------------------------------------------
    async def base(self) -> dict | None:
        """A última atualização que terminou bem (a base que está valendo)."""
        return await self.repo.ultima_importacao_cnpj(so_completas=True)

    async def situacao(self) -> dict:
        base = await self.base()
        ultima = await self.repo.ultima_importacao_cnpj(so_completas=False)
        falha = ultima if ultima and ultima.get("erro") and ultima.get("terminada_em") else None
        p = self.progresso
        return {
            "referencia": base["referencia"] if base else None,
            "empresas": base["empresas"] if base else 0,
            "atualizada_em": base["terminada_em"].isoformat() if base else None,
            "publicado": self.publicado,
            "automatico": self.automatico,
            "atualizando": {"etapa": p.etapa, "lidos": p.lidos, "total": p.total} if p else None,
            "ultimo_erro": {"quando": falha["terminada_em"].isoformat(), "erro": falha["erro"]} if falha else None,
        }

    async def cobre(self, produto: str, cfg: dict) -> bool:
        """A base atual já tem tudo o que o filtro do produto pede?"""
        base = await self.base()
        return bool(base) and cobre((base.get("filtros") or {}).get(produto), filtro_de(cfg))

    async def completar_cnaes(self) -> int:
        """Completa a tabela de atividades com o Cnaes.zip da Receita (22 KB), se ainda estiver parcial."""
        if await self.repo.total_cnaes() >= CNAES_NA_RECEITA:
            return 0
        try:
            mes = await asyncio.to_thread(self.receita.ultimo_mes)
            descricoes = await asyncio.to_thread(self.receita.tabela, mes, "Cnaes.zip")
        except ErroReceita as e:
            log.warning("Não deu para baixar a tabela de atividades da Receita: %s", e)
            return 0
        await self.repo.salvar_cnaes(descricoes)
        return len(descricoes)

    # --- garimpo -------------------------------------------------------------
    async def restantes(self, produto: str, cfg: dict) -> dict[str, int]:
        """Por estado, quantas empresas da base ainda não foram avaliadas para o produto."""
        f = filtro_de(cfg)
        if not f["cnaes"]:
            return {}
        return await self.repo.cnpj_restantes(produto, f["cnaes"], f["secundaria"], f["palavras"])

    async def candidatas(self, produto: str, uf: str, cfg: dict, limite: int) -> list[Empresa]:
        f = filtro_de(cfg)
        linhas = await self.repo.cnpj_candidatas(produto, uf, f["cnaes"], f["secundaria"], f["palavras"], limite)
        return [empresa_da_base(l) for l in linhas]

    # --- atualização ---------------------------------------------------------
    async def verificar(self, configs: list[dict], momento: datetime | None = None) -> str | None:
        """Começa a atualização sozinha quando a Receita publica um mês novo ou um filtro pede mais."""
        momento = momento or datetime.now(timezone.utc)
        filtros = filtros_dos_produtos(configs)
        if not self.automatico or self.atualizando or not filtros:
            return None
        if self._verificado_em and momento - self._verificado_em < VERIFICAR_A_CADA:
            return None
        self._verificado_em = momento
        ultima = await self.repo.ultima_importacao_cnpj(so_completas=False)
        if ultima and ultima.get("erro") and ultima.get("terminada_em") \
                and momento - ultima["terminada_em"] < ESPERA_DEPOIS_DE_FALHA:
            return None  # a última tentativa falhou há pouco: espera um dia para não insistir
        base = await self.base()
        if base is None:
            motivo = "a base ainda não existe"
        elif not all(cobre((base.get("filtros") or {}).get(p), f) for p, f in filtros.items()):
            motivo = "o filtro de um produto pede empresas que a base não tem"
        else:
            try:
                self.publicado = await asyncio.to_thread(self.receita.ultimo_mes)
            except ErroReceita as e:
                log.warning("Não deu para ver o mês publicado pela Receita: %s", e)
                return None
            if self.publicado <= base["referencia"]:
                return None
            motivo = f"a Receita publicou {self.publicado}"
        self.iniciar("agenda", configs)
        return motivo

    def iniciar(self, origem: str, configs: list[dict]) -> None:
        """Atualiza em segundo plano (o painel acompanha pela situação)."""
        if self.atualizando:
            raise AcaoNegada("A base da Receita já está sendo atualizada. Espere terminar.")
        filtros = filtros_dos_produtos(configs)
        if not filtros:
            raise AcaoNegada("Nenhum produto usa a Receita com atividade (CNAE) escolhida.")
        self.progresso = Progresso(etapa="começando")
        self._tarefa = asyncio.create_task(self.atualizar(origem, filtros))

    async def atualizar(self, origem: str, filtros: dict[str, dict]) -> dict:
        """Baixa o mês mais novo da Receita e troca a base. Termina gravada, com o erro, se falhar."""
        self.progresso = self.progresso or Progresso(etapa="começando")
        cnaes = sorted({c for f in filtros.values() for c in f["cnaes"]})
        importacao = await self.repo.criar_importacao_cnpj({"origem": origem, "cnaes": cnaes, "filtros": filtros})
        final: dict
        try:
            resultado = await asyncio.to_thread(self.receita.baixar_base, filtros, None, self.progresso)
            self.progresso.comecar("gravando", 1)
            await self.repo.salvar_cnaes(resultado.cnaes)
            linhas = [{**e, "importacao": importacao["id"]} for e in resultado.empresas]
            await self.repo.salvar_cnpj_empresas(linhas)
            apagadas = await self.repo.apagar_cnpj_de_outras_importacoes(importacao["id"])
            final = {"referencia": resultado.referencia, "empresas": len(linhas),
                     "estatisticas": {**resultado.estatisticas, "apagadas": apagadas}}
            log.info("Base da Receita atualizada: %s, %d empresas", resultado.referencia, len(linhas))
        except ErroReceita as e:
            final = {"erro": str(e)[:500]}
            log.warning("Atualização da base da Receita falhou: %s", e)
        except Exception as e:  # noqa: BLE001 - termina gravada, com o erro, em vez de sumir
            log.exception("Erro inesperado na atualização da base da Receita")
            final = {"erro": f"Erro inesperado: {type(e).__name__}."}
        finally:
            self.progresso = None
        final["terminada_em"] = datetime.now(timezone.utc)
        await self.repo.atualizar_importacao_cnpj(importacao["id"], final)
        return {**importacao, **final}
