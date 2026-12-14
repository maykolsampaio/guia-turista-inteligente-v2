"""Roteador de Planejamento de Viagens com Orquestração Assíncrona Concorrente (asyncio.gather)."""

import asyncio
import json
import logging
import re
import time
import unicodedata
import uuid
from datetime import datetime

import httpx
from app.core.catalogo import gerar_fallback_destino, obter_dados_destino_curado
from app.core.dependencies import obter_http_client, obter_usuario_ativo
from app.routers.telemetria import registrar_telemetria_viagem
from app.schemas.roteiros import (
    AltimetriaInfo,
    ClimaInfo,
    CompartilharRequest,
    CompartilharResponse,
    Coordenadas,
    CustosRequest,
    CustosResponse,
    ExportarGPXRequest,
    GuiaStreamRequest,
    MapaRotaRequest,
    MapaRotaResponse,
    PercursoInfo,
    PlanoAbastecimento,
    PostoInfo,
    RoteiroRequest,
    RoteiroResponse,
    VisitasUpdateRequest,
)
from app.services.altimetria_service import (
    analisar_perfil_altimetrico,
    consultar_elevacao_coordenadas,
)
from app.services.clima_service import buscar_coordenadas_async, obter_clima_async
from app.services.custos_service import calcular_estimativa_custos
from app.services.gemini_service import (
    gerar_guia_ia_async,
    gerar_guia_ia_stream_async,
)
from app.services.gpx_service import gerar_xml_gpx
from app.services.postos_service import sugerir_abastecimento_por_autonomia
from app.services.rota_service import calcular_rota_osrm_async
from app.services.storage_service import (
    atualizar_visitas_roteiro_async,
    carregar_viagens_usuario_async,
    excluir_viagem_usuario_async,
    salvar_nova_viagem,
)
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)


def _slug_arquivo(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-zA-Z0-9]+", "_", sem_acento).strip("_").lower() or "viagem"


# Bloqueio de múltiplos cliques concorrentes (Idempotência defensiva)
REQUISICOES_ATIVAS: set[str] = set()
lock_requisicoes = asyncio.Lock()

router = APIRouter(prefix="/api/v1/roteiros", tags=["Roteiros Inteligentes"])

# Compatibilidade retroativa interna com módulo isolado app.core.catalogo (SRP)
_obter_dados_destino_curado = obter_dados_destino_curado


async def despachar_compartilhamento_background(
    roteiro_id: str, canal: str, destinatario: str
) -> None:
    """Simula o despacho assíncrono do roteiro formatado em segundo plano."""
    await asyncio.sleep(0.4)
    logger.info(
        "Roteiro %s despachado com sucesso via %s para '%s' (BackgroundTask)",
        roteiro_id,
        canal,
        destinatario,
    )


