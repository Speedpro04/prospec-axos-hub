"""Tela de Campanhas: criar, editar, ligar e desligar (PAINEL.md, seção 4.5).

O painel só lê o banco; quem grava é este serviço, que confere as regras antes:
- horário, pausa de almoço, intervalo entre envios, follow-up e dias da semana coerentes;
- um número por produto: a instância de um produto não pode ser usada pelo outro;
- uma campanha ativa por instância (o banco também garante, com um índice único);
- só ativa com roteiro escrito;
- o produto não muda depois de criada (as conversas ficam no número em que começaram).
"""

from __future__ import annotations

import re
from datetime import date, time

from app.limites import TETO
from app.repo import Repo
from app.servicos.painel import AcaoNegada, NaoEncontrado

NOMES_PRODUTO = {"programa_atlas": "Programa Atlas", "axos_relatorios": "Axos Relatórios"}
# Nome exato da instância na Evolution. Aceita espaço e "|" (ex.: "Marcos | PROGRAMA ATLAS", 21/12/2026).
_INSTANCIA = re.compile(r"^[A-Za-z0-9_.| -]{1,100}$")

PADRAO = {
    "nome_atendente": "Marcos",
    "site_url": None,
    "roteiro": "",
    "limite_diario": 50,
    "janela_inicio": "09:00",
    "janela_fim": "18:00",
    "pausa_almoco_inicio": "12:00",
    "pausa_almoco_fim": "14:00",
    "intervalo_min_seg": 180,
    "intervalo_max_seg": 480,
    "followup_dias": [2, 5],
    "dias_semana": [1, 2, 3, 4, 5],
    "aquecimento": True,
}


def _hora(valor) -> time | None:
    if valor is None or isinstance(valor, time):
        return valor
    return time.fromisoformat(str(valor))


def _limpo(valor) -> str | None:
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


def normalizar(campos: dict) -> dict:
    saida = dict(campos)
    for k in ("nome", "nome_atendente", "objetivo", "instancia_evolution"):
        if k in saida and saida[k] is not None:
            saida[k] = " ".join(str(saida[k]).split())
    if "site_url" in saida:
        saida["site_url"] = _limpo(saida["site_url"])
    if "roteiro" in saida and saida["roteiro"] is not None:
        saida["roteiro"] = str(saida["roteiro"]).strip()
    if "dias_semana" in saida and saida["dias_semana"] is not None:
        saida["dias_semana"] = sorted(set(saida["dias_semana"]))
    return saida


def validar(c: dict) -> None:
    """Confere a campanha inteira (já com as mudanças). Levanta AcaoNegada com a explicação."""
    if not c.get("nome") or len(c["nome"]) > 120:
        raise AcaoNegada("Dê um nome à campanha (até 120 caracteres).")
    if not c.get("nome_atendente") or len(c["nome_atendente"]) > 80:
        raise AcaoNegada("Diga como a IA se apresenta (até 80 caracteres).")
    if not c.get("objetivo") or len(c["objetivo"]) > 500:
        raise AcaoNegada("Escreva o objetivo da conversa (até 500 caracteres).")
    url = c.get("site_url")
    if url and (not re.match(r"^https?://\S+$", url) or len(url) > 300):
        raise AcaoNegada("O site precisa começar com https://.")
    if len(c.get("roteiro") or "") > 20000:
        raise AcaoNegada("O roteiro passa de 20.000 caracteres. Deixe só o que a IA precisa saber.")
    nome_instancia = c.get("instancia_evolution") or ""
    if not _INSTANCIA.match(nome_instancia) or nome_instancia != nome_instancia.strip():
        raise AcaoNegada("Escreva o nome exato da instância da Evolution (letras, números, espaço, |, -, _ e .).")
    if not 1 <= int(c["limite_diario"]) <= TETO:
        raise AcaoNegada(f"O limite diário vai de 1 a {TETO} envios por número.")

    inicio, fim = _hora(c["janela_inicio"]), _hora(c["janela_fim"])
    if not inicio < fim:
        raise AcaoNegada("O horário de envio precisa terminar depois de começar.")
    p_ini, p_fim = _hora(c.get("pausa_almoco_inicio")), _hora(c.get("pausa_almoco_fim"))
    if (p_ini is None) != (p_fim is None):
        raise AcaoNegada("Preencha o começo e o fim da pausa, ou deixe os dois vazios.")
    if p_ini and not (inicio < p_ini < p_fim < fim):
        raise AcaoNegada("A pausa precisa ficar dentro do horário de envio, com o fim depois do começo.")

    minimo, maximo = int(c["intervalo_min_seg"]), int(c["intervalo_max_seg"])
    if minimo < 60:
        raise AcaoNegada("O intervalo mínimo entre envios é de 1 minuto.")
    if maximo < minimo or maximo > 3600:
        raise AcaoNegada("O intervalo máximo fica entre o mínimo e 60 minutos.")

    dias = list(c.get("followup_dias") or [])
    if len(dias) > 2 or any(not 1 <= d <= 30 for d in dias) or dias != sorted(set(dias)):
        raise AcaoNegada("Os lembretes vão de 1 a 30 dias, o segundo depois do primeiro.")
    semana = list(c.get("dias_semana") or [])
    if not semana or any(not 1 <= d <= 7 for d in semana):
        raise AcaoNegada("Escolha pelo menos um dia da semana para enviar.")


async def _conferir_numero(repo: Repo, c: dict, campanha_id: str | None) -> None:
    outras = [x for x in await repo.campanhas_todas() if x["id"] != campanha_id]
    de_outro = next((x for x in outras if x["instancia_evolution"] == c["instancia_evolution"]
                     and x["produto"] != c["produto"]), None)
    if de_outro:
        raise AcaoNegada(f"A instância {c['instancia_evolution']} é do {NOMES_PRODUTO[de_outro['produto']]} "
                         f"(campanha {de_outro['nome']}). Cada produto tem o seu número.")
    if c.get("ativa"):
        if not (c.get("roteiro") or "").strip():
            raise AcaoNegada("Escreva o roteiro antes de ativar: sem ele a IA não sabe o que oferecer.")
        ativa = next((x for x in outras if x["ativa"] and x["instancia_evolution"] == c["instancia_evolution"]), None)
        if ativa:
            raise AcaoNegada(f"A campanha {ativa['nome']} já está ativa no mesmo número. Pause ela antes: "
                             "duas campanhas ativas no mesmo chip dobrariam os envios do dia.")


async def criar(repo: Repo, campos: dict, hoje: date) -> dict:
    c = {**PADRAO, **normalizar(campos), "ativa": False, "aquecimento_desde": hoje}
    validar(c)
    await _conferir_numero(repo, c, None)
    return await repo.criar_campanha(c)


async def editar(repo: Repo, campanha_id: str, campos: dict, hoje: date) -> dict:
    atual = await repo.campanha(campanha_id)
    if atual is None:
        raise NaoEncontrado("Campanha não encontrada.")
    mudancas = normalizar(campos)
    if "produto" in mudancas and mudancas["produto"] != atual["produto"]:
        raise AcaoNegada("O produto não muda depois de criada a campanha: crie uma campanha nova.")
    mudancas.pop("produto", None)
    # aquecimento religado começa de novo em 15 por dia
    if mudancas.get("aquecimento") and not atual.get("aquecimento"):
        mudancas["aquecimento_desde"] = hoje
    nova = {**atual, **mudancas}
    validar(nova)
    await _conferir_numero(repo, nova, campanha_id)
    if mudancas:
        await repo.atualizar_campanha(campanha_id, **mudancas)
    return await repo.campanha(campanha_id)
