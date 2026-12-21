"""A IA (Claude Haiku 5.5) diz se cada empresa encontrada tem o perfil de cliente do produto.

Uma chamada por página de até 20 empresas, com saída estruturada (JSON validado pela API).
Regras do modelo (AGENT.md, seção 1): effort explícito em `output_config`, sem temperature e sem prefill;
o thinking adaptativo é o padrão do Haiku 5.5 e não é enviado.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from app.agente.custo import custo_usd, uso_de
from app.garimpo.empresa import Empresa
from app.garimpo.perfis import PERFIS

log = logging.getLogger(__name__)

MAX_TOKENS = 4096

ESQUEMA = {
    "type": "object",
    "properties": {
        "avaliacoes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "perfil": {"type": "string", "enum": ["sim", "talvez", "nao"]},
                    "score": {"type": "integer"},
                    "motivo": {"type": "string"},
                },
                "required": ["id", "perfil", "score", "motivo"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["avaliacoes"],
    "additionalProperties": False,
}

INSTRUCOES = (
    "Você filtra empresas encontradas no Google Maps ou no cadastro de CNPJ da Receita Federal para a "
    "prospecção da Axos Hub por WhatsApp.\n"
    "Para cada empresa da lista, diga se ela pode ser cliente do produto abaixo:\n"
    "- perfil \"sim\": a atividade bate com o perfil;\n"
    "- perfil \"talvez\": pode bater, mas os dados não deixam claro;\n"
    "- perfil \"nao\": a atividade não tem relação com o produto.\n"
    "score de 0 a 100: a chance de ser um bom cliente. motivo: uma frase curta em português, até 15 "
    "palavras, dizendo o que você viu nos dados. Julgue só pelos dados da lista, sem inventar nada.\n"
    "Responda uma avaliação para cada id da lista, usando o mesmo id."
)


class ErroAvaliacao(Exception):
    """A IA não devolveu uma avaliação usável para esta página (o custo da chamada vem junto)."""

    def __init__(self, mensagem: str, uso: dict | None = None, custo: float = 0.0) -> None:
        super().__init__(mensagem)
        self.uso = uso or {}
        self.custo = custo


@dataclass
class Avaliacao:
    perfil: str      # sim, talvez, nao
    score: int
    motivo: str


def _linha(chave: str, e: Empresa) -> str:
    partes = [f"{chave} | {e.nome}"]
    if e.razao_social and e.razao_social != e.nome:
        partes.append(f"razão social: {e.razao_social}")
    if e.categoria:
        partes.append(f"{'atividade principal' if e.fonte == 'cnpj' else 'categoria'}: {e.categoria}")
    if e.atividades:
        partes.append("outras atividades: " + "; ".join(e.atividades[:6]))
    if e.tipos:
        partes.append("tipos: " + ", ".join(e.tipos[:6]))
    if e.porte:
        partes.append(f"porte: {e.porte}")
    if e.cidade or e.uf:
        partes.append("/".join(x for x in (e.cidade, e.uf) if x))
    if e.site:
        partes.append(f"site: {e.site}")
    return " | ".join(partes)


class Avaliador:
    def __init__(self, cliente, modelo: str, effort: str = "low") -> None:
        self._cliente = cliente
        self.modelo = modelo
        self._effort = effort

    async def avaliar(self, produto: str, empresas: list[Empresa]) -> tuple[dict[str, Avaliacao], dict, float]:
        """Devolve {id_externo: Avaliacao}, o uso de tokens e o custo em dólar."""
        if not empresas:
            return {}, {}, 0.0
        chaves = {f"e{i + 1}": e for i, e in enumerate(empresas)}
        lista = "\n".join(_linha(k, e) for k, e in chaves.items())
        resposta = await self._cliente.messages.create(
            model=self.modelo,
            max_tokens=MAX_TOKENS,
            system=f"{INSTRUCOES}\n\n<produto>\n{PERFIS[produto]}\n</produto>",
            messages=[{"role": "user", "content": f"<empresas>\n{lista}\n</empresas>"}],
            output_config={"effort": self._effort, "format": {"type": "json_schema", "schema": ESQUEMA}},
        )
        uso = uso_de(resposta.usage)
        custo = custo_usd(uso)
        if resposta.stop_reason in ("refusal", "max_tokens"):
            raise ErroAvaliacao(f"A IA parou sem avaliar ({resposta.stop_reason}).", uso, custo)
        texto = next((b.text for b in resposta.content if b.type == "text"), "")
        try:
            itens = json.loads(texto)["avaliacoes"]
        except (ValueError, KeyError, TypeError) as e:
            raise ErroAvaliacao("A IA devolveu uma avaliação que não deu para ler.", uso, custo) from e
        saida: dict[str, Avaliacao] = {}
        for item in itens:
            empresa = chaves.get(str(item.get("id")))
            if empresa is None or item.get("perfil") not in ("sim", "talvez", "nao"):
                continue
            score = max(0, min(100, int(item.get("score") or 0)))
            saida[empresa.id_externo] = Avaliacao(item["perfil"], score, str(item.get("motivo") or "").strip()[:200])
        return saida, uso, custo
