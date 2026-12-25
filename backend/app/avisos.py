"""Tipos de aviso ao Marcos e a chave de liga/desliga de cada um em public.configuracoes."""

TIPOS_AVISO: dict[str, str] = {
    "handoff": "aviso_handoff",                    # conversa passada para o Marcos (lead quente)
    "duvida": "aviso_handoff",                     # pergunta sem resposta no roteiro; a IA segue a conversa
    "agendamento": "aviso_agendamento",            # call agendada pela IA
    "desconectado": "aviso_desconectado",          # número caiu na Evolution
    "campanha_pausada": "aviso_campanha_pausada",  # pausa automática por baixa resposta
    "fora_do_esperado": "aviso_fora_do_esperado",  # lead no número errado ou pedido de LGPD
}
# "gasto" (alerta de gasto com IA) não tem chave: liga quando o alerta tem valor.
