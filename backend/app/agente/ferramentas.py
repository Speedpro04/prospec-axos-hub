"""Ferramentas do agente (AGENT.md, seção 4).

Os esquemas usam `strict: true` e `additionalProperties: false`. O backend valida de
novo antes de executar, porque o conteúdo vem do modelo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Awaitable, Callable

from app.repo import Repo


def _obj(propriedades: dict) -> dict:
    return {
        "type": "object",
        "properties": propriedades,
        "required": list(propriedades),
        "additionalProperties": False,
    }


FERRAMENTAS: list[dict] = [
    {
        "name": "registrar_qualificacao",
        "description": "Registra o que o contato respondeu sobre as perguntas de qualificação do playbook. "
                       "Use sempre que ele der uma informação que qualifica ou desqualifica.",
        "strict": True,
        "input_schema": _obj({
            "respostas": {
                "type": "array",
                "description": "Perguntas de qualificação e o que o contato respondeu.",
                "items": _obj({"pergunta": {"type": "string"}, "resposta": {"type": "string"}}),
            },
            "score": {"type": "integer", "description": "Interesse e encaixe no perfil, de 0 a 100."},
            "resumo": {"type": "string", "description": "Resumo de uma ou duas frases sobre o contato."},
        }),
    },
    {
        "name": "agendar_call",
        "description": "Registra que o contato aceitou conversar com o Marcos e o horário combinado. Avisa o Marcos.",
        "strict": True,
        "input_schema": _obj({
            "quando": {"type": "string", "description": "Data e hora combinadas, como o contato disse ou em ISO."},
            "canal": {"type": "string", "enum": ["ligacao", "video", "whatsapp"]},
            "observacao": {"type": "string", "description": "Algo que o Marcos precisa saber antes da conversa."},
        }),
    },
    {
        "name": "transferir_para_humano",
        "description": "Passa a conversa para o Marcos e para de responder. Use para preço fora do playbook, "
                       "negociação, reclamação, assunto jurídico, ofensa, contato muito interessado ou qualquer dúvida.",
        "strict": True,
        "input_schema": _obj({
            "motivo": {"type": "string"},
            "urgencia": {"type": "string", "enum": ["normal", "alta"]},
        }),
    },
    {
        "name": "registrar_optout",
        "description": "Registra que o contato não quer mais receber mensagens. Irreversível. "
                       "Use quando ele pedir para parar ou mostrar desinteresse claro.",
        "strict": True,
        "input_schema": _obj({"motivo": {"type": "string"}}),
    },
    {
        "name": "marcar_perdido",
        "description": "Marca o contato como fora do perfil do playbook e encerra a prospecção com educação.",
        "strict": True,
        "input_schema": _obj({"motivo": {"type": "string"}}),
    },
]

NOMES = {f["name"] for f in FERRAMENTAS}

Avisar = Callable[..., Awaitable[None]]  # (texto, tipo="handoff")


@dataclass
class Contexto:
    repo: Repo
    campanha: dict
    lead: dict
    conversa: dict
    avisar: Avisar
    simulacao: bool = False
    acoes: list[dict] = field(default_factory=list)
    humano: bool = False      # a IA para de responder nesta conversa
    encerrado: bool = False   # opt-out ou perdido


class EntradaInvalida(ValueError):
    pass


def _texto(entrada: dict, campo: str, obrigatorio: bool = True, limite: int = 1000) -> str:
    valor = entrada.get(campo)
    if not isinstance(valor, str) or (obrigatorio and not valor.strip()):
        raise EntradaInvalida(f"campo '{campo}' inválido")
    return valor.strip()[:limite]


def _escolha(entrada: dict, campo: str, opcoes: set[str]) -> str:
    valor = entrada.get(campo)
    if valor not in opcoes:
        raise EntradaInvalida(f"campo '{campo}' precisa ser um de {sorted(opcoes)}")
    return valor


def _rotulo(ctx: Contexto) -> str:
    l = ctx.lead
    nome = l.get("nome") or "contato"
    empresa = f" ({l['empresa']})" if l.get("empresa") else ""
    return f"{nome}{empresa} {l['telefone']}"


async def executar(nome: str, entrada: dict, ctx: Contexto) -> str:
    """Executa a ferramenta e devolve o texto do tool_result."""
    if nome not in NOMES:
        raise EntradaInvalida(f"ferramenta desconhecida: {nome}")
    lead_id = ctx.lead["id"]
    ctx.acoes.append({"ferramenta": nome, "entrada": entrada})
    gravar = not ctx.simulacao

    if nome == "registrar_qualificacao":
        respostas = entrada.get("respostas")
        if not isinstance(respostas, list):
            raise EntradaInvalida("campo 'respostas' inválido")
        score = entrada.get("score")
        if not isinstance(score, int) or not 0 <= score <= 100:
            raise EntradaInvalida("score precisa ser inteiro de 0 a 100")
        resumo = _texto(entrada, "resumo", limite=500)
        qualificacao = dict(ctx.lead.get("qualificacao") or {})
        for item in respostas:
            if isinstance(item, dict) and item.get("pergunta"):
                qualificacao[str(item["pergunta"])[:200]] = str(item.get("resposta", ""))[:500]
        campos = {"qualificacao": qualificacao, "score": score, "resumo": resumo}
        if ctx.lead["status"] in ("abordado", "respondeu") and score >= 60:
            campos["status"] = "qualificado"
        ctx.lead.update(campos)
        if gravar:
            await ctx.repo.atualizar_lead(lead_id, **campos)
            await ctx.repo.registrar_evento(lead_id, "qualificou", {"score": score, "resumo": resumo})
        return "Qualificação registrada."

    if nome == "agendar_call":
        quando = _texto(entrada, "quando", limite=200)
        canal = _escolha(entrada, "canal", {"ligacao", "video", "whatsapp"})
        obs = _texto(entrada, "observacao", obrigatorio=False, limite=500)
        ctx.lead["status"] = "agendado"
        if gravar:
            await ctx.repo.atualizar_lead(lead_id, status="agendado")
            await ctx.repo.registrar_evento(lead_id, "agendou", {"quando": quando, "canal": canal, "observacao": obs})
            await ctx.avisar(f"Call agendada: {_rotulo(ctx)}. Quando: {quando}. Canal: {canal}. {obs}".strip(),
                             "agendamento")
        return f"Conversa registrada para {quando} ({canal}). Confirme o horário com o contato em uma frase."

    if nome == "transferir_para_humano":
        motivo = _texto(entrada, "motivo", limite=500)
        urgencia = _escolha(entrada, "urgencia", {"normal", "alta"})
        ctx.humano = True
        if gravar:
            await ctx.repo.atualizar_conversa(ctx.conversa["id"], modo="humano")
            await ctx.repo.registrar_evento(lead_id, "handoff", {"motivo": motivo, "urgencia": urgencia})
            prefixo = "URGENTE: " if urgencia == "alta" else ""
            await ctx.avisar(f"{prefixo}Conversa passada para você: {_rotulo(ctx)}. Motivo: {motivo}")
        return ("Conversa transferida para o Marcos. Diga ao contato, em uma frase, que o Marcos vai responder "
                "pessoalmente. Não prometa prazo.")

    if nome == "registrar_optout":
        motivo = _texto(entrada, "motivo", limite=500)
        ctx.encerrado = True
        ctx.lead["status"] = "optout"
        if gravar:
            await ctx.repo.registrar_optout(ctx.lead["telefone"], motivo)
            await ctx.repo.atualizar_lead(lead_id, status="optout")
            await ctx.repo.registrar_evento(lead_id, "optout", {"motivo": motivo})
        return "Opt-out registrado. Confirme em uma frase curta e educada que não haverá mais mensagens."

    # marcar_perdido
    motivo = _texto(entrada, "motivo", limite=500)
    ctx.encerrado = True
    ctx.lead["status"] = "perdido"
    if gravar:
        await ctx.repo.atualizar_lead(lead_id, status="perdido")
        await ctx.repo.registrar_evento(lead_id, "perdido", {"motivo": motivo})
    return "Contato marcado como fora do perfil. Agradeça e encerre em uma frase."
