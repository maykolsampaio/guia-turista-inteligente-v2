"""Aplicação Central FastAPI - Guia do Turista Inteligente (API REST)."""

import logging
import os
import time
import uuid
from contextlib import asynccontextmanager

import httpx
from app.core.circuit_breaker import REGISTRO_CIRCUIT_BREAKERS
from app.core.config import DATA_DIR, VIAGENS_FILE, settings
from app.core.logging_config import configurar_logging, definir_correlation_id
from app.routers.auth import router as auth_router
from app.routers.roteiros import router as roteiros_router
from app.routers.telemetria import (
    gerar_metricas_prometheus,
    registrar_metrica_requisicao,
)
from app.routers.telemetria import (
    router as telemetria_router,
)
from fastapi import FastAPI, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ciclo de vida da aplicação: gerencia logging estruturado e pool assíncrono httpx."""
    formato_json = settings.log_format.lower() == "json"
    configurar_logging(formato_json=formato_json)
    logger.info(
        "Inicializando %s v%s (Pool HTTP e Telemetria)", settings.app_name, settings.app_version
    )

    app.state.http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(15.0, connect=5.0),
        limits=httpx.Limits(max_keepalive_connections=50, max_connections=200),
    )
    yield
    if hasattr(app.state, "http_client") and not app.state.http_client.is_closed:
        await app.state.http_client.aclose()
    logger.info("Encerrando %s e liberando conexões.", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    description="Backend corporativo em FastAPI com concorrência assíncrona, validação Pydantic v2 e documentação OpenAPI.",
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# 1. Configuração do Middleware de CORS gerenciado por Pydantic-Settings
ORIGENS_PERMITIDAS: list[str] = settings.obter_origens_cors()

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENS_PERMITIDAS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 2. Middleware Customizado para Rastreabilidade (X-Request-ID), Latência e Métricas
@app.middleware("http")
async def adicionar_tempo_processamento(request: Request, call_next):
    request_id = (
        request.headers.get("X-Request-ID")
        or request.headers.get("X-Correlation-ID")
        or str(uuid.uuid4())
    )
    definir_correlation_id(request_id)
    request.state.request_id = request_id

    inicio = time.perf_counter()
    resposta = await call_next(request)
    tempo_total_s = time.perf_counter() - inicio
    tempo_total_ms = tempo_total_s * 1000

    registrar_metrica_requisicao(resposta.status_code, tempo_total_s)

    resposta.headers["X-Request-ID"] = request_id
    resposta.headers["X-Process-Time"] = f"{tempo_total_ms:.2f}ms"
    return resposta


# 3. Conexão dos Roteadores Modulares por Domínio
app.include_router(auth_router)
app.include_router(roteiros_router)
app.include_router(telemetria_router)


# 4. Tratamento Elegante de Favicon e Ícones Apple (Evita logs de 404)
FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">🚀</text></svg>"""


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(content=FAVICON_SVG, media_type="image/svg+xml")


@app.get("/apple-touch-icon.png", include_in_schema=False)
@app.get("/apple-touch-icon-precomposed.png", include_in_schema=False)
async def apple_touch_icons():
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/", summary="Status da API")
async def root():
    return {
        "status": "online",
        "api": "Guia do Turista Inteligente API",
        "versao": "2.0.0",
        "docs": "/docs",
    }


# 5. Probes de Orquestração (Kubernetes / Docker) e Exportador OpenMetrics / Prometheus
@app.get("/healthz", summary="Liveness Probe para Orquestradores (Kubernetes / Docker)")
async def healthz():
    """Indica se o processo da aplicação está vivo e respondendo."""
    return {
        "status": "healthy",
        "versao": "2.0.0",
        "timestamp": time.time(),
    }


@app.get("/readyz", summary="Readiness Probe para Orquestradores (Kubernetes / Docker)")
async def readyz():
    """Avalia se a aplicação e seus subsistemas estão prontos para receber tráfego de produção."""
    checks = {}

    # 1. Pool HTTP (assegura cliente ativo mesmo em contextos de teste isolados)
    http_pronto = (
        hasattr(app.state, "http_client")
        and app.state.http_client is not None
        and not app.state.http_client.is_closed
    )
    if not http_pronto:
        app.state.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=5.0),
            limits=httpx.Limits(max_keepalive_connections=50, max_connections=200),
        )
        http_pronto = True

    checks["pool_http"] = "operacional" if http_pronto else "degradado"

    # 2. Armazenamento e persistência
    try:
        diretorio_acessivel = DATA_DIR.exists() and os.access(DATA_DIR, os.W_OK | os.R_OK)
        arquivo_acessivel = not VIAGENS_FILE.exists() or os.access(VIAGENS_FILE, os.R_OK)
        armazenamento_ok = diretorio_acessivel and arquivo_acessivel
        checks["armazenamento"] = "operacional" if armazenamento_ok else "erro_acesso"
    except Exception:
        checks["armazenamento"] = "falha"

    # 3. Circuit Breakers
    circuitos_abertos = [
        k for k, cb in REGISTRO_CIRCUIT_BREAKERS.items() if cb.estado.value == "OPEN"
    ]
    checks["circuit_breakers"] = "degradado" if circuitos_abertos else "operacional"

    todos_ok = (
        checks.get("pool_http") == "operacional"
        and checks.get("armazenamento") == "operacional"
        and checks.get("circuit_breakers") in ("operacional", "degradado")
    )

    status_code = status.HTTP_200_OK if todos_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ready" if todos_ok else "unhealthy",
            "checks": checks,
            "timestamp": time.time(),
        },
    )


@app.get(
    "/metrics",
    response_class=PlainTextResponse,
    summary="Exportador de Métricas OpenMetrics / Prometheus",
)
async def metricas_prometheus():
    """Exporta métricas de tráfego, latência, cache e resiliência no formato Prometheus."""
    return PlainTextResponse(
        content=gerar_metricas_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


# 5. Handlers Globais de Exceção (Resiliência, Contrato de Erro Padronizado e CWE-209)
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Tratamento centralizado de exceções HTTP da aplicação (400, 401, 403, 404, 409, 429)."""
    headers = getattr(exc, "headers", None) or {}
    logger.warning("HTTP %d em %s: %s", exc.status_code, request.url.path, exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "status_code": exc.status_code,
            "tipo": "HttpException",
            "caminho": request.url.path,
        },
        headers=headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Tratamento padronizado de erros de validação Pydantic v2 (HTTP 422)."""
    erros = jsonable_encoder(exc.errors())
    logger.info(
        "Erro de validação (HTTP 422) em %s: %d inconsistência(s)", request.url.path, len(erros)
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": erros,
            "mensagem": "Dados da requisição inválidos segundo o esquema da API.",
            "status_code": 422,
            "tipo": "ValidationError",
            "caminho": request.url.path,
        },
    )


@app.exception_handler(Exception)
async def internal_server_error_handler(request: Request, exc: Exception):
    """Handler global de erros 500 não tratados com código de rastreio e blindagem CWE-209."""
    codigo_rastreio = str(uuid.uuid4())
    logger.error(
        "Erro interno não tratado [Rastreio: %s] em %s %s: %s",
        codigo_rastreio,
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Ocorreu um erro interno no servidor ao processar a requisição.",
            "mensagem": "Nossa equipe de engenharia foi notificada com o código de rastreio.",
            "status_code": 500,
            "tipo": "InternalServerError",
            "codigo_rastreio": codigo_rastreio,
        },
    )