@router.post(
    "/planejar",
    response_model=RoteiroResponse,
    status_code=status.HTTP_200_OK,
    summary="Planejar roteiro com concorrência real (asyncio.gather)",
    description="Dispara consultas simultâneas de geocodificação, clima, roteamento e IA, reduzindo a latência total para ~800ms.",
)
async def planejar_roteiro(
    payload: RoteiroRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    x_user_id: str | None = Header(default="visitante-demo"),
    client: httpx.AsyncClient = Depends(obter_http_client),
):
    t_inicio = time.perf_counter()
    user_id_ativo = x_user_id or "visitante-demo"
    chave_requisicao = f"{user_id_ativo}:{payload.origem_cidade}_{payload.origem_uf}->{payload.destino_cidade}_{payload.destino_uf}".lower().strip()

    # 1. Bloqueio de múltiplos cliques concorrentes (Idempotência defensiva)
    async with lock_requisicoes:
        if chave_requisicao in REQUISICOES_ATIVAS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Já existe uma requisição em andamento para este mesmo roteiro. Aguarde a conclusão da consulta ativa.",
            )
        REQUISICOES_ATIVAS.add(chave_requisicao)

    try:
        if await request.is_disconnected():
            raise HTTPException(status_code=499, detail="Requisição cancelada pelo cliente.")

        t0_geo = time.perf_counter()
        # 2. Geocodificação paralela de Origem e Destino com pool HTTP compartilhado
        (lat_o, lon_o, nome_o), (lat_d, lon_d, nome_d) = await asyncio.gather(
            buscar_coordenadas_async(client, payload.origem_cidade, payload.origem_uf),
            buscar_coordenadas_async(client, payload.destino_cidade, payload.destino_uf),
        )
        t_geo = (time.perf_counter() - t0_geo) * 1000

        # Detecção de cancelamento: se o cliente desconectou durante a geocodificação
        if await request.is_disconnected():
            raise HTTPException(status_code=499, detail="Requisição cancelada pelo cliente.")

        # Identifica descrição narrativa, atrativos e gastronomia curada do destino
        curado = _obter_dados_destino_curado(payload.destino_cidade)
        if curado is not None:
            descricao_destino, atrativos, gastronomia = curado
        else:
            descricao_destino, atrativos, gastronomia = gerar_fallback_destino(
                payload.destino_cidade
            )

        async def _executar_cronometrado(coro):
            t0_item = time.perf_counter()
            res = await coro
            return res, (time.perf_counter() - t0_item) * 1000

        t0_serv = time.perf_counter()
        # 3. Orquestração concorrente de Clima e Rota rodoviária OSRM
        (dados_clima, t_clima), (dados_percurso, t_rota) = await asyncio.gather(
            _executar_cronometrado(obter_clima_async(client, lat_d, lon_d)),
            _executar_cronometrado(
                calcular_rota_osrm_async(
                    client,
                    lat_o,
                    lon_o,
                    lat_d,
                    lon_d,
                    preferencia_rota=payload.preferencia_rota,
                )
            ),
        )

        # 4. Síntese com IA Generativa alimentada pelo clima real, dias e perfil
        t0_ia = time.perf_counter()
        guia_texto, diag_ia = await gerar_guia_ia_async(
            destino=nome_d,
            dias_estadia=payload.dias_estadia,
            estilo_viagem=payload.estilo_viagem,
            clima_info=dados_clima,
            atrativos=atrativos,
            gastronomia=gastronomia,
        )
        t_ia = (time.perf_counter() - t0_ia) * 1000
        t_serv = (time.perf_counter() - t0_serv) * 1000

        # Detecção de cancelamento: se o cliente desconectou durante a execução dos serviços
        if await request.is_disconnected():
            raise HTTPException(status_code=499, detail="Requisição cancelada pelo cliente.")

        roteiro_id = str(uuid.uuid4())[:8]
        agora_iso = datetime.now().isoformat()

        coords_origem = Coordenadas(latitude=lat_o, longitude=lon_o, nome_formatado=nome_o)
        coords_destino = Coordenadas(latitude=lat_d, longitude=lon_d, nome_formatado=nome_d)

        clima_info = ClimaInfo(**dados_clima)
        percurso_info = PercursoInfo(**dados_percurso)

        diagnostico = {
            "geocoding_origem": "sucesso"
            if (lat_o, lon_o) != (0.0, 0.0)
            else "coordenadas_zeradas",
            "geocoding_destino": "sucesso"
            if (lat_d, lon_d) != (0.0, 0.0)
            else "coordenadas_zeradas",
            "clima": dados_clima.get("status", "sucesso"),
            "roteamento": dados_percurso.get("status", "sucesso"),
            "inteligencia_artificial": diag_ia,
        }

        resposta = RoteiroResponse(
            id=roteiro_id,
            criado_em=agora_iso,
            origem=nome_o,
            destino=nome_d,
            origem_coords=coords_origem,
            destino_coords=coords_destino,
            clima=clima_info,
            percurso=percurso_info,
            descricao_destino=descricao_destino,
            atrativos_recomendados=atrativos,
            atrativos_visitados=[],
            gastronomia_recomendada=gastronomia,
            gastronomia_visitada=[],
            dias_estadia=payload.dias_estadia,
            estilo_viagem=payload.estilo_viagem,
            guia_turistico=guia_texto,
            diagnostico=diagnostico,
        )

        tempo_total_ms = (time.perf_counter() - t_inicio) * 1000
        tempo_servidor_ms = max(0.0, tempo_total_ms - (t_geo + t_serv))

        # Registra métricas detalhadas na telemetria do servidor
        registrar_telemetria_viagem(
            origem=nome_o,
            destino=nome_d,
            tempo_total_ms=tempo_total_ms,
            etapas_ms={
                "geocodificacao_ms": t_geo,
                "servicos_concorrentes_ms": t_serv,
                "clima_ms": t_clima,
                "roteamento_ms": t_rota,
                "ia_gemini_ms": t_ia,
                "servidor_processamento_ms": tempo_servidor_ms,
            },
            status="sucesso",
            user_id=user_id_ativo,
        )

        # Agendamento assíncrono em segundo plano para persistência (apenas se conexão ativa)
        if not await request.is_disconnected():
            background_tasks.add_task(
                salvar_nova_viagem, user_id=user_id_ativo, roteiro=resposta.model_dump()
            )

        return resposta
    finally:
        async with lock_requisicoes:
            REQUISICOES_ATIVAS.discard(chave_requisicao)


