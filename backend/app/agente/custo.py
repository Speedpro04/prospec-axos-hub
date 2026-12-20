"""Custo do Claude Haiku 5.5 (prompts até 100K tokens).

US$ por 1M tokens: entrada 0,10; saída 0,50; leitura de cache 0,01 (0,1x);
escrita de cache de 5 min 0,125 (1,25x). Conferir a tabela de preços oficial
antes de usar estes números para orçamento.
"""

PRECO_POR_MILHAO = {
    "tokens_entrada": 0.10,
    "tokens_saida": 0.50,
    "tokens_cache_leitura": 0.01,
    "tokens_cache_escrita": 0.125,
}


def uso_de(usage) -> dict:
    return {
        "tokens_entrada": getattr(usage, "input_tokens", 0) or 0,
        "tokens_saida": getattr(usage, "output_tokens", 0) or 0,
        "tokens_cache_leitura": getattr(usage, "cache_read_input_tokens", 0) or 0,
        "tokens_cache_escrita": getattr(usage, "cache_creation_input_tokens", 0) or 0,
    }


def custo_usd(uso: dict) -> float:
    return sum(uso.get(k, 0) * preco / 1_000_000 for k, preco in PRECO_POR_MILHAO.items())
