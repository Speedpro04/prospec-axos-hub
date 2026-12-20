"""Garimpeiro: uma rodada por produto por dia, num estado de cada vez (rodízio).

Ordem de uma rodada, do mais barato para o mais caro:
1. busca no Google Maps (cada termo, página por página, até o limite de buscas do dia e do mês);
2. descarta o que já foi visto, quem está sem telefone, já está na base ou pediu para sair;
3. a IA avalia o perfil (descarta "nao");
4. confere na Evolution se o número tem WhatsApp (só consulta, não envia nada);
5. grava em leads como "novo", origem garimpo_maps, para o Marcos revisar e colocar na fila.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Protocol

from app.garimpo.avaliacao import Avaliacao, Avaliador, ErroAvaliacao
from app.garimpo.google import Empresa, ErroFonte, Pagina
from app.garimpo.ufs import ESTADOS, proximo_estado
from app.horario import agora
from app.repo import Repo
from app.servicos.painel import AcaoNegada
from app.telefone import normalizar

log = logging.getLogger(__name__)

ORIGEM_LEAD = "garimpo_maps"
PAGINAS_POR_TERMO = 3          # o Google entrega no máximo 60 resultados (3 páginas) por busca
INTERVALO_AGENDA_SEG = 15 * 60


class Fonte(Protocol):
    nome: str

    async def buscar(self, consulta: str, pagina: str | None = None) -> Pagina: ...


@dataclass
class Preparo:
    produto: str
    uf: str
    campanha: dict
    termos: list[str]
    limite: int                  # buscas que esta rodada pode gastar
    origem: str = "agenda"
    momento: datetime | None = None


@dataclass
class Contagem:
    buscas: int = 0
    encontradas: int = 0
    novos: int = 0
    repetidos: int = 0
    sem_telefone: int = 0
    sem_whatsapp: int = 0
    optout: int = 0
    fora_do_perfil: int = 0
    custo_ia_usd: float = 0.0
    erros: list[str] = field(default_factory=list)


def _inicio_do_dia(momento: datetime) -> datetime:
    return momento.replace(hour=0, minute=0, second=0, microsecond=0)


def _inicio_do_mes(momento: datetime) -> datetime:
    return _inicio_do_dia(momento).replace(day=1)


def observacao(e: Empresa, av: Avaliacao | None, whatsapp_conferido: bool) -> str:
    partes = [f"Achado no Google Maps{f' ({e.categoria})' if e.categoria else ''}."]
    if e.endereco:
        partes.append(e.endereco + ".")
    if e.site:
        partes.append(f"Site: {e.site}.")
    if av and av.motivo:
        partes.append(f"Avaliação da IA ({av.perfil}): {av.motivo}")
    if not whatsapp_conferido:
        partes.append("WhatsApp não conferido.")
    return " ".join(partes)[:600]


def _somar(total: dict, parcial: dict) -> None:
    for k, v in parcial.items():
        total[k] = total.get(k, 0) + v


class Garimpeiro:
    def __init__(self, repo: Repo, fonte: Fonte | None, avaliador: Avaliador, whatsapp, fuso: str,
                 teto_mes: int = 900, hora: int = 7) -> None:
        self.repo = repo
        self.fonte = fonte
        self.avaliador = avaliador
        self.whatsapp = whatsapp
        self.fuso = fuso
        self.teto_mes = teto_mes
        self.hora = hora
        self.rodando: set[str] = set()
        self._tarefas: set[asyncio.Task] = set()

    # --- limites e estado ----------------------------------------------------
    async def buscas_usadas(self, momento: datetime) -> tuple[dict[str, int], int]:
        """Buscas de hoje por produto e o total do mês (todos os produtos)."""
        hoje = _inicio_do_dia(momento)
        rodadas = await self.repo.rodadas_garimpo_desde(_inicio_do_mes(momento).astimezone(timezone.utc))
        por_produto: dict[str, int] = {}
        for r in rodadas:
            if r["iniciada_em"] >= hoje:
                por_produto[r["produto"]] = por_produto.get(r["produto"], 0) + int(r["buscas"] or 0)
        return por_produto, sum(int(r["buscas"] or 0) for r in rodadas)

    async def proximo_uf(self, produto: str, estados: list[str]) -> str | None:
        ultima = await self.repo.ultima_rodada_garimpo(produto)
        return proximo_estado(estados, ultima["uf"] if ultima else None)

    async def preparar(self, produto: str, origem: str, momento: datetime | None = None) -> Preparo:
        """Confere se dá para rodar agora. Levanta AcaoNegada com o motivo, em português."""
        momento = momento or agora(self.fuso)
        if self.fonte is None:
            raise AcaoNegada("Falta a chave do Google (GOOGLE_PLACES_API_KEY no servidor). Sem ela o garimpo não roda.")
        if produto in self.rodando:
            raise AcaoNegada("Já tem uma rodada deste produto em andamento. Espere ela terminar.")
        cfg = await self.repo.garimpo_produto(produto)
        if not cfg:
            raise AcaoNegada("Produto desconhecido.")
        if not cfg["campanha_id"]:
            raise AcaoNegada("Escolha a campanha que recebe os leads do garimpo.")
        campanha = await self.repo.campanha(cfg["campanha_id"])
        if not campanha or campanha["produto"] != produto:
            raise AcaoNegada("A campanha escolhida não existe mais ou é de outro produto.")
        if not cfg["estados"]:
            raise AcaoNegada("Escolha pelo menos um estado.")
        if not cfg["termos"]:
            raise AcaoNegada("Escreva pelo menos um termo de busca.")
        hoje, mes = await self.buscas_usadas(momento)
        sobra_dia = cfg["buscas_por_dia"] - hoje.get(produto, 0)
        sobra_mes = self.teto_mes - mes
        if sobra_mes <= 0:
            raise AcaoNegada(f"O teto de {self.teto_mes} buscas do mês já foi usado. O garimpo volta no dia 1º.")
        if sobra_dia <= 0:
            raise AcaoNegada(f"As {cfg['buscas_por_dia']} buscas de hoje deste produto já foram usadas.")
        uf = await self.proximo_uf(produto, cfg["estados"])
        return Preparo(produto=produto, uf=uf, campanha=campanha, termos=cfg["termos"],
                       limite=min(sobra_dia, sobra_mes), origem=origem, momento=momento)

    # --- agenda --------------------------------------------------------------
    async def agenda(self, momento: datetime | None = None) -> list[str]:
        """Roda o garimpo do dia de cada produto ligado, uma vez por dia, a partir da hora marcada."""
        momento = momento or agora(self.fuso)
        if self.fonte is None or momento.hour < self.hora:
            return []
        feito = []
        hoje = _inicio_do_dia(momento)
        rodadas_hoje = await self.repo.rodadas_garimpo_desde(hoje.astimezone(timezone.utc))
        for cfg in await self.repo.garimpo_config():
            produto = cfg["produto"]
            if not cfg["ativo"] or produto in self.rodando:
                continue
            if any(r["produto"] == produto and r["origem"] == "agenda" for r in rodadas_hoje):
                continue
            try:
                preparo = await self.preparar(produto, "agenda", momento)
            except AcaoNegada as e:
                feito.append(f"{produto}: {e}")
                continue
            rodada = await self.executar(preparo)
            feito.append(f"{produto}: {rodada['uf']}, {rodada['novos']} novos")
        return feito

    async def rodar_sempre(self) -> None:
        log.info("Garimpeiro iniciado (rodada diária a partir das %dh)", self.hora)
        while True:
            try:
                for linha in await self.agenda():
                    log.info("Garimpo: %s", linha)
            except Exception:
                log.exception("Erro na agenda do garimpo")
            await asyncio.sleep(INTERVALO_AGENDA_SEG)

    def iniciar(self, preparo: Preparo) -> None:
        """Roda em segundo plano (pedido do painel); o painel acompanha pela lista de rodadas."""
        self.rodando.add(preparo.produto)
        tarefa = asyncio.create_task(self.executar(preparo))
        self._tarefas.add(tarefa)
        tarefa.add_done_callback(self._tarefas.discard)

    # --- uma rodada ----------------------------------------------------------
    async def executar(self, preparo: Preparo) -> dict:
        self.rodando.add(preparo.produto)
        inicio = (preparo.momento or datetime.now(timezone.utc)).astimezone(timezone.utc)
        rodada = await self.repo.criar_rodada_garimpo({
            "produto": preparo.produto, "uf": preparo.uf, "fonte": self.fonte.nome, "origem": preparo.origem,
            "iniciada_em": inicio})
        conta = Contagem()
        try:
            empresas = await self._buscar(preparo, conta)
            await self._processar(preparo, empresas, conta)
        except Exception as e:  # noqa: BLE001 - a rodada termina gravada, com o erro, em vez de sumir
            log.exception("Erro na rodada do garimpo (%s, %s)", preparo.produto, preparo.uf)
            conta.erros.append(f"Erro inesperado: {type(e).__name__}.")
        finally:
            self.rodando.discard(preparo.produto)
        final = {
            "terminada_em": datetime.now(timezone.utc), "buscas": conta.buscas, "encontradas": conta.encontradas,
            "novos": conta.novos, "repetidos": conta.repetidos, "sem_telefone": conta.sem_telefone,
            "sem_whatsapp": conta.sem_whatsapp, "optout": conta.optout, "fora_do_perfil": conta.fora_do_perfil,
            "custo_ia_usd": round(conta.custo_ia_usd, 6), "erro": " ".join(conta.erros)[:500] or None,
        }
        await self.repo.atualizar_rodada_garimpo(rodada["id"], final)
        return {**rodada, **final}

    async def _buscar(self, preparo: Preparo, conta: Contagem) -> list[Empresa]:
        """Primeira página de cada termo, depois as seguintes, até o limite de buscas."""
        estado = ESTADOS[preparo.uf]
        fila: list[tuple[str, str | None, int]] = [(t, None, 1) for t in preparo.termos]
        achadas: dict[str, Empresa] = {}
        while fila and conta.buscas < preparo.limite:
            termo, token, numero = fila.pop(0)
            try:
                pagina = await self.fonte.buscar(f"{termo} em {estado}", token)
            except ErroFonte as e:
                conta.erros.append(str(e))
                break
            conta.buscas += 1
            for e in pagina.empresas:
                achadas.setdefault(e.id_externo, e)
            if pagina.proxima and numero < PAGINAS_POR_TERMO:
                fila.append((termo, pagina.proxima, numero + 1))
        conta.encontradas = len(achadas)
        return list(achadas.values())

    async def _processar(self, preparo: Preparo, empresas: list[Empresa], conta: Contagem) -> None:
        produto, fonte = preparo.produto, self.fonte.nome
        vistos: list[dict] = []

        def visto(e: Empresa, resultado: str) -> None:
            vistos.append({"fonte": fonte, "id_externo": e.id_externo, "produto": produto, "resultado": resultado})

        ja_vistos = await self.repo.garimpo_vistos(fonte, produto, [e.id_externo for e in empresas])
        candidatas: list[tuple[Empresa, str]] = []
        telefones_da_rodada: set[str] = set()
        for e in empresas:
            if e.id_externo in ja_vistos:
                conta.repetidos += 1
            elif e.situacao == "CLOSED_PERMANENTLY":
                conta.fora_do_perfil += 1
                visto(e, "fechada")
            elif not (telefone := normalizar(e.telefone)):
                conta.sem_telefone += 1
                visto(e, "sem_telefone")
            elif telefone in telefones_da_rodada:  # filiais com o mesmo número
                conta.repetidos += 1
                visto(e, "repetido")
            else:
                telefones_da_rodada.add(telefone)
                candidatas.append((e, telefone))

        telefones = [t for _, t in candidatas]
        na_base = await self.repo.telefones_na_base(telefones)
        em_optout = await self.repo.telefones_em_optout(telefones)
        restantes = []
        for e, telefone in candidatas:
            if telefone in em_optout:
                conta.optout += 1
                visto(e, "optout")
            elif telefone in na_base:
                conta.repetidos += 1
                visto(e, "na_base")
            else:
                restantes.append((e, telefone))

        # IA: uma chamada por grupo de até 20 empresas
        uso_total: dict = {}
        aprovadas: list[tuple[Empresa, str, Avaliacao]] = []
        nao_avaliadas = 0
        for i in range(0, len(restantes), 20):
            grupo = restantes[i:i + 20]
            try:
                avaliacoes, uso, custo = await self.avaliador.avaliar(produto, [e for e, _ in grupo])
            except ErroAvaliacao as erro:
                _somar(uso_total, erro.uso)
                conta.custo_ia_usd += erro.custo
                nao_avaliadas += len(grupo)
                continue
            except Exception:  # noqa: BLE001 - falha da API: este grupo fica para a próxima rodada
                log.exception("Falha ao avaliar empresas do garimpo")
                nao_avaliadas += len(grupo)
                continue
            _somar(uso_total, uso)
            conta.custo_ia_usd += custo
            for e, telefone in grupo:
                av = avaliacoes.get(e.id_externo)
                if av is None:
                    nao_avaliadas += 1
                elif av.perfil == "nao":
                    conta.fora_do_perfil += 1
                    visto(e, "fora_do_perfil")
                else:
                    aprovadas.append((e, telefone, av))
        if nao_avaliadas:
            conta.erros.append(f"A IA não avaliou {nao_avaliadas} empresa(s); elas voltam numa próxima rodada.")

        # WhatsApp: só consulta, na instância da campanha que vai receber os leads
        conferencia = await self.whatsapp.com_whatsapp(
            preparo.campanha["instancia_evolution"], [t for _, t, _ in aprovadas]) if aprovadas else {}
        conferido = conferencia is not None
        linhas = []
        for e, telefone, av in aprovadas:
            if conferido and conferencia.get(telefone) is False:
                conta.sem_whatsapp += 1
                visto(e, "sem_whatsapp")
                continue
            linhas.append({
                "campanha_id": preparo.campanha["id"], "telefone": telefone, "nome": None,
                "empresa": e.nome[:200] or None, "cidade": e.cidade, "uf": e.uf, "score": av.score,
                "observacao": observacao(e, av, conferido and telefone in conferencia),
                "origem": ORIGEM_LEAD, "status": "novo",
            })
            visto(e, "novo")
        if aprovadas and not conferido:
            conta.erros.append("Não deu para conferir o WhatsApp na Evolution; os leads entraram com essa anotação.")

        conta.novos = await self.repo.inserir_leads(linhas) if linhas else 0
        conta.repetidos += len(linhas) - conta.novos  # alguém cadastrou o mesmo número no meio da rodada
        if vistos:
            await self.repo.marcar_vistos_garimpo(vistos)
        if conta.custo_ia_usd > 0:
            await self.repo.registrar_uso(None, self.avaliador.modelo, uso_total, conta.custo_ia_usd,
                                          campanha_id=preparo.campanha["id"])