@router.post(
    "/stream-guia",
    summary="Geração de Guia por IA em Streaming (Server-Sent Events)",
    description="Transmite fragmentos do guia gerado progressivamente via SSE (text/event-stream) com suporte a clima e multi-dias.",
)
async def stream_guia_ia(payload: GuiaStreamRequest, request: Request):
    """Endpoint de Server-Sent Events (SSE) para transmissão em tempo real do guia."""

    async def evento_generator():
        clima_dict = {
            "temperatura": payload.temperatura,
            "condicao": payload.condicao_clima,
            "vento": payload.vento,
            "sensacao": payload.sensacao,
        }
        try:
            async for chunk in gerar_guia_ia_stream_async(
                destino=payload.destino,
                dias_estadia=payload.dias_estadia,
                estilo_viagem=payload.estilo_viagem,
                clima_info=clima_dict,
                atrativos=payload.atrativos,
                gastronomia=payload.gastronomia,
            ):
                if await request.is_disconnected():
                    break
                payload_sse = json.dumps({"chunk": chunk, "done": False}, ensure_ascii=False)
                yield f"data: {payload_sse}\n\n"

            # Evento finalizador do streaming
            yield f"data: {json.dumps({'chunk': '', 'done': True})}\n\n"
        except Exception as exc:
            erro_sse = json.dumps({"chunk": f"\n\n[Erro no streaming: {exc}]", "done": True})
            yield f"data: {erro_sse}\n\n"

    return StreamingResponse(
        evento_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.patch(
    "/{roteiro_id}/visitas",
    response_model=RoteiroResponse,
    summary="Atualizar atrativos e estabelecimentos gastronômicos visitados",
    description="Persiste na base de dados JSON do usuário as marcações de locais visitados.",
)
async def atualizar_visitas(
    roteiro_id: str,
    payload: VisitasUpdateRequest,
    user_id: str = Depends(obter_usuario_ativo),
):
    roteiro_atualizado = await atualizar_visitas_roteiro_async(
        user_id=user_id,
        roteiro_id=roteiro_id,
        atrativos_visitados=payload.atrativos_visitados,
        gastronomia_visitada=payload.gastronomia_visitada,
    )

    if not roteiro_atualizado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Roteiro '{roteiro_id}' não encontrado para o usuário atual.",
        )

    return RoteiroResponse(**roteiro_atualizado)


@router.get(
    "/minhas-viagens",
    response_model=list[RoteiroResponse],
    summary="Listar roteiros do usuário autenticado",
)
async def listar_minhas_viagens(
    user_id: str = Depends(obter_usuario_ativo),
):
    viagens = await carregar_viagens_usuario_async(user_id=user_id)
    return [RoteiroResponse(**v) for v in viagens]


