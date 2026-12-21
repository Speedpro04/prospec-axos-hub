"""O que toda fonte do garimpo devolve: uma empresa encontrada, no mesmo formato."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Empresa:
    fonte: str                 # google_maps ou cnpj
    id_externo: str            # id do lugar no Google ou o CNPJ (14 dígitos)
    nome: str
    telefone: str | None = None
    endereco: str | None = None
    cidade: str | None = None
    uf: str | None = None
    site: str | None = None
    categoria: str | None = None          # Google: tipo principal; Receita: atividade principal
    tipos: list[str] = field(default_factory=list)
    situacao: str | None = None           # Google: OPERATIONAL, CLOSED_TEMPORARILY, CLOSED_PERMANENTLY
    telefones: list[str] = field(default_factory=list)  # todos os números conhecidos, o principal primeiro
    razao_social: str | None = None       # Receita: nome empresarial, quando o nome mostrado é o fantasia
    atividades: list[str] = field(default_factory=list)  # Receita: atividades secundárias
    documento: str | None = None          # Receita: CNPJ formatado
    porte: str | None = None              # Receita: micro empresa, pequena, média ou grande

    def numeros(self) -> list[str]:
        """Os números da empresa, sem repetir, o principal primeiro."""
        saida: list[str] = []
        for t in [self.telefone, *self.telefones]:
            if t and t not in saida:
                saida.append(t)
        return saida


@dataclass
class Pagina:
    empresas: list[Empresa]
    proxima: str | None = None


class ErroFonte(Exception):
    """A fonte recusou ou falhou: a rodada para de buscar e guarda o motivo."""
