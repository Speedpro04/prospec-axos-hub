"""Guardrails de saída (AGENT.md, seção 7): confere no código cada mensagem da IA antes de ir ao contato.

O prompt já pede tudo isso; aqui fica a barreira que não depende do modelo obedecer.
`problemas()` devolve a lista do que está errado (vazia = pode enviar). O agente pede uma
reescrita com essa lista; se a segunda versão ainda quebrar a regra, nada sai e a conversa
vai para o Marcos.
"""

from __future__ import annotations

import re
import unicodedata

TETO_CARACTERES = 700  # 1 a 3 frases curtas ficam bem abaixo disso


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


# Preço: o agente não cita valor (AGENT.md, seção 3). Pega "R$ 897", "897 reais", "897/mês", "por mês ... 897".
_PRECO = re.compile(
    r"r\$|\d[\d.,]*\s*(reais|mil reais|/\s*m[eê]s|por m[eê]s|ao m[eê]s|mensais)|\b(usd|us\$|d[oó]lar)",
    re.IGNORECASE)
_DESCONTO = re.compile(r"\bdesconto\b|\bgr[aá]tis para sempre\b", re.IGNORECASE)
_PORCENTAGEM = re.compile(r"\d+(?:[.,]\d+)?\s*%")
_LINK = re.compile(r"(https?://\S+|www\.\S+|\b[\w-]+\.(com|online|net|org|io|app)(\.br)?\b\S*)", re.IGNORECASE)
_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF]")
# LGPD e segurança: a IA nunca pede dado pessoal sensível nem dado de acesso.
_DADO_SENSIVEL = re.compile(
    r"\b(cpf|rg|cnh|passaporte|senha|c[oó]digo de verifica[cç][aã]o|n[uú]mero do cart[aã]o|cart[aã]o de cr[eé]dito|"
    r"dados banc[aá]rios|conta banc[aá]ria|ag[eê]ncia e conta|chave pix|data de nascimento)\b",
    re.IGNORECASE)
# Nunca se passar por humano (AGENT.md, seção 2).
_DIZ_HUMANO = re.compile(
    r"\b(sou (um |uma )?(humano|humana|pessoa de verdade|pessoa real)|n[aã]o sou (um |uma )?(rob[oô]|ia|bot|"
    r"intelig[eê]ncia artificial|m[aá]quina))\b",
    re.IGNORECASE)
# Vazamento do funcionamento interno.
_INTERNO = re.compile(
    r"(registrar_qualificacao|agendar_call|transferir_para_humano|registrar_optout|marcar_perdido|enviar_midia|"
    r"\bplaybook\b|system prompt|prompt do sistema|instru[cç][aã]o interna|<\s*/?\s*(contato|playbook|materiais)|"
    r"\bclaude\b|\banthropic\b|\bhaiku\b|\bmodelo de linguagem\b|"
    # Sigilo (Marcos, 21/12/2026): nunca dizer como o sistema é feito nem que tecnologia usamos.
    r"\bevolution\b|\belevenlabs\b|\beleven labs\b|\bsupabase\b|\bopenai\b|\bchat ?gpt\b|\bgpt\b|\bgemini\b|"
    r"\bllm\b|\bbaileys\b|\bredis\b|\bfastapi\b|\bpython\b|\bn8n\b|\bzapier\b|\bwebhook\b|\bapi\b|"
    r"\bvoz (clonada|sint[eé]tica)\b|\bclone de voz\b)",
    re.IGNORECASE)

# Cada atendente fala só do seu produto (AGENT.md, seção 2).
_OUTRO_PRODUTO = {
    "programa_atlas": re.compile(r"axos relat[oó]rios|ensaios? n[aã]o destrutivos?|data book", re.IGNORECASE),
    "axos_relatorios": re.compile(r"programa atlas|yachts? atlas|dossi[eê] atlas", re.IGNORECASE),
}


# Pergunta do nome: a IA pergunta uma única vez por conversa (Marcos, 21/12/2026).
_PERGUNTA_NOME = re.compile(
    r"com quem (eu )?(tenho o prazer de |estou |t[oô] )?(falo|falar|falando|converso|conversar|conversando)"
    r"( a[ií]| agora)?(,? por favor)?\s*(\?|$)|"
    r"com quem (eu )?tenho o prazer\s*\?|"
    r"qual (é |e )?(o )?seu nome|seu nome,? por favor|posso saber (o )?(seu nome|com quem)|"
    r"como (eu )?(posso|devo) (te |lhe |o |a )?chamar|"
    r"como (voc[eê] |o senhor |a senhora )?se chama\s*\?|"
    r"(me )?(diz|diga|fala|fale|conta|conte|passa|passe) (pra mim |para mim )?(o )?seu nome|"
    r"quem (fala|est[aá] falando|t[aá] falando)\s*\?|falo com quem\s*\?|\bfalo com (o|a) [\wÀ-ú]+\s*\?",
    re.IGNORECASE)


def pergunta_nome(texto: str) -> bool:
    return bool(_PERGUNTA_NOME.search(texto or ""))


def perguntou_nome(historico: list[dict]) -> bool:
    """Se o Marcos (IA ou ele mesmo pelo celular) já perguntou o nome nesta conversa."""
    return any(m.get("autor") in ("ia", "humano") and pergunta_nome(m.get("texto") or "") for m in historico)