@router.delete(
    "/{roteiro_id}",
    summary="Excluir roteiro do usuário",
    description="Remove uma viagem específica do histórico persistido do usuário autenticado ou visitante.",
)
async def deletar_roteiro(
    roteiro_id: str,
    user_id: str = Depends(obter_usuario_ativo),
):
    sucesso = await excluir_viagem_usuario_async(user_id=user_id, roteiro_id=roteiro_id)
    if not sucesso:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Roteiro '{roteiro_id}' não encontrado para o usuário atual.",
        )
    return {
        "sucesso": True,
        "mensagem": f"Viagem '{roteiro_id}' excluída com sucesso.",
        "roteiro_id": roteiro_id,
    }


@router.post(
    "/custos",
    response_model=CustosResponse,
    status_code=status.HTTP_200_OK,
    summary="Calculadora inteligente de custos de viagem considerando Altimetria e Relevo",
)
async def calcular_custos_viagem(payload: CustosRequest):
    resultado = calcular_estimativa_custos(
        distancia_km=payload.distancia_km,
        tipo_veiculo=payload.tipo_veiculo,
        tipo_combustivel=payload.tipo_combustivel,
        consumo_km_l=payload.consumo_km_l,
        capacidade_tanque_l=payload.capacidade_tanque_l,
        preco_litro=payload.preco_litro,
        consumo_km_kwh=payload.consumo_km_kwh,
        capacidade_bateria_kwh=payload.capacidade_bateria_kwh,
        preco_kwh=payload.preco_kwh,
        origem_uf=payload.origem_uf,
        destino_uf=payload.destino_uf,
        num_passageiros=payload.num_passageiros,
        cidade_origem=payload.cidade_origem,
        cidade_destino=payload.cidade_destino,
        pontos_altimetria=payload.pontos_altimetria,
        altitude_origem_m=payload.altitude_origem_m,
        altitude_destino_m=payload.altitude_destino_m,
        ganho_elevacao_m=payload.ganho_elevacao_m,
        perda_elevacao_m=payload.perda_elevacao_m,
        perfil_relevo=payload.perfil_relevo,
        impacto_consumo_pct=payload.impacto_consumo_pct,
        desnivel_m=payload.desnivel_m,
        descricao_relevo=payload.descricao_relevo,
    )
    return CustosResponse(**resultado)


