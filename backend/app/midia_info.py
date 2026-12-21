"""O que o agente, o atendimento e o painel compartilham sobre as mídias da campanha.

Fica fora de app/servicos/midias.py para não criar import circular (painel -> atendimento).
"""

from __future__ import annotations

ROTULO = {"imagem": "imagem", "video": "vídeo", "audio": "áudio", "documento": "PDF"}
LINK_ENVIO_SEG = 15 * 60  # a Evolution baixa logo; o link não precisa durar


def nome_para_o_lead(midia: dict) -> str:
    """Nome com a extensão certa, para o documento aparecer bem no WhatsApp."""
    ext = midia["caminho"].rsplit(".", 1)[-1]
    nome = midia["nome"]
    return nome if nome.lower().endswith("." + ext) else f"{nome}.{ext}"


def texto_da_mensagem(midia: dict) -> str:
    """O que fica gravado em `mensagens`: aparece no painel e no histórico que a IA lê."""
    return f"[arquivo enviado: {midia['nome']} ({ROTULO[midia['tipo']]})]"


def para_o_prompt(midias: list[dict]) -> str:
    return "\n".join(f'- id: {m["id"]} | {ROTULO[m["tipo"]]} "{m["nome"]}" | quando usar: {m["quando_usar"]}'
                     for m in midias)