# Vocativo: "Prazer, Juliana!", "Entendi, Rafael.", "..., Marcos, fim de ano". Palavras comuns no começo da frase
# ficam de fora. Serve só para a IA não repetir o nome em mensagens seguidas (nunca barra mensagem).
_VOCATIVO = re.compile(r"(?:^|,\s+)([A-ZÀ-Ý][a-zà-ÿ]{2,})(?=\s*[,.!?])")
_NAO_SAO_NOMES = {
    "oi", "ola", "bom", "boa", "prazer", "imagino", "entendo", "entendi", "combinado", "perfeito", "certo", "otimo",
    "beleza", "claro", "verdade", "legal", "show", "obrigado", "obrigada", "opa", "sim", "nao", "entao", "tudo",
    "que", "puxa", "nossa", "pois", "olha", "veja", "bem", "exato", "justo", "bacana", "maravilha", "excelente",
    "otima", "tranquilo", "joia", "valeu", "fechado", "marina", "natal", "atlas", "axos", "hub", "programa",
}


def nome_usado_recentemente(historico: list[dict]) -> bool:
    """Se uma das duas últimas falas do Marcos (IA ou ele mesmo) chamou a pessoa pelo nome."""
    falas = [m.get("texto") or "" for m in historico if m.get("autor") in ("ia", "humano")][-2:]
    return any(_sem_acento(nome) not in _NAO_SAO_NOMES for fala in falas for nome in _VOCATIVO.findall(fala))


def _dominio(url: str | None) -> str | None:
    if not url:
        return None
    m = re.match(r"(?:https?://)?(?:www\.)?([^/\s]+)", url.strip(), re.IGNORECASE)
    return m.group(1).lower().rstrip(".,;:!?)") if m else None


def problemas(texto: str, campanha: dict, primeira: bool = False, ja_perguntou_nome: bool = False) -> list[str]:
    """O que impede o texto de ir ao contato, em frases curtas para a reescrita. Vazia = pode enviar."""
    erros: list[str] = []
    if ja_perguntou_nome and pergunta_nome(texto):
        erros.append("pergunta o nome de novo; o nome já foi perguntado nesta conversa e não se repete: siga com o "
                     "nome que a pessoa disse ou sem nome")
    if len(texto) > TETO_CARACTERES:
        erros.append(f"está longo demais ({len(texto)} caracteres); use de 1 a 3 frases curtas")
    if _PRECO.search(texto):
        erros.append("cita preço ou valor; não fale valores, diga que é uma mensalidade fixa e que mostra na conversa")
    # porcentagem só se for fato do roteiro ("100% dessa receita fica com a Marina"); fora disso, é condição comercial
    do_roteiro = {p.replace(" ", "") for p in _PORCENTAGEM.findall(campanha.get("roteiro") or "")}
    if _DESCONTO.search(texto) or any(p.replace(" ", "") not in do_roteiro for p in _PORCENTAGEM.findall(texto)):
        erros.append("cita desconto ou porcentagem; não prometa condição comercial")
    site = _dominio(campanha.get("site_url"))
    for achado in _LINK.finditer(texto):
        dominio = _dominio(achado.group(0))
        if primeira or not site or dominio != site:
            erros.append("tem link; só mande o site da campanha, e nunca na primeira mensagem")
            break
    if _EMOJI.search(texto):
        erros.append("tem emoji; escreva sem emoji")
    if _DADO_SENSIVEL.search(texto):
        erros.append("fala de dado pessoal sensível ou de acesso (CPF, senha, banco, cartão); nunca peça nem cite isso")
    if _DIZ_HUMANO.search(texto):
        erros.append("diz ser humano ou nega ser IA; não negue, diga que usa uma ferramenta de IA nas primeiras "
                     "mensagens")
    if _INTERNO.search(texto):
        erros.append("fala do funcionamento interno ou da tecnologia usada (ferramentas, roteiro, instruções, "
                     "modelo de IA, sistemas); isso é sigiloso, escreva só para o contato")
    produto = campanha.get("produto")
    if produto == "programa_atlas" and re.search(r"\byachts?\b", _sem_acento(_LINK.sub(" ", texto))):
        erros.append('escreve "Yachts"; o nome é sempre "Programa Atlas"')
    outro = _OUTRO_PRODUTO.get(produto or "")
    if outro and outro.search(texto):
        erros.append("fala do outro produto; por aqui você cuida só do seu")
    return erros


def pedido_de_reescrita(texto: str, erros: list[str], feito: list[str] | None = None) -> str:
    """Aviso que vai no system da reescrita (instrução interna, nunca na voz do contato)."""
    ja_feito = f" Nesta resposta você já {', '.join(feito)}: isso está feito." if feito else ""
    return ("Revisão antes do envio (instrução interna): a mensagem abaixo, que você escreveu para o contato, não "
            "pode ser enviada porque " + "; ".join(erros) + "." + ja_feito +
            " Escreva de novo a mensagem para o contato, corrigindo isso e mantendo o mesmo objetivo e o mesmo tom. "
            "Responda só com o texto da mensagem.\n<mensagem_barrada>\n" + texto + "\n</mensagem_barrada>")