@router.post(
    "/mapa-rota",
    response_model=MapaRotaResponse,
    status_code=status.HTTP_200_OK,
    summary="Mapa de rota com altimetria, relevo, postos de combustível ou carregadores elétricos",
    description=(
        "Retorna a geometria completa da rota (polyline decodificada) entre duas cidades, "
        "análise de perfil altimétrico (desnível, subidas e descidas de serra) e os postos "
        "ao longo do trajeto, com estimativa de custos ajustada ao relevo da rodovia."
    ),
)
async def obter_mapa_rota(
    payload: MapaRotaRequest,
    request: Request,
    client: httpx.AsyncClient = Depends(obter_http_client),
):
    chave_requisicao = f"mapa:{payload.origem_cidade}_{payload.origem_uf}->{payload.destino_cidade}_{payload.destino_uf}:{payload.tipo_veiculo}".lower().strip()
    async with lock_requisicoes:
        if chave_requisicao in REQUISICOES_ATIVAS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Já existe uma consulta de rota em andamento para este trajeto. Aguarde a conclusão da requisição ativa.",
            )
        REQUISICOES_ATIVAS.add(chave_requisicao)

    try:
        if await request.is_disconnected():
            raise HTTPException(
                status_code=499,
                detail="Requisição de mapa cancelada pelo cliente.",
            )

        # 1. Geocodificação paralela com pool HTTP compartilhado
        (lat_o, lon_o, nome_o), (lat_d, lon_d, nome_d) = await asyncio.gather(
            buscar_coordenadas_async(client, payload.origem_cidade, payload.origem_uf),
            buscar_coordenadas_async(client, payload.destino_cidade, payload.destino_uf),
        )

        if await request.is_disconnected():
            raise HTTPException(
                status_code=499,
                detail="Requisição de mapa cancelada pelo cliente.",
            )

        if (lat_o, lon_o) == (0.0, 0.0) or (lat_d, lon_d) == (0.0, 0.0):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Não foi possível geocodificar uma ou ambas as cidades informadas.",
            )

        # 2. Calcula a rota com geometria completa
        dados_rota = await calcular_rota_osrm_async(
            client,
            lat_o,
            lon_o,
            lat_d,
            lon_d,
            tipo_veiculo=payload.tipo_veiculo,
            preferencia_rota=payload.preferencia_rota,
        )

        if await request.is_disconnected():
            raise HTTPException(
                status_code=499,
                detail="Requisição de mapa cancelada pelo cliente.",
            )

        if dados_rota["status"] not in ("sucesso",):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Não foi possível calcular a rota entre as cidades informadas via OSRM.",
            )

        # 3. Consulta altimetria da rota selecionada e rotas alternativas concorrentemente
        coordenadas_rota = [(lat, lon) for lat, lon in dados_rota.get("geometria", [])]
        if not coordenadas_rota:
            coordenadas_rota = [(lat_o, lon_o), (lat_d, lon_d)]

        rotas_alt_lista = dados_rota.get("rotas_alternativas", [])
        tarefas_altimetria = [consultar_elevacao_coordenadas(client, coordenadas_rota)]
        indices_consultar: list[int] = []

        for idx, alt_opt in enumerate(rotas_alt_lista):
            if not alt_opt.get("selecionada") and alt_opt.get("geometria"):
                coords_alt = [(lat, lon) for lat, lon in alt_opt["geometria"]]
                if coords_alt:
                    tarefas_altimetria.append(consultar_elevacao_coordenadas(client, coords_alt))
                    indices_consultar.append(idx)

        resultados_alt = await asyncio.gather(*tarefas_altimetria)
        altitudes_rota = resultados_alt[0]

        if await request.is_disconnected():
            raise HTTPException(
                status_code=499,
                detail="Requisição de mapa cancelada pelo cliente.",
            )

        # 4. Análise do Perfil Topográfico e Altimetria da rota selecionada
        dados_altimetria = analisar_perfil_altimetrico(
            altitudes=altitudes_rota,
            distancia_km=dados_rota["distancia_km"],
            cidade_origem=payload.origem_cidade,
            cidade_destino=payload.destino_cidade,
        )

        # Enriquecimento altimétrico de cada opção em rotas_alternativas
        for idx, alt_opt in enumerate(rotas_alt_lista):
            if alt_opt.get("selecionada"):
                alt_opt["ganho_elevacao_m"] = dados_altimetria["ganho_elevacao_m"]
                alt_opt["desnivel_m"] = dados_altimetria["desnivel_m"]
                alt_opt["impacto_consumo_pct"] = dados_altimetria["impacto_consumo_pct"]
                alt_opt["perfil_relevo"] = dados_altimetria["perfil_relevo"]
            elif idx in indices_consultar:
                res_idx = 1 + indices_consultar.index(idx)
                altitudes_sec = resultados_alt[res_idx]
                dist_sec = alt_opt.get("distancia_km", dados_rota["distancia_km"])
                sec_alt_info = analisar_perfil_altimetrico(
                    altitudes=altitudes_sec,
                    distancia_km=dist_sec,
                    cidade_origem=payload.origem_cidade,
                    cidade_destino=payload.destino_cidade,
                )
                alt_opt["ganho_elevacao_m"] = sec_alt_info["ganho_elevacao_m"]
                alt_opt["desnivel_m"] = sec_alt_info["desnivel_m"]
                alt_opt["impacto_consumo_pct"] = sec_alt_info["impacto_consumo_pct"]
                alt_opt["perfil_relevo"] = sec_alt_info["perfil_relevo"]

            # Remove a chave pesada "geometria" das opções secundárias para manter payload leve
            alt_opt.pop("geometria", None)

        # 5. Cálculo dos Custos Consolidado com Altimetria e Autonomia
        custos_calculados = calcular_estimativa_custos(
            distancia_km=dados_rota["distancia_km"],
            tipo_veiculo=payload.tipo_veiculo,
            origem_uf=payload.origem_uf,
            destino_uf=payload.destino_uf,
            cidade_origem=payload.origem_cidade,
            cidade_destino=payload.destino_cidade,
            num_passageiros=payload.num_passageiros,
            consumo_km_l=payload.consumo_km_l,
            capacidade_tanque_l=payload.capacidade_tanque_l,
            preco_litro=payload.preco_unitario if payload.tipo_veiculo == "combustao" else None,
            consumo_km_kwh=payload.consumo_km_kwh,
            capacidade_bateria_kwh=payload.capacidade_bateria_kwh,
            preco_kwh=payload.preco_unitario if payload.tipo_veiculo == "eletrico" else None,
            pontos_altimetria=altitudes_rota,
            altitude_origem_m=dados_altimetria["altitude_origem_m"],
            altitude_destino_m=dados_altimetria["altitude_destino_m"],
            ganho_elevacao_m=dados_altimetria["ganho_elevacao_m"],
            perda_elevacao_m=dados_altimetria["perda_elevacao_m"],
            perfil_relevo=dados_altimetria["perfil_relevo"],
            impacto_consumo_pct=dados_altimetria["impacto_consumo_pct"],
        )

        # 6. Sugestão Inteligente de Onde Abastecer Conforme a Autonomia Estimada
        capacidade_ref = (
            payload.capacidade_bateria_kwh
            if payload.tipo_veiculo == "eletrico"
            else (payload.capacidade_tanque_l or 50.0)
        )
        preco_ref = payload.preco_unitario or (0.90 if payload.tipo_veiculo == "eletrico" else 5.90)

        plano_abastecimento_dados = await sugerir_abastecimento_por_autonomia(
            client=client,
            coordenadas_rota=coordenadas_rota,
            distancia_km=dados_rota["distancia_km"],
            autonomia_estimada_km=custos_calculados["autonomia_estimada_km"],
            tipo_veiculo=payload.tipo_veiculo,
            capacidade_tanque_ou_bateria=capacidade_ref,
            preco_unitario=preco_ref,
            origem_nome=nome_o,
            destino_nome=nome_d,
            origem_uf=payload.origem_uf,
            destino_uf=payload.destino_uf,
        )

        postos = [
            PostoInfo(
                id=p["ordem"],
                tipo=p["tipo"],
                nome=f"🛑 Parada {p['ordem']}: {p['nome']}",
                lat=p["lat"],
                lon=p["lon"],
                endereco=p["endereco"],
                brand=p["brand"],
                combustiveis=p["combustiveis"],
                tomadas=p["tomadas"],
                tensao=p["tensao"],
                rede=p["rede"],
                ordem_parada=p["ordem"],
                km_rota=p["km_rota"],
                distancia_acumulada_str=p["distancia_acumulada_str"],
                nivel_estimado_pct=p["nivel_estimado_chegada_pct"],
                quantidade_sugerida=p["quantidade_sugerida"],
                unidade_energia=p["unidade_energia"],
                tempo_parada_min=p["tempo_estimado_parada_min"],
                custo_parada=p["custo_estimado_parada"],
                motivo=p["motivo_sugestao"],
            )
            for p in plano_abastecimento_dados["paradas"]
        ]

        plano_modelo = PlanoAbastecimento(**plano_abastecimento_dados)

        return MapaRotaResponse(
            origem=nome_o,
            destino=nome_d,
            lat_origem=lat_o,
            lon_origem=lon_o,
            lat_destino=lat_d,
            lon_destino=lon_d,
            distancia=dados_rota["distancia"],
            distancia_km=dados_rota["distancia_km"],
            duracao=dados_rota["duracao"],
            geometria=dados_rota["geometria"],
            postos=postos,
            total_postos=len(postos),
            tipo_veiculo=payload.tipo_veiculo,
            preferencia_rota=dados_rota.get("preferencia_rota", payload.preferencia_rota),
            criterio_aplicado=dados_rota.get("criterio_aplicado", payload.preferencia_rota),
            total_rotas_encontradas=dados_rota.get("total_rotas_encontradas", 1),
            rotas_alternativas=dados_rota.get("rotas_alternativas", []),
            resumo_comparativo=dados_rota.get("resumo_comparativo", ""),
            rota_ecologica_disponivel=dados_rota.get("rota_ecologica_disponivel", False),
            altimetria=AltimetriaInfo(**dados_altimetria),
            custos_estimados=CustosResponse(**custos_calculados),
            plano_abastecimento=plano_modelo,
            status="sucesso",
        )
    finally:
        async with lock_requisicoes:
            REQUISICOES_ATIVAS.discard(chave_requisicao)


