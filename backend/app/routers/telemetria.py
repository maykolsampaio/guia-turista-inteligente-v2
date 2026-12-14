"""Roteador de Telemetria, Métricas e Tarefas Assíncronas em Background."""

import asyncio
import logging
import time
from typing import Any

from app.core.cache import CACHE_SISTEMA
from app.core.circuit_breaker import REGISTRO_CIRCUIT_BREAKERS
from app.core.dependencies import sanitizar_user_id, verificar_api_key
from app.services.storage_service import (
    contar_total_roteiros_sistema_async,
    contar_total_roteiros_usuario_async,
)
from fastapi import APIRouter, BackgroundTasks, Depends, Header
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/telemetria", tags=["Telemetria & Métricas"])

MAX_SESSOES_ATIVAS_MEMORIA = 100
TTL_EXPIRACAO_SESSAO_SEGUNDOS = 7200.0  # 2 horas

ESTATISTICAS_SISTEMA: dict[str, Any] = {
    "total_roteiros_gerados": 0,
    "tempo_inicio": time.time(),
    "provedores_ativos": ["Open-Meteo", "OSRM", "Google Gemini"],
    "historico_latencias_ms": [],
    "tempo_medio_geracao_ms": 0.0,
    "ultima_requisicao": None,
    "gargalos_detectados": [],
    "diagnostico_gargalo": None,
    "sessoes_ativas": {},
}

METRICAS_HTTP: dict[str, Any] = {
    "contadores": {
        "2xx": 0,
        "4xx": 0,
        "5xx": 0,
    },
    "latencias_s": [],
}


def registrar_metrica_requisicao(status_code: int, latencia_s: float) -> None:
    """Registra código de status HTTP e latência para exportação OpenMetrics."""
    if 200 <= status_code < 300:
        METRICAS_HTTP["contadores"]["2xx"] += 1
    elif 400 <= status_code < 500:
        METRICAS_HTTP["contadores"]["4xx"] += 1
    elif status_code >= 500:
        METRICAS_HTTP["contadores"]["5xx"] += 1

    latencias = METRICAS_HTTP["latencias_s"]
    latencias.append(latencia_s)
    if len(latencias) > 100:
        latencias.pop(0)


def gerar_metricas_prometheus() -> str:
    """Gera formato de texto padrão OpenMetrics / Prometheus para scraping de telemetria."""
    uptime = time.time() - ESTATISTICAS_SISTEMA["tempo_inicio"]
    total_roteiros = ESTATISTICAS_SISTEMA["total_roteiros_gerados"]
    cache_hits = getattr(CACHE_SISTEMA, "_hits", 0)
    cache_misses = getattr(CACHE_SISTEMA, "_misses", 0)

    latencias = METRICAS_HTTP["latencias_s"]
    latencia_media_s = (sum(latencias) / len(latencias)) if latencias else 0.0

    linhas = [
        "# HELP turista_uptime_seconds Tempo de atividade da aplicacao em segundos.",
        "# TYPE turista_uptime_seconds gauge",
        f"turista_uptime_seconds {uptime:.2f}",
        "",
        "# HELP turista_http_requests_total Total de requisicoes HTTP atendidas por classe de status.",
        "# TYPE turista_http_requests_total counter",
        f'turista_http_requests_total{{status="2xx"}} {METRICAS_HTTP["contadores"]["2xx"]}',
        f'turista_http_requests_total{{status="4xx"}} {METRICAS_HTTP["contadores"]["4xx"]}',
        f'turista_http_requests_total{{status="5xx"}} {METRICAS_HTTP["contadores"]["5xx"]}',
        "",
        "# HELP turista_http_request_duration_seconds Latencia media de processamento de requisicoes em segundos.",
        "# TYPE turista_http_request_duration_seconds gauge",
        f"turista_http_request_duration_seconds {latencia_media_s:.4f}",
        "",
        "# HELP turista_roteiros_gerados_total Total de roteiros gerados pela aplicacao.",
        "# TYPE turista_roteiros_gerados_total counter",
        f"turista_roteiros_gerados_total {total_roteiros}",
        "",
        "# HELP turista_cache_hits_total Total de consultas atendidas pelo cache em memoria.",
        "# TYPE turista_cache_hits_total counter",
        f"turista_cache_hits_total {cache_hits}",
        "",
        "# HELP turista_cache_misses_total Total de consultas que precisaram de resolucao externa.",
        "# TYPE turista_cache_misses_total counter",
        f"turista_cache_misses_total {cache_misses}",
        "",
        "# HELP turista_circuit_breaker_state Estado dos circuit breakers (0=fechado/operacional, 1=semiaberto, 2=aberto/falha).",
        "# TYPE turista_circuit_breaker_state gauge",
    ]

    for nome, cb in REGISTRO_CIRCUIT_BREAKERS.items():
        estado_str = cb.estado.value if hasattr(cb.estado, "value") else str(cb.estado)
        val = 0 if estado_str == "CLOSED" else (1 if estado_str == "HALF_OPEN" else 2)
        linhas.append(f'turista_circuit_breaker_state{{service="{nome}"}} {val}')

    return "\n".join(linhas) + "\n"


