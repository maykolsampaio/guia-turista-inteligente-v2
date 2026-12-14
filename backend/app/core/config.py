"""Configurações centrais do Microsserviço Guia do Turista Inteligente (FastAPI).

Implementa o padrão corporativo de configuração com validação e tipagem estrita
via Pydantic v2 e Pydantic-Settings (BaseSettings).
"""

from __future__ import annotations

from pathlib import Path
import secrets

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Raiz do projeto backend
PASTA_RAIZ_BACKEND = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Esquema declarativo de configuração e variáveis de ambiente da aplicação."""

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    # ── Metadados do Microsserviço ─────────────────────────────────────────────
    app_name: str = Field(
        default="Guia do Turista Inteligente - API REST",
        description="Nome canônico do microsserviço exibido na documentação OpenAPI.",
    )
    app_version: str = Field(
        default="2.0.0",
        description="Versão semântica da API corporativa.",
    )
    environment: str = Field(
        default="development",
        description="Ambiente de execução atual ('development', 'staging', 'production').",
    )
    port: int = Field(
        default=8001,
        ge=1,
        le=65535,
        description="Porta de escuta do servidor HTTP assíncrono (Uvicorn).",
    )
    log_format: str = Field(
        default="text",
        description="Formato de saída dos logs estruturados ('text' ou 'json').",
    )

    # ── Segurança e Controle de Acesso ─────────────────────────────────────────
    secret_key: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32),
        min_length=16,
        description="Chave secreta para assinatura e validação criptográfica de tokens HMAC-SHA256.",
    )
    sistema_api_key: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32),
        min_length=8,
        description="Chave mestra administrativa para autenticação de webhooks e endpoints internos.",
    )
    google_client_id: str = Field(
        default="",
        description="Client ID para validação de credenciais OAuth2 Google.",
    )
    allowed_origins_raw: str = Field(
        default="",
        validation_alias=AliasChoices("ALLOWED_ORIGINS", "CORS_ORIGINS"),
        description="Lista de origens permitidas separadas por vírgula para controle de CORS.",
    )

    # ── Provedores Externos e Inteligência Artificial ─────────────────────────
    gemini_key: str = Field(
        default="",
        validation_alias=AliasChoices("GEMINI_KEY", "GEMINI_API_KEY"),
        description="Chave da API Google Gemini para geração de roteiros com IA Generativa.",
    )
    google_maps_api_key: str = Field(
        default="",
        description="Chave opcional do Google Maps Routes API (v2) para rotas ecológicas.",
    )
    open_charge_map_key: str = Field(
        default="",
        description="Chave de API do Open Charge Map para consulta de carregadores elétricos.",
    )

    # ── Diretórios e Arquivos de Persistência ──────────────────────────────────
    base_dir: Path = Field(
        default_factory=lambda: PASTA_RAIZ_BACKEND,
        description="Diretório raiz do projeto backend.",
    )
    static_dir: Path = Field(
        default_factory=lambda: PASTA_RAIZ_BACKEND / "static",
        description="Diretório de arquivos estáticos.",
    )
    data_dir: Path = Field(
        default_factory=lambda: PASTA_RAIZ_BACKEND / "static" / "data",
        description="Diretório de armazenamento de dados JSON e persistência.",
    )
    viagens_file: Path = Field(
        default_factory=lambda: PASTA_RAIZ_BACKEND / "static" / "data" / "viagens.json",
        description="Arquivo JSON de persistência das viagens dos usuários.",
    )
    pontos_file: Path = Field(
        default_factory=lambda: PASTA_RAIZ_BACKEND / "static" / "data" / "pontos_turisticos.json",
        description="Arquivo JSON do catálogo de pontos turísticos.",
    )

    @field_validator("port")
    @classmethod
    def validar_porta(cls, v: int) -> int:
        if not (1 <= v <= 65535):
            raise ValueError(f"Porta {v} inválida. Deve estar entre 1 e 65535.")
        return v

    def obter_origens_cors(self) -> list[str]:
        """Retorna lista sanitizada de origens permitidas para CORS sem wildcards permissivos."""
        padroes = [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
            "http://localhost:5500",
            "http://127.0.0.1:5500",
        ]
        if not self.allowed_origins_raw:
            return padroes
        origens = [
            orig.strip()
            for orig in self.allowed_origins_raw.split(",")
            if orig.strip() and orig.strip() != "*"
        ]
        return origens if origens else padroes

    def e_producao(self) -> bool:
        """Indica se a aplicação está rodando em ambiente de produção."""
        return self.environment.lower() in ("production", "prod")


# Instância singleton do container de configurações
settings = Settings()

# ─── Aliases e Constantes para Compatibilidade Retroativa ──────────────────────
BASE_DIR = settings.base_dir
STATIC_DIR = settings.static_dir
DATA_DIR = settings.data_dir
VIAGENS_FILE = settings.viagens_file
PONTOS_FILE = settings.pontos_file

PORT = settings.port
SECRET_KEY = settings.secret_key
SISTEMA_API_KEY = settings.sistema_api_key
GOOGLE_CLIENT_ID = settings.google_client_id
GEMINI_KEY = settings.gemini_key
GOOGLE_MAPS_API_KEY = settings.google_maps_api_key
OPEN_CHARGE_MAP_KEY = settings.open_charge_map_key

ANP_PRECOS_BASE_URL = (
    "https://www.gov.br/anp/pt-br/assuntos/precos-e-defesa-da-concorrencia/"
    "precos/precos-revenda-e-de-distribuicao-combustiveis/"
    "arquivos-do-sistema-de-levantamento-de-precos"
)

# Tabela canônica de estados brasileiros (UF)
ESTADOS_BRASIL: dict[str, str] = {
    "AC": "Acre",
    "AL": "Alagoas",
    "AP": "Amapá",
    "AM": "Amazonas",
    "BA": "Bahia",
    "CE": "Ceará",
    "DF": "Distrito Federal",
    "ES": "Espírito Santo",
    "GO": "Goiás",
    "MA": "Maranhão",
    "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais",
    "PA": "Pará",
    "PB": "Paraíba",
    "PR": "Paraná",
    "PE": "Pernambuco",
    "PI": "Piauí",
    "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul",
    "RO": "Rondônia",
    "RR": "Roraima",
    "SC": "Santa Catarina",
    "SP": "São Paulo",
    "SE": "Sergipe",
    "TO": "Tocantins",
}