@router.post(
    "/{roteiro_id}/compartilhar",
    response_model=CompartilharResponse,
    status_code=status.HTTP_200_OK,
    summary="Compartilhar ou exportar roteiro assincronamente via BackgroundTasks",
)
async def compartilhar_roteiro(
    roteiro_id: str,
    payload: CompartilharRequest,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(obter_usuario_ativo),
):
    viagens = await carregar_viagens_usuario_async(user_id=user_id)
    viagem_encontrada = next((v for v in viagens if v.get("id") == roteiro_id), None)

    if not viagem_encontrada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Roteiro com ID '{roteiro_id}' não localizado no histórico.",
        )

    background_tasks.add_task(
        despachar_compartilhamento_background,
        roteiro_id=roteiro_id,
        canal=payload.canal,
        destinatario=payload.destinatario or "contato@guiadoturista.com.br",
    )

    return CompartilharResponse(
        sucesso=True,
        mensagem=f"Roteiro '{roteiro_id}' agendado para envio via {payload.canal} com sucesso!",
        roteiro_id=roteiro_id,
    )


@router.post(
    "/exportar/gpx",
    summary="Exportar Rota no Formato GPX para Navegadores GPS",
    description="Gera e disponibiliza para download um arquivo GPX 1.1 com waypoints e trackpoints com elevação.",
)
async def exportar_rota_gpx(payload: ExportarGPXRequest):
    """Gera um arquivo GPX padronizado para aparelhos GPS e aplicativos de trilha/navegação."""
    xml_conteudo = gerar_xml_gpx(
        origem=payload.origem,
        destino=payload.destino,
        geometria=payload.geometria,
        paradas=payload.paradas,
        altitudes=payload.altitudes,
        distancia_km=payload.distancia_km,
    )
    nome_arquivo = (
        f"roteiro_{_slug_arquivo(payload.origem)}_para_{_slug_arquivo(payload.destino)}.gpx"
    )
    return Response(
        content=xml_conteudo,
        media_type="application/gpx+xml",
        headers={
            "Content-Disposition": f'attachment; filename="{nome_arquivo}"',
            "Cache-Control": "no-cache",
        },
    )


