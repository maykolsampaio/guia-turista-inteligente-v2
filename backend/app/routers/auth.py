"""Roteador de Autenticação (Google OAuth JWT e Modo Visitante)."""

import time
import uuid

import httpx
from app.core.config import GOOGLE_CLIENT_ID
from app.core.dependencies import gerar_token_sessao, obter_http_client, sanitizar_user_id
from app.schemas.auth import LoginResponse, TokenGoogleRequest, UsuarioPerfil
from app.services.storage_service import (
    limpar_dados_visitante_async,
    limpar_todos_visitantes_expirados_async,
)
from fastapi import APIRouter, Depends, HTTPException, status

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticação & Sessões"])


@router.post(
    "/google",
    response_model=LoginResponse,
    summary="Autenticar via Google Sign-In (JWT)",
)
async def login_google(
    payload: TokenGoogleRequest,
    client: httpx.AsyncClient = Depends(obter_http_client),
):
    """Valida o token JWT diretamente com os servidores de identidade do Google."""
    token = payload.credential.strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de credencial vazio.",
        )

    url = "https://oauth2.googleapis.com/tokeninfo"
    try:
        resp = await client.get(url, params={"id_token": token})
        if resp.status_code == 200:
            dados = resp.json()
            if GOOGLE_CLIENT_ID and dados.get("aud") != GOOGLE_CLIENT_ID:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Audience do token Google inválido.",
                )

            perfil = UsuarioPerfil(
                id=dados.get("sub", str(uuid.uuid4())),
                nome=dados.get("name", "Viajante"),
                email=dados.get("email", ""),
                foto=dados.get(
                    "picture",
                    "https://ui-avatars.com/api/?name=Viajante&background=0284c7&color=fff",
                ),
                e_visitante=False,
                criado_em=time.time(),
            )
            token_acesso = gerar_token_sessao(perfil.id, e_visitante=False, ttl_segundos=604800)
            return LoginResponse(
                sucesso=True,
                mensagem="Login Google validado com sucesso!",
                usuario=perfil,
                token_acesso=token_acesso,
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Falha de comunicação com o servidor de auth do Google: {exc}",
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credencial Google inválida ou expirada.",
    )


@router.post(
    "/visitante",
    response_model=LoginResponse,
    summary="Iniciar sessão em Modo Visitante (Demo)",
)
async def login_visitante():
    """Gera um perfil volátil de visitante para testes com TTL de 2 horas (7200s)."""
    visitante_id = f"visitante-{uuid.uuid4().hex[:6]}"
    agora = time.time()
    perfil = UsuarioPerfil(
        id=visitante_id,
        nome="Viajante Convidado",
        email="visitante@demo.local",
        foto="https://ui-avatars.com/api/?name=Visitante&background=0284c7&color=fff",
        e_visitante=True,
        criado_em=agora,
        ttl_segundos=7200,
    )
    token_acesso = gerar_token_sessao(visitante_id, e_visitante=True, ttl_segundos=7200)
    return LoginResponse(
        sucesso=True,
        mensagem="Sessão de visitante iniciada com sucesso (persistência volátil: 2 horas).",
        usuario=perfil,
        token_acesso=token_acesso,
    )


@router.post(
    "/visitante/limpar-expirados",
    summary="Purgar dados de visitantes com mais de 2 horas",
)
async def purgar_visitantes_expirados():
    """Executa a limpeza em lote de roteiros e sessões de visitantes expiradas (> 2 horas)."""
    total = await limpar_todos_visitantes_expirados_async()
    return {
        "sucesso": True,
        "mensagem": f"{total} roteiros expirados de visitantes foram purgados com sucesso.",
        "total_purgados": total,
    }


@router.delete(
    "/visitante/{user_id:path}",
    summary="Limpar dados temporários do usuário visitante",
)
@router.post(
    "/visitante/{user_id:path}/encerrar",
    summary="Encerrar sessão de visitante (compatível com navigator.sendBeacon e fechamento de aba)",
)
async def encerrar_sessao_visitante(user_id: str):
    """Remove todos os dados e histórico do visitante por expiração (2h) ou fechamento de aba com higienização estrita."""
    user_id_limpo = sanitizar_user_id(user_id)
    if not user_id_limpo.startswith("visitante"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este endpoint é exclusivo para sessões voláteis de visitantes.",
        )
    removido = await limpar_dados_visitante_async(user_id_limpo)
    return {
        "sucesso": True,
        "mensagem": "Dados da sessão de visitante limpos com sucesso.",
        "user_id": user_id_limpo,
        "removido": removido,
    }