class SessaoTelemetriaRequest(BaseModel):
    user_id: str = Field(..., description="Identificador do usuário logado ou visitante")
    user_nome: str | None = Field("Visitante", description="Nome de exibição do usuário")
    modo_auth: str = Field("visitante", description="Modo de autenticação: 'google' ou 'visitante'")
    tempo_inicio: float = Field(..., description="Timestamp epoch do início da sessão")
    tempo_total_sessao_segundos: float = Field(
        ..., description="Tempo decorrido da sessão em segundos"
    )
    tipo_conexao: str | None = Field(
        "4g", description="Tipo de conexão do navegador (4g, 3g, wifi, etc)"
    )
    rtt_ms: int | None = Field(
        None, description="Round-Trip Time estimado da rede em milissegundos"
    )
    downlink_mbps: float | None = Field(None, description="Velocidade estimada de download em Mbps")
    status_rede: str | None = Field("Estável", description="Classificação da qualidade da rede")


def registrar_telemetria_viagem(
    origem: str,
    destino: str,
    tempo_total_ms: float,
    etapas_ms: dict[str, float],
    status: str = "sucesso",
    user_id: str | None = None,
) -> None:
    """Registra estatísticas detalhadas de execução, latência e diagnóstico de gargalos."""
    ESTATISTICAS_SISTEMA["total_roteiros_gerados"] += 1
    latencias = ESTATISTICAS_SISTEMA["historico_latencias_ms"]
    latencias.append(tempo_total_ms)
    if len(latencias) > 50:
        latencias.pop(0)

    ESTATISTICAS_SISTEMA["tempo_medio_geracao_ms"] = round(sum(latencias) / len(latencias), 2)

    # 1. Identificar tempo de cada serviço externo e do servidor local
    t_geo = etapas_ms.get("geocodificacao_ms", 0.0)
    t_clima = etapas_ms.get("clima_ms", 0.0)
    t_rota = etapas_ms.get("roteamento_ms", 0.0)
    t_ia = etapas_ms.get("ia_gemini_ms", 0.0)
    t_serv_concorrentes = etapas_ms.get("servicos_concorrentes_ms", 0.0)
    t_servidor = etapas_ms.get(
        "servidor_processamento_ms",
        max(0.0, tempo_total_ms - (t_geo + t_serv_concorrentes)),
    )

    # 2. Mapeamento de APIs externas com nomes amigáveis e descrições técnicas
    apis_candidatas: list[tuple[str, float, str]] = []
    if t_ia > 0:
        apis_candidatas.append(
            ("Google Gemini (IA)", t_ia, "síntese generativa de roteiro na nuvem")
        )
    if t_rota > 0:
        apis_candidatas.append(
            ("OSRM / Google Maps (Roteamento)", t_rota, "cálculo de traçado rodoviário e rodovias")
        )
    if t_geo > 0:
        apis_candidatas.append(
            ("Nominatim / OSM (Geocoding)", t_geo, "resolução de coordenadas geográficas")
        )
    if t_clima > 0:
        apis_candidatas.append(("Open-Meteo (Clima)", t_clima, "previsão meteorológica do destino"))

    # Fallback se apenas servicos_concorrentes_ms estiver presente (ex: mocks ou requisições legadas)
    if not apis_candidatas and t_serv_concorrentes > 0:
        apis_candidatas.append(
            (
                "APIs Concorrentes (Clima, Rota e IA)",
                t_serv_concorrentes,
                "consultas externas combinadas",
            )
        )
        if t_geo > 0:
            apis_candidatas.append(
                ("Nominatim / OSM (Geocoding)", t_geo, "resolução de coordenadas")
            )

    api_mais_lenta = max(apis_candidatas, key=lambda x: x[1]) if apis_candidatas else None

    tempo_externo_total = t_geo + (
        t_serv_concorrentes if t_serv_concorrentes > 0 else (max(t_clima, t_rota) + t_ia)
    )
    eh_lentidao_externa = tempo_externo_total > 2000 or (
        tempo_total_ms > 2500 and tempo_externo_total >= (tempo_total_ms * 0.7)
    )
    eh_gargalo_servidor = t_servidor > 1000

    gargalos = []
    diagnostico_info: dict[str, Any] = {
        "origem": "nenhum",
        "titulo": "Desempenho Estável",
        "api_mais_lenta": None,
        "tempo_servidor_ms": round(t_servidor, 1),
        "tempo_externo_ms": round(tempo_externo_total, 1),
        "servidor_saudavel": not eh_gargalo_servidor,
    }

    if api_mais_lenta:
        pct_mais_lenta = (api_mais_lenta[1] / tempo_total_ms * 100.0) if tempo_total_ms > 0 else 0.0
        diagnostico_info["api_mais_lenta"] = {
            "nome": api_mais_lenta[0],
            "tempo_ms": round(api_mais_lenta[1], 1),
            "porcentagem": round(pct_mais_lenta, 1),
            "descricao": api_mais_lenta[2],
        }

    if eh_lentidao_externa:
        diagnostico_info["origem"] = "api_externa"
        diagnostico_info["titulo"] = "Aviso de Latência em APIs Externas (Rede)"
        pct_externa = (tempo_externo_total / tempo_total_ms * 100.0) if tempo_total_ms > 0 else 0.0
        gargalos.append(
            f"Latência de APIs Externas (Rede): Tempo total de {tempo_total_ms:.1f}ms decorreu de consultas externas à internet ({pct_externa:.0f}% em trânsito/nuvem)."
        )
        if api_mais_lenta:
            pct_lenta = (api_mais_lenta[1] / tempo_total_ms * 100.0) if tempo_total_ms > 0 else 0.0
            gargalos.append(
                f"API que mais demorou: {api_mais_lenta[0]} levou {api_mais_lenta[1]:.1f}ms ({pct_lenta:.0f}% do tempo total — {api_mais_lenta[2]})."
            )
        gargalos.append(
            f"Servidor FastAPI Saudável: Processamento interno concluído em apenas {t_servidor:.1f}ms (sem sobrecarga de CPU ou memória local)."
        )

    elif eh_gargalo_servidor:
        diagnostico_info["origem"] = "servidor"
        diagnostico_info["titulo"] = "Aviso de Gargalo no Servidor"
        gargalos.append(
            f"Gargalo no Servidor: Processamento interno do backend levou {t_servidor:.1f}ms (acima do limiar esperado de 500ms)."
        )
        if api_mais_lenta and api_mais_lenta[1] > 1000:
            gargalos.append(
                f"API que mais demorou: {api_mais_lenta[0]} levou {api_mais_lenta[1]:.1f}ms."
            )

    elif tempo_total_ms > 2500:
        diagnostico_info["origem"] = "misto"
        diagnostico_info["titulo"] = "Aviso de Latência Geral"
        gargalos.append(
            f"Tempo de Resposta Elevado: Requisição levou {tempo_total_ms:.1f}ms (limiar: 2500ms)."
        )
        if api_mais_lenta:
            gargalos.append(
                f"API que mais demorou: {api_mais_lenta[0]} levou {api_mais_lenta[1]:.1f}ms."
            )
        gargalos.append(f"Servidor FastAPI: Processamento local em {t_servidor:.1f}ms.")

    ESTATISTICAS_SISTEMA["gargalos_detectados"] = gargalos
    ESTATISTICAS_SISTEMA["diagnostico_gargalo"] = diagnostico_info

    ESTATISTICAS_SISTEMA["ultima_requisicao"] = {
        "rota": f"{origem} ➔ {destino}",
        "tempo_total_ms": round(tempo_total_ms, 2),
        "etapas_ms": {k: round(v, 2) for k, v in etapas_ms.items()},
        "timestamp": time.strftime("%H:%M:%S"),
        "status": status,
        "gargalos": gargalos,
        "diagnostico_gargalo": diagnostico_info,
        "user_id": user_id or "visitante-demo",
    }