@router.get(
    "/{roteiro_id}/gpx",
    summary="Download de Rota Salva em GPX pelo ID",
    description="Recupera o roteiro pelo ID no histórico do usuário ativo e exporta o arquivo GPX correspondente.",
)
async def baixar_gpx_roteiro_salvo(
    roteiro_id: str,
    user_id: str = Depends(obter_usuario_ativo),
):
    """Permite download direto do arquivo GPX de um roteiro previamente salvo no histórico."""
    viagens = await carregar_viagens_usuario_async(user_id=user_id)
    viagem = next((v for v in viagens if v.get("id") == roteiro_id), None)
    if not viagem:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Roteiro com ID '{roteiro_id}' não localizado no histórico.",
        )

    geometria = viagem.get("percurso", {}).get("geometria") or []
    origem = viagem.get("origem", "Origem")
    destino = viagem.get("destino", "Destino")
    distancia_km = viagem.get("percurso", {}).get("distancia_km")

    xml_conteudo = gerar_xml_gpx(
        origem=origem,
        destino=destino,
        geometria=geometria,
        distancia_km=distancia_km,
    )
    nome_arquivo = f"roteiro_{_slug_arquivo(origem)}_para_{_slug_arquivo(destino)}.gpx"
    return Response(
        content=xml_conteudo,
        media_type="application/gpx+xml",
        headers={
            "Content-Disposition": f'attachment; filename="{nome_arquivo}"',
            "Cache-Control": "no-cache",
        },
    )
