"""Ferramentas do agente (AGENT.md, seção 4).

Os esquemas usam `strict: true` e `additionalProperties: false`. O backend valida de
novo antes de executar, porque o conteúdo vem do modelo.
"""

from __future__ import annotations

import asyncio
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from typing import Awaitable, Callable

from app.agente import calendario
from app.horario import agora
from app.midia_info import ROTULO
from app.repo import Repo

log = logging.getLogger(__name__)

# O modelo às vezes chama a transferência dizendo no próprio motivo que ela não se aplica ("Não aplicável: contato pediu
# o site, seguir conversa normalmente"). Isso não é transferência: a conversa segue com a IA. Só o que nega a própria
# transferência: "a pergunta não se aplica ao playbook" ou "não é necessária a reunião" continuam transferindo.
_TRANSFERENCIA_NEGADA = re.compile(
    r"^\W*(nao|nenhum|nenhuma|nada|n/?a|placeholder)?\W*$|^\W*nao (usar|usad[oa]|utiliza\w*)\s*([.,;:]|$)"
    r"|^\W*nao (se )?aplic|\bnenhuma transferencia|\bsem (necessidade de )?transferencia|\bnao[ _]transferir\b"
    r"|^\W*(nao|nenhum)\s*[.;,:]|\bnao (tenho|ha|existe) motivo\b|\bchamada nao deve ser feita\b"
    r"|\bnao precisa (transferir|de transferencia)|\bnao (e |eh )?(o )?caso (de|para) transfer|\bnao (e |eh )?necessari[ao] transf"
    r"|\bseguir (a )?conversa normalmente|\bapenas (registrando|conduzindo)\b|\bignorar\W*$"
    r"|^\W*(nao|nenhum)\s+-|\bignor\w+ (esta|essa) (chamada|ferramenta|transferencia)\b")


# Os motivos de verdade para passar a conversa. Dúvida já registrada na mesma resposta não é um deles (26/12/2026: um
# pedido de questionário de segurança registrou a dúvida e, junto, tirou a IA da conversa).
_TRANSFERENCIA_REAL = re.compile(
    r"\b(preco\w*|valor(es)?|custos?|pagamento|orcamento|proposta|negoci\w+|desconto\w*|reclam\w+|insatisf\w+|juridic\w+|"
    r"advogad\w+|process(o|ar) judicial|ofens\w+|ofend\w+|xing\w+|agress\w+|fechar|fechamento|contratar|assinar o plano)\b|"
    r"\b(falar|conversar|atendimento|contato|ligacao)\b.{0,20}\b(pessoa|alguem|humano|atendente|marcos|vendedor|responsavel)\b|"
    r"\b(pediu|quer|pede|exige)\b.{0,15}\b(humano|atendente|uma pessoa)\b")


