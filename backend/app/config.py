"""Configuração lida do ambiente (.env local ou variáveis do EasyPanel)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Supabase (a chave secreta fica só aqui no backend)
    supabase_url: str = ""
    supabase_secret_key: str = ""

    # Anthropic: sem chave no código. Em produção, ANTHROPIC_API_KEY no EasyPanel;
    # na máquina de desenvolvimento, `ant auth login` também funciona.
    modelo: str = "claude-haiku-5-5"
    effort: str = "low"

    # WhatsApp
    whatsapp_provider: str = "evolution"
    evolution_url: str = ""
    evolution_api_key: str = ""
    webhook_token: str = Field(default="", description="Segredo na URL do webhook")

    # Segurança de teste: com modo_teste ligado, só sai mensagem para os números permitidos.
    modo_teste: bool = True
    numeros_permitidos: str = ""  # lista separada por vírgula, em E.164
    numero_aviso_marcos: str = ""

    # Painel e ferramentas internas
    admin_token: str = ""

    # Garimpeiro de leads (Google Places). Sem chave, o garimpo não roda.
    google_places_api_key: str = ""
    garimpo_teto_buscas_mes: int = 900  # o Google dá cerca de 1.000 buscas com telefone por mês
    garimpo_hora: int = 7               # a rodada do dia começa a partir desta hora (Brasília)

    # Comportamento
    worker_ativo: bool = False
    espera_agrupamento_seg: float = 8.0
    max_historico: int = 30
    max_voltas_ferramenta: int = 4
    max_respostas_ia: int = 20
    fuso: str = "America/Sao_Paulo"

    @property
    def permitidos(self) -> set[str]:
        return {n.strip() for n in self.numeros_permitidos.split(",") if n.strip()}


@lru_cache
def config() -> Config:
    return Config()