async def registrar_auditoria_background(origem: str, destino: str) -> None:
    """Simula o envio de telemetria e webhook assíncrono em segundo plano."""
    await asyncio.sleep(0.5)
    ESTATISTICAS_SISTEMA["total_roteiros_gerados"] += 1
    logger.info(
        "Auditoria registrada: %s ➔ %s (Telemetria assíncrona despachada)",
        origem,
        destino,
    )


@router.post(
    "/sessao", summary="Sincronizar telemetria e qualidade da conexão da sessão do usuário"
)
async def sincronizar_sessao(payload: SessaoTelemetriaRequest):
    """Atualiza a telemetria em tempo real com métricas da sessão ativa do usuário e diagnóstico de rede."""
    user_id_seguro = sanitizar_user_id(payload.user_id)
    agora = time.time()
    sessoes = ESTATISTICAS_SISTEMA["sessoes_ativas"]

    # 1. Purga defensiva de sessões expiradas (> 2 horas) para evitar vazamento de memória (CWE-400)
    expiradas = [
        uid
        for uid, dados in sessoes.items()
        if agora - dados.get("atualizado_em", 0) > TTL_EXPIRACAO_SESSAO_SEGUNDOS
    ]
    for uid in expiradas:
        sessoes.pop(uid, None)

    # 2. Descarte por teto máximo (política FIFO/LRU) se o volume exceder o limite
    if len(sessoes) >= MAX_SESSOES_ATIVAS_MEMORIA and user_id_seguro not in sessoes:
        mais_antigo = min(sessoes.items(), key=lambda item: item[1].get("atualizado_em", 0))[0]
        sessoes.pop(mais_antigo, None)

    sessoes[user_id_seguro] = {
        "user_id": user_id_seguro,
        "user_nome": payload.user_nome or "Visitante",
        "modo_auth": payload.modo_auth,
        "tempo_inicio": payload.tempo_inicio,
        "tempo_total_sessao_segundos": round(payload.tempo_total_sessao_segundos, 1),
        "tipo_conexao": payload.tipo_conexao or "4g",
        "rtt_ms": payload.rtt_ms or 50,
        "downlink_mbps": payload.downlink_mbps,
        "status_rede": payload.status_rede or "Estável",
        "atualizado_em": agora,
    }
    return {
        "sucesso": True,
        "status": "registrado",
        "dados": sessoes[user_id_seguro],
    }