def _motivo_limpo(motivo: object) -> str:
    """Minúsculas, sem acento e com o travessão virando hífen ("Não — apenas conduzindo")."""
    texto = re.sub(r"[\u2012-\u2015]", "-", str(motivo or ""))
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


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
            "resumo": {"type": "string", "description": "Resumo de uma ou duas frases sobre o contato. Comece "
                       "pelo nome que a pessoa disse na conversa, se ela disse."},
        }),
    },
    {
        "name": "agendar_call",
        "description": "Registra que o contato aceitou a conversa de 15 minutos e confirmou dia e horário. Avisa o "
                       "Marcos. Use só depois da confirmação do contato, nunca ao propor horários. Uma vez só: se a fase da conversa diz que já está marcada, use "
                       "apenas se o contato pedir para mudar o horário ou o canal.",
        "strict": True,
        "input_schema": _obj({
            "inicio": {"type": "string", "description": "Data e hora combinadas, no horário de Brasília, no formato "
                       "AAAA-MM-DDTHH:MM. Exemplo: 2027-03-15T14:30."},
            "canal": {"type": "string", "enum": ["ligacao", "video", "whatsapp"]},
            "observacao": {"type": "string", "description": "Algo que o Marcos precisa saber antes da conversa."},
        }),
    },
    {
        "name": "registrar_duvida",
        "description": "Avisa o Marcos de uma pergunta do contato que o playbook não responde, para ele confirmar "
                       "depois, e a conversa continua com você. Use quando a pergunta é sobre o produto ou a empresa e "
                       "a resposta não está no playbook. Não use para o que o playbook responde, nem para preço, "
                       "negociação ou reclamação. Se houver mais de uma dúvida, junte tudo numa chamada só.",
        "strict": True,
        "input_schema": _obj({
            "pergunta": {"type": "string", "description": "A dúvida, em uma frase curta e completa, para o Marcos "
                         "entender no celular sem abrir a conversa."},
        }),
    },
    {
        "name": "transferir_para_humano",
        "description": "Passa a conversa para o Marcos e para de responder. Use só para: preço que o playbook não "
                       "responde, negociação, reclamação, assunto jurídico, ofensa, pedido para falar com uma pessoa "
                       "agora ou contato pronto para fechar. Não use para dúvida sem resposta no playbook (use "
                       "registrar_duvida), objeção comum, falta de tempo, adiamento, pedido do site ou contato com "
                       "perfil bom: nesses casos, continue a conversa. Se não for passar a conversa, não chame esta "
                       "ferramenta.",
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


def ferramenta_midia(midias: list[dict]) -> dict:
    """Só entra quando a campanha tem arquivos. O enum impede id inventado."""
    return {
        "name": "enviar_midia",
        "description": "Envia ao contato um arquivo da campanha (lista em <materiais>), logo depois da sua "
                       "mensagem de texto. Use só quando o arquivo ajudar naquele momento, como o \"quando usar\" "
                       "indica. No máximo um por resposta.",
        "strict": True,
        "input_schema": _obj({
            "midia": {"type": "string", "enum": [m["id"] for m in midias],
                      "description": "O id do arquivo, como aparece em <materiais>."},
        }),
    }


def lista(ctx: "Contexto") -> list[dict]:
    """Ferramentas desta conversa: as fixas e, se a campanha tiver arquivos, a de enviar arquivo."""
    return FERRAMENTAS + [ferramenta_midia(ctx.midias)] if ctx.midias else FERRAMENTAS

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
    qualificou: bool = False  # já registrou a qualificação nesta resposta
    midias: list[dict] = field(default_factory=list)            # arquivos da campanha
    midias_enviadas: set[str] = field(default_factory=set)      # ids já enviados nesta conversa
    midias_para_enviar: list[dict] = field(default_factory=list)  # saem depois do texto desta resposta
    ocupados: list[datetime] = field(default_factory=list)  # conversas já marcadas com outros contatos (Brasília)
    agendado: dict | None = None     # a conversa já marcada com este contato (`quando` e `canal`)
    agenda_recusada: str = ""         # o último pedido de horário recusado nesta resposta (para a reescrita saber)
    falas: list[str] | None = None    # a conversa até aqui, para conferir se o horário foi combinado
    momento: datetime | None = None  # agora, no horário de Brasília
    historico_cortado: bool = False  # a conversa passou do limite de histórico: o começo ficou de fora
    duvidas: list[str] = field(default_factory=list)  # perguntas desta conversa já passadas para o Marcos confirmar
    disse_ser_ia: bool = False       # nesta conversa, a IA já disse que é uma IA


CANAL_FALADO = {"ligacao": "ligação", "video": "vídeo", "whatsapp": "WhatsApp"}


class EntradaInvalida(ValueError):
    pass


_marcando = asyncio.Lock()  # dois contatos fechando o mesmo horário ao mesmo tempo: um espera o outro gravar


async def _agendar(entrada: dict, ctx: Contexto) -> str:
    """Marca a conversa, se o horário estiver na faixa do Marcos e livre. Senão, nada é gravado."""
    inicio = calendario.ler_inicio(entrada.get("inicio"))
    if inicio is None:
        raise EntradaInvalida("campo 'inicio' precisa ser data e hora no formato AAAA-MM-DDTHH:MM")
    canal = _escolha(entrada, "canal", {"ligacao", "video", "whatsapp"})
    obs = _texto(entrada, "observacao", obrigatorio=False, limite=500)
    momento = (ctx.momento or agora("America/Sao_Paulo")).replace(tzinfo=None)
    quando = calendario.quando_por_extenso(inicio)
    anterior = ctx.agendado
    # Marcos, 22/12/2026: a cada mensagem depois de marcado, a IA registrava o mesmo horário e ele recebia outro aviso
    if anterior and anterior.get("canal") == canal and str(anterior["quando"]).lower().startswith(quando.lower()):
        return ("Essa conversa já está marcada: nada novo foi registrado. Não confirme de novo; responda só o que a "
                "pessoa disse, em uma frase curta, sem pergunta.")
    async with _marcando:
        if not ctx.simulacao:  # confere de novo: alguém pode ter marcado enquanto a IA escrevia
            ctx.ocupados = await ctx.repo.horarios_ocupados(momento, ctx.lead["id"])
        motivo = calendario.recusa(inicio, momento, ctx.ocupados)
        opcoes = " ou ".join(calendario.quando_por_extenso(s) for s in calendario.sugestoes(momento, ctx.ocupados))
        if not motivo and ctx.falas is not None and not calendario.hora_citada(inicio, ctx.falas):
            log.warning("Agendamento sem horário combinado, ignorado: %s", quando)
            ctx.agenda_recusada = (f"NADA foi marcado: o contato ainda não confirmou {quando}. Não diga que está "
                                   f"marcado. Se ele pediu esse horário, pergunte se confirma; se não, ofereça: {opcoes}.")
            return f"{ctx.agenda_recusada} Só chame esta ferramenta depois da resposta dele."
        if motivo:
            ctx.agenda_recusada = (f"NADA foi marcado: {motivo}. Diga ao contato, com gentileza, que nesse horário você "
                                   f"não consegue e ofereça: {opcoes}.")
            return f"{ctx.agenda_recusada} Espere ele confirmar antes de chamar esta ferramenta de novo."
        ctx.agenda_recusada = ""
        ctx.acoes.append({"ferramenta": "agendar_call", "entrada": {**entrada, "quando": quando}})
        ctx.lead["status"] = "agendado"
        ctx.agendado = {"quando": quando, "canal": canal}
        if not ctx.simulacao:
            await ctx.repo.registrar_evento(ctx.lead["id"], "agendou", {
                "quando": quando, "inicio": inicio.isoformat(timespec="minutes"), "canal": canal, "observacao": obs})
            await ctx.repo.atualizar_lead(ctx.lead["id"], status="agendado")
    if not ctx.simulacao:
        titulo = "Call remarcada" if anterior else "Call agendada"  # curto: o resumo fica na ficha, no painel
        await ctx.avisar(f"{titulo}: {_rotulo(ctx)}. {quando[0].upper()}{quando[1:]}, por {CANAL_FALADO[canal]}.",
                         "agendamento")
    return (f"Conversa registrada para {quando}, por {CANAL_FALADO[canal]}. Agora só confirme dia, hora e canal e se "
            "despeça, em uma frase curta. Sem pergunta, sem assunto novo e sem falar do produto ou do teste grátis.")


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
    if nome not in NOMES and not (nome == "enviar_midia" and ctx.midias):
        raise EntradaInvalida(f"ferramenta desconhecida: {nome}")
    lead_id = ctx.lead["id"]
    gravar = not ctx.simulacao

    if nome == "enviar_midia":
        por_id = {m["id"]: m for m in ctx.midias}
        midia = por_id[_escolha(entrada, "midia", set(por_id))]
        if midia["id"] in ctx.midias_enviadas:
            return "Esse arquivo já foi enviado nesta conversa. Não envie de novo; siga a conversa."
        if ctx.midias_para_enviar:
            return "Já vai um arquivo nesta resposta. Se ainda fizer sentido, envie o outro numa próxima."
        ctx.acoes.append({"ferramenta": nome, "entrada": {"midia": midia["id"], "nome": midia["nome"],
                                                          "tipo": midia["tipo"]}})
        ctx.midias_para_enviar.append(midia)
        return (f'O {ROTULO[midia["tipo"]]} "{midia["nome"]}" vai logo depois da sua mensagem. '
                "Escreva uma frase curta apresentando o arquivo, sem colar link.")

    if nome == "transferir_para_humano":
        if _TRANSFERENCIA_NEGADA.search(_motivo_limpo(entrada.get("motivo"))):
            log.warning("Transferência sem motivo real, ignorada: %s", entrada.get("motivo"))
            return ("Nada foi transferido: o próprio motivo diz que não é caso de transferência. Siga a conversa com o "
                    "contato, sem comentar isso com ele, e não chame esta ferramenta sem motivo real.")
        if (any(a.get("ferramenta") == "registrar_duvida" for a in ctx.acoes)
                and not _TRANSFERENCIA_REAL.search(_motivo_limpo(entrada.get("motivo")))):
            log.warning("Transferência por causa de dúvida já registrada, ignorada: %s", entrada.get("motivo"))
            return ("Nada foi transferido: a dúvida já está com o Marcos, e a conversa continua com você. Escreva a mensagem "
                    "para o contato, sem comentar isso com ele.")

    if nome == "agendar_call":
        return await _agendar(entrada, ctx)

    if nome == "registrar_duvida":  # Marcos, 24/12/2026: a dúvida sem resposta parava a conversa ("Aguardo", sem retorno)
        pergunta = _texto(entrada, "pergunta", limite=300)
        if _motivo_limpo(pergunta) in {_motivo_limpo(d) for d in ctx.duvidas}:
            return "Essa dúvida já está com o Marcos. Não registre de novo: siga a conversa com o contato."
        ctx.duvidas.append(pergunta)
        ctx.acoes.append({"ferramenta": nome, "entrada": {"pergunta": pergunta}})
        if gravar:
            await ctx.repo.registrar_evento(lead_id, "duvida", {"pergunta": pergunta})
            await ctx.avisar(f"Dúvida para você confirmar: {_rotulo(ctx)}. Pergunta: {pergunta} "
                             "A IA segue a conversa, e a pessoa espera o seu retorno.", "duvida")
        fala = ('"vou confirmar isso com o Marcos e te retorno"' if ctx.disse_ser_ia
                else '"vou confirmar isso e te retorno", em primeira pessoa e sem falar de outra pessoa')
        return (f"Dúvida anotada, e a conversa continua com você. Na mensagem, diga em uma frase, com as suas palavras: {fala}. "
                "Não invente a resposta e não fale de quando ela vem. Depois, siga a conversa pelo que a fase pede.")

    # às vezes o modelo chama a mesma ferramenta duas vezes na mesma resposta: a segunda não grava nem avisa de novo
    # (24/12/2026: "Transferido para você" saiu repetido no painel e no aviso do Marcos)
    if ((nome == "transferir_para_humano" and ctx.humano)
            or (nome == "registrar_optout" and ctx.lead["status"] == "optout")
            or (nome == "marcar_perdido" and ctx.lead["status"] == "perdido")):
        return "Isso já está feito nesta resposta. Não chame de novo: escreva só a mensagem para o contato."

    ctx.acoes.append({"ferramenta": nome, "entrada": entrada})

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
            if not ctx.qualificou:  # chamou duas vezes na mesma resposta: a ficha junta tudo, a linha no painel é uma só
                await ctx.repo.registrar_evento(lead_id, "qualificou", {"score": score, "resumo": resumo})
                ctx.qualificou = True
        return "Qualificação registrada."

    if nome == "transferir_para_humano":
        motivo = _texto(entrada, "motivo", limite=500)
        urgencia = _escolha(entrada, "urgencia", {"normal", "alta"})
        ctx.humano = True
        if gravar:
            await ctx.repo.atualizar_conversa(ctx.conversa["id"], modo="humano")
            await ctx.repo.registrar_evento(lead_id, "handoff", {"motivo": motivo, "urgencia": urgencia})
            prefixo = "URGENTE: " if urgencia == "alta" else ""
            await ctx.avisar(f"{prefixo}Conversa passada para você: {_rotulo(ctx)}. Motivo: {motivo}")
        return ("Conversa transferida para o Marcos, que vai continuar pessoalmente. Escreva ao contato, em uma frase, "
                "na primeira pessoa, que você já vê isso com calma e responde em seguida. Não prometa prazo e não "
                "fale de transferência nem de outra pessoa.")

    if nome == "registrar_optout":
        motivo = _texto(entrada, "motivo", limite=500)
        ctx.encerrado = True
        ctx.lead["status"] = "optout"
        if gravar:
            await ctx.repo.registrar_optout(ctx.lead["telefone"], motivo)
            await ctx.repo.atualizar_lead(lead_id, status="optout")
            await ctx.repo.registrar_evento(lead_id, "optout", {"motivo": motivo})
            if motivo.lower().startswith("lgpd"):
                await ctx.avisar(f"Pedido de LGPD de {ctx.lead['telefone']}: apagar os dados do contato. "
                                 f"O número já saiu da lista. Motivo: {motivo[:200]}", "fora_do_esperado")
        if motivo.lower().startswith("lgpd"):
            return ("Opt-out por LGPD registrado. Confirme em uma frase curta e educada que o número saiu da lista e "
                    "que os dados serão apagados.")
        return "Opt-out registrado. Confirme em uma frase curta e educada que não haverá mais mensagens."

    # marcar_perdido
    motivo = _texto(entrada, "motivo", limite=500)
    ctx.encerrado = True
    ctx.lead["status"] = "perdido"
    if gravar:
        await ctx.repo.atualizar_lead(lead_id, status="perdido")
        await ctx.repo.registrar_evento(lead_id, "perdido", {"motivo": motivo})
    return "Contato marcado como fora do perfil. Agradeça e encerre em uma frase."
