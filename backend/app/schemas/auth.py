"""Schemas Pydantic v2 para Autenticação e Perfis de Usuário."""

from pydantic import BaseModel, ConfigDict, Field


class UsuarioPerfil(BaseModel):
    """Modelo de dados do perfil do usuário autenticado."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="Identificador único (Google Sub ID ou Visitante UUID)")
    nome: str = Field(default="Viajante", description="Nome completo do usuário")
    email: str = Field(default="", description="Endereço de e-mail")
    foto: str = Field(
        default="https://ui-avatars.com/api/?name=Viajante&background=0284c7&color=fff",
        description="URL da foto de perfil",
    )
    e_visitante: bool = Field(
        default=False, description="Indica se é uma sessão temporária de visitante"
    )
    criado_em: float | None = Field(
        default=None, description="Timestamp de criação da sessão (em segundos epoch)"
    )
    ttl_segundos: int | None = Field(
        default=None,
        description="Tempo de vida útil (TTL) da sessão temporária em segundos (ex: 7200 para 2h)",
    )


class TokenGoogleRequest(BaseModel):
    """Payload recebido do Google Identity Services."""

    credential: str = Field(min_length=10, description="Token JWT retornado pelo Google Sign-In")


class LoginResponse(BaseModel):
    """Resposta entregue após autenticação bem-sucedida."""

    sucesso: bool = True
    mensagem: str = "Login efetuado com sucesso"
    usuario: UsuarioPerfil
    token_acesso: str | None = Field(
        default=None,
        description="Token de sessão assinado com HMAC-SHA256 para autenticação em requisições subsequentes",
    )
    tipo_token: str = Field(default="bearer", description="Tipo do token (bearer)")