@router.get("/metricas", summary="Métricas de telemetria e saúde da API")
async def obter_metricas(x_user_id: str | None = Header(default="visitante-demo")):
    uid_ativo = sanitizar_user_id(x_user_id) if x_user_id else "visitante-demo"
    uptime_segundos = round(time.time() - ESTATISTICAS_SISTEMA["tempo_inicio"], 1)
    sessao_usuario = ESTATISTICAS_SISTEMA["sessoes_ativas"].get(uid_ativo)

    # Avaliação de gargalos globais
    gargalos = list(ESTATISTICAS_SISTEMA["gargalos_detectados"])
    if sessao_usuario and (sessao_usuario.get("rtt_ms") or 0) > 350:
        gargalos.append(
            f"Conexão do Usuário: Latência de rede local/provedor alta (RTT {sessao_usuario['rtt_ms']}ms, {sessao_usuario.get('status_rede', 'Rede Lenta')})."
        )

    total_sistema, total_usuario, stats_cache = await asyncio.gather(
        contar_total_roteiros_sistema_async(),
        contar_total_roteiros_usuario_async(uid_ativo),
        CACHE_SISTEMA.estatisticas(),
    )

    ultima_req = ESTATISTICAS_SISTEMA["ultima_requisicao"]
    if ultima_req and ultima_req.get("user_id") and ultima_req.get("user_id") != uid_ativo:
        ultima_req = None

    return {
        "status": "operacional",
        "uptime_segundos": uptime_segundos,
        "total_roteiros_gerados": total_sistema,
        "total_roteiros_sistema": total_sistema,
        "total_roteiros_usuario": total_usuario,
        "provedores": ESTATISTICAS_SISTEMA["provedores_ativos"],
        "tempo_medio_geracao_ms": ESTATISTICAS_SISTEMA["tempo_medio_geracao_ms"],
        "ultima_requisicao": ultima_req,
        "gargalos_detectados": gargalos,
        "diagnostico_gargalo": ESTATISTICAS_SISTEMA.get("diagnostico_gargalo"),
        "possui_gargalo": len(gargalos) > 0,
        "sessao_usuario": sessao_usuario,
        "cache": stats_cache,
        "circuit_breakers": {k: cb.obter_metricas() for k, cb in REGISTRO_CIRCUIT_BREAKERS.items()},
    }


@router.get("/circuit-breakers", summary="Status detalhado de resiliência e Circuit Breakers")
async def obter_circuit_breakers():
    """Retorna o estado e telemetria dos Circuit Breakers de todos os serviços externos."""
    return {
        "status": "operacional",
        "circuit_breakers": {k: cb.obter_metricas() for k, cb in REGISTRO_CIRCUIT_BREAKERS.items()},
    }


@router.post(
    "/webhook-teste",
    summary="Disparar webhook manual de teste (Exige X-API-Key)",
    dependencies=[Depends(verificar_api_key)],
)
async def testar_webhook(background_tasks: BackgroundTasks):
    background_tasks.add_task(registrar_auditoria_background, "Teresina", "Parnaíba")
    return {
        "sucesso": True,
        "mensagem": "Webhook de teste agendado via BackgroundTasks.",
    }


@router.get(
    "/metrics",
    response_class=PlainTextResponse,
    summary="Exportador de métricas formato OpenMetrics / Prometheus",
)
async def exportar_metricas_prometheus():
    """Expõe contadores HTTP, latências, cache e circuit breakers para scraping pelo Prometheus."""
    return PlainTextResponse(
        content=gerar_metricas_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
