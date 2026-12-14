"""
rota_service.py
================
Serviço multi-provedor de roteamento rodoviário.

Provedores suportados:
  1. OSRM (Open Source Routing Machine) — gratuito, sem chave de API.
     URL: https://router.project-osrm.org
  2. Google Maps Routes API v2 — requer GOOGLE_MAPS_API_KEY.
     Retorna: rota ecológica (menor emissão de CO₂), consumo de combustível
     estimado (kWh ou mL) e comparação entre rotas Mais Rápida vs Ecológica.

Estratégia de fallback:
  - Se GOOGLE_MAPS_API_KEY estiver configurada → tenta Google Maps primeiro.
  - Se Google falhar ou chave ausente → usa OSRM como fallback garantido.
  - O cliente sempre recebe a mesma interface de resposta independente do provedor.
"""

from __future__ import annotations

import logging
import math
import re
from typing import Any, Literal, TypedDict

import httpx
from app.core.cache import SEMAFORO_ROTA, cached_async
from app.core.circuit_breaker import CIRCUIT_BREAKER_OSRM
from app.core.config import GOOGLE_MAPS_API_KEY

logger = logging.getLogger(__name__)

# ─── URLs dos provedores ───────────────────────────────────────────────────────
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
GOOGLE_ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"

# ─── Constantes de cálculo de emissões ────────────────────────────────────────
# Emissão média de CO₂ por litro de gasolina (IPCC / CBIC)
CO2_POR_LITRO_GASOLINA_KG = 2.31
# Fator de conversão mL → L
ML_TO_L = 1_000.0

# ─── Reconhecimento de Rodovias Brasileiras (Federais vs Estaduais) ───────────
REGEX_RODOVIA_FEDERAL = re.compile(r"\bBR[-–— ]?\d{3}\b", re.IGNORECASE)
REGEX_RODOVIA_ESTADUAL = re.compile(
    r"\b(?:AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)[-–— ]?\d{2,3}\b",
    re.IGNORECASE,
)
NOMES_FEDERAIS_CONHECIDOS = (
    "dutra",
    "bittencourt",
    "fernão dias",
    "transamazônica",
    "belém-brasília",
    "rio-santos",
    "transbrasiliana",
)
NOMES_ESTADUAIS_CONHECIDOS = (
    "imigrantes",
    "bandeirantes",
    "anhanguera",
    "ayrton senna",
    "carvalho pinto",
    "castelo branco",
    "tamoios",
    "dom pedro",
    "rodoanel",
)


# ─── Estrutura Tipada de Rota Processada ───────────────────────────────────────
class RotaProcessada(TypedDict):
    indice: int
    raw: dict[str, Any]
    distancia_km: float
    duracao_segundos: int
    duracao_fmt: str
    analise_estradas: dict[str, Any]
    km_federal: float
    km_estadual: float
    pct_federal: float
    pct_estadual: float


def _analisar_estradas_rota(rota: dict[str, Any]) -> dict[str, Any]:
    """
    Analisa os passos e vias de uma rota (OSRM ou Google Routes) para quantificar
    o uso de rodovias federais (BRs) versus rodovias estaduais e vias locais.
    """
    dist_fed_m = 0.0
    dist_est_m = 0.0
    dist_local_m = 0.0
    dist_total_m = float(rota.get("distance", 0) or rota.get("distanceMeters", 0) or 0.0)

    nomes_federais: set[str] = set()
    nomes_estaduais: set[str] = set()

    for leg in rota.get("legs", []):
        for step in leg.get("steps", []):
            d_m = float(step.get("distance", 0) or step.get("distanceMeters", 0) or 0.0)
            ref = str(step.get("ref") or "").strip()
            nav_instr = step.get("navigationInstruction") or {}
            name = str(step.get("name") or nav_instr.get("instructions") or "").strip()
            texto = f"{ref} {name}".lower()

            m_fed = REGEX_RODOVIA_FEDERAL.findall(f"{ref} {name}")
            m_est = REGEX_RODOVIA_ESTADUAL.findall(f"{ref} {name}")

            if m_fed:
                dist_fed_m += d_m
                for cod in m_fed:
                    nomes_federais.add(re.sub(r"\s+", "-", cod).upper())
            elif m_est:
                dist_est_m += d_m
                for cod in m_est:
                    nomes_estaduais.add(re.sub(r"\s+", "-", cod).upper())
            elif any(nf in texto for nf in NOMES_FEDERAIS_CONHECIDOS):
                dist_fed_m += d_m
                nomes_federais.add(name or "Rodovia Federal")
            elif any(ne in texto for ne in NOMES_ESTADUAIS_CONHECIDOS):
                dist_est_m += d_m
                nomes_estaduais.add(name or "Rodovia Estadual")
            else:
                dist_local_m += d_m

    dist_soma_m = dist_fed_m + dist_est_m + dist_local_m
    if dist_total_m <= 0.0 and dist_soma_m > 0.0:
        dist_total_m = dist_soma_m

    km_total = round(dist_total_m / 1000.0, 1)
    km_fed = round(dist_fed_m / 1000.0, 1)
    km_est = round(dist_est_m / 1000.0, 1)
    km_local = round(dist_local_m / 1000.0, 1)

    pct_fed = round((dist_fed_m / dist_total_m * 100.0), 1) if dist_total_m > 0 else 0.0
    pct_est = round((dist_est_m / dist_total_m * 100.0), 1) if dist_total_m > 0 else 0.0

    return {
        "km_total": km_total,
        "km_federal": km_fed,
        "km_estadual": km_est,
        "km_local": km_local,
        "pct_federal": pct_fed,
        "pct_estadual": pct_est,
        "principais_federais": sorted(nomes_federais)[:3],
        "principais_estaduais": sorted(nomes_estaduais)[:3],
    }


# ══════════════════════════════════════════════════════════════════════════════
# Utilitário: Decodificador de Polyline Google Encoded (precisão 5 ou 6 dígitos)
# ══════════════════════════════════════════════════════════════════════════════


def _decode_polyline(encoded: str, precision: int = 5) -> list[tuple[float, float]]:
    """
    Decodifica uma polyline comprimida no formato Google Encoded Polyline Algorithm.
    Suporta precisão 5 (OSRM padrão) e precisão 6 (Google Routes API).

    Returns:
        Lista de (lat, lon).
    """
    if not encoded or not isinstance(encoded, str):
        return []

    coords: list[tuple[float, float]] = []
    index = 0
    lat = 0
    lng = 0
    divisor = 10**precision
    tam = len(encoded)

    try:
        while index < tam:
            result, shift = 0, 0
            while index < tam:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            lat += ~(result >> 1) if (result & 1) else (result >> 1)

            if index >= tam:
                break

            result, shift = 0, 0
            while index < tam:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            lng += ~(result >> 1) if (result & 1) else (result >> 1)

            coords.append((lat / divisor, lng / divisor))
    except Exception as exc:
        logger.warning("Falha ao decodificar polyline: %s", exc)

    return coords


# ══════════════════════════════════════════════════════════════════════════════
# Modelo de resposta padrão (comum a todos os provedores)
# ══════════════════════════════════════════════════════════════════════════════


def _parse_duracao_google(dur_val: Any) -> int:
    """Extrai duração em segundos de respostas da Google Routes API v2 (ex: '3600s', '1850.5s' ou int)."""
    if not dur_val:
        return 0
    if isinstance(dur_val, (int, float)):
        return max(int(dur_val), 0)
    try:
        limpo = str(dur_val).rstrip("s").strip()
        return max(int(float(limpo)), 0)
    except (ValueError, TypeError):
        return 0


def _formatar_duracao(dur_seg: int) -> str:
    """Formata duração em segundos para representação amigável (ex: '2h 15min' ou '45 min')."""
    horas, mins = divmod(dur_seg, 3600)
    mins = mins // 60
    return f"{horas}h {mins}min" if horas > 0 else f"{mins} min"


def _resposta_erro(motivo: str, preferencia_rota: str = "mais_rapida") -> dict[str, Any]:
    return {
        "provedor": "erro",
        "distancia": "Indisponível",
        "distancia_km": 0.0,
        "duracao": "Indisponível",
        "duracao_segundos": 0,
        "passos": [],
        "geometria": [],
        # Eco & Preferência
        "rota_ecologica_disponivel": False,
        "consumo_combustivel_ml": None,
        "consumo_combustivel_l": None,
        "co2_estimado_kg": None,
        "economia_eco_vs_rapida": None,
        "preferencia_rota": preferencia_rota,
        "criterio_aplicado": preferencia_rota,
        "total_rotas_encontradas": 0,
        "rotas_alternativas": [],
        "resumo_comparativo": "",
        "status": motivo,
    }


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcula a distância do grande círculo (Haversine) em quilômetros."""
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def _gerar_rota_fallback_geodesica(
    lat_o: float,
    lon_o: float,
    lat_d: float,
    lon_d: float,
    preferencia_rota: str = "mais_rapida",
) -> dict[str, Any]:
    """
    Gera rota aproximada defensiva por interpolação geodésica caso os provedores
    externos (OSRM / Google Routes) apresentem instabilidade, rate-limit ou timeout.
    Aplica fator de tortuosidade rodoviária média brasileira (1.22) e velocidade de 75 km/h.
    """
    dist_direta = _haversine_km(lat_o, lon_o, lat_d, lon_d)
    dist_km = max(round(dist_direta * 1.22, 1), 1.0)
    dur_seg = int((dist_km / 75.0) * 3600)
    dur_fmt = _formatar_duracao(dur_seg)

    # Interpolação de 15 waypoints para permitir renderização fluida no mapa Leaflet
    num_pontos = 15
    geometria: list[list[float]] = []
    for i in range(num_pontos):
        t = i / (num_pontos - 1)
        lat_interp = round(lat_o + t * (lat_d - lat_o), 6)
        lon_interp = round(lon_o + t * (lon_d - lon_o), 6)
        geometria.append([lat_interp, lon_interp])

    passos = [
        "Inicie a viagem pela rodovia conectora",
        f"Siga pelo corredor rodoviário em direção ao destino ({dist_km} km)",
        "Você chegou ao destino!",
    ]

    tipo_unica = (
        preferencia_rota
        if preferencia_rota in ("mais_rapida", "mais_economica")
        else "custo_beneficio"
    )
    rotas_alternativas = [
        {
            "tipo": tipo_unica,
            "titulo": "Sugestão 01",
            "distancia": f"{dist_km} km",
            "distancia_km": dist_km,
            "duracao": dur_fmt,
            "duracao_segundos": dur_seg,
            "pct_federal": 0.0,
            "km_federal": 0.0,
            "detalhes_estradas": "Estimativa defensiva geodésica",
            "selecionada": True,
            "geometria": geometria,
        }
    ]

    return {
        "provedor": "estimativa_geodesica",
        "distancia": f"{dist_km} km",
        "distancia_km": dist_km,
        "duracao": dur_fmt,
        "duracao_segundos": dur_seg,
        "passos": passos,
        "geometria": geometria,
        "rota_ecologica_disponivel": False,
        "consumo_combustivel_ml": None,
        "consumo_combustivel_l": None,
        "co2_estimado_kg": None,
        "economia_eco_vs_rapida": None,
        "preferencia_rota": preferencia_rota,
        "criterio_aplicado": preferencia_rota,
        "total_rotas_encontradas": 1,
        "rotas_alternativas": rotas_alternativas,
        "resumo_comparativo": "Estimativa defensiva geodésica em fallback.",
        "status": "sucesso",
    }


# ══════════════════════════════════════════════════════════════════════════════
# Provedor 1: OSRM (Open Source Routing Machine)
# ══════════════════════════════════════════════════════════════════════════════


async def _calcular_via_osrm(
    client: httpx.AsyncClient,
    lat_o: float,
    lon_o: float,
    lat_d: float,
    lon_d: float,
    preferencia_rota: str = "mais_rapida",
) -> dict[str, Any]:
    """Calcula rota via OSRM público protegido por Circuit Breaker.

    Retorna polyline decodificada, distância, duração, passos de navegação e
    suporte a seleção de rota mais rápida ou mais econômica (quando houver alternativas).
    Em caso de instabilidade, rate-limit ou circuito aberto, degrada graciosamente
    para o fallback geodésico imediato sem travar o worker.
    """

    def _fallback_geodesico() -> dict[str, Any]:
        if (lat_o, lon_o) != (0.0, 0.0) and (lat_d, lon_d) != (0.0, 0.0):
            return _gerar_rota_fallback_geodesica(
                lat_o, lon_o, lat_d, lon_d, preferencia_rota=preferencia_rota
            )
        return _resposta_erro("erro_osrm", preferencia_rota=preferencia_rota)

    def _extrair_passos(rota: dict[str, Any]) -> list[str]:
        passos = []
        for leg in rota.get("legs", []):
            for step in leg.get("steps", []):
                tipo = step.get("maneuver", {}).get("type", "")
                via = step.get("name", "").strip() or "Via local"
                dist_s = round(step.get("distance", 0) / 1000, 1)
                if tipo == "depart":
                    passos.append(f"Inicie na {via}")
                elif tipo == "arrive":
                    passos.append("Você chegou ao destino!")
                elif via != "Via local" and dist_s > 0.5:
                    passos.append(f"Siga pela {via} ({dist_s} km)")
        return passos[:8]

    def _extrair_geometria(rota: dict[str, Any]) -> list[list[float]]:
        encoded = rota.get("geometry", "")
        try:
            coords = _decode_polyline(encoded, precision=5)
            return [[lat, lon] for lat, lon in coords]
        except Exception as exc:
            logger.warning("Falha ao decodificar geometria polyline (OSRM): %s", exc)
            return []

    async def _requisitar_osrm_remoto() -> dict[str, Any]:
        url = f"{OSRM_URL}/{lon_o},{lat_o};{lon_d},{lat_d}"
        params = {
            "overview": "full",
            "steps": "true",
            "geometries": "polyline",
            "alternatives": "true",
        }
        async with SEMAFORO_ROTA:
            resp = await client.get(url, params=params, timeout=10.0)
        resp.raise_for_status()
        dados = resp.json()
        rotas = dados.get("routes", [])

        if not rotas:
            logger.warning("OSRM não encontrou rotas. Aplicando rota defensiva geodésica.")
            return _fallback_geodesico()

        rotas_processadas: list[RotaProcessada] = []
        for idx, r in enumerate(rotas):
            dist_km_val = round(float(r.get("distance", 0) or 0.0) / 1000.0, 1)
            dur_seg_val = int(r.get("duration", 0) or 0)
            analise = _analisar_estradas_rota(r)
            rotas_processadas.append(
                {
                    "indice": idx,
                    "raw": r,
                    "distancia_km": dist_km_val,
                    "duracao_segundos": dur_seg_val,
                    "duracao_fmt": _formatar_duracao(dur_seg_val),
                    "analise_estradas": analise,
                    "km_federal": float(analise["km_federal"]),
                    "km_estadual": float(analise["km_estadual"]),
                    "pct_federal": float(analise["pct_federal"]),
                    "pct_estadual": float(analise["pct_estadual"]),
                }
            )

        # ── Sugestão 01: Traçado principal (menor tempo e menor distância) ────────
        rota_01_info: RotaProcessada = min(
            rotas_processadas, key=lambda x: (x["duracao_segundos"], x["distancia_km"])
        )

        # ── Sugestão 02: Traçado alternativo (prioriza BRs e reduz estaduais) ───────
        rotas_candidatas_federais: list[RotaProcessada] = [
            r for r in rotas_processadas if r["indice"] != rota_01_info["indice"]
        ]

        tem_segunda_rota_distinta = False
        rota_02_info: RotaProcessada | None = None

        if rotas_candidatas_federais:
            melhor_cand_fed: RotaProcessada = max(
                rotas_candidatas_federais,
                key=lambda x: (
                    x["km_federal"],
                    x["pct_federal"],
                    -x["km_estadual"],
                    -x["duracao_segundos"],
                ),
            )

            # Validação de diferença real entre as rotas:
            km_diff = round(abs(melhor_cand_fed["distancia_km"] - rota_01_info["distancia_km"]), 1)
            seg_diff = abs(melhor_cand_fed["duracao_segundos"] - rota_01_info["duracao_segundos"])
            fed_diff = round(melhor_cand_fed["km_federal"] - rota_01_info["km_federal"], 1)
            pct_fed_diff = round(melhor_cand_fed["pct_federal"] - rota_01_info["pct_federal"], 1)

            tem_diferenca_tracado = km_diff >= 1.0 or seg_diff >= 90
            tem_vantagem_federal = fed_diff >= 3.0 or pct_fed_diff >= 5.0

            if tem_diferenca_tracado or tem_vantagem_federal:
                tem_segunda_rota_distinta = True
                rota_02_info = melhor_cand_fed

        eh_preferencia_federal = preferencia_rota in (
            "rodovias_federais",
            "mais_federais",
            "federais",
            "mais_economica",
            "eco",
        )

        vantagem_real_r2 = (
            rota_02_info is not None and rota_02_info["km_federal"] > rota_01_info["km_federal"]
        )

        rota_escolhida_info: RotaProcessada
        if (
            eh_preferencia_federal
            and tem_segunda_rota_distinta
            and rota_02_info is not None
            and vantagem_real_r2
        ):
            rota_escolhida_info = rota_02_info
            criterio_aplicado = (
                "rodovias_federais" if preferencia_rota != "mais_economica" else "mais_economica"
            )
        else:
            rota_escolhida_info = rota_01_info
            criterio_aplicado = (
                "custo_beneficio" if preferencia_rota != "mais_rapida" else "mais_rapida"
            )

        rota_escolhida = rota_escolhida_info["raw"]
        dist_km = rota_escolhida_info["distancia_km"]
        dur_seg = rota_escolhida_info["duracao_segundos"]
        dur_fmt = rota_escolhida_info["duracao_fmt"]
        geometria = _extrair_geometria(rota_escolhida)
        passos = _extrair_passos(rota_escolhida)

        rotas_alternativas: list[dict[str, Any]] = []
        if not tem_segunda_rota_distinta or rota_02_info is None:
            # Apenas 1 rota disponível ou sem segunda opção distinta viável
            resumo_comparativo = "Sugestão 01 disponível para este percurso rodoviário (traçado principal com melhor tempo e distância)."
            pct_r1 = rota_01_info["pct_federal"]
            detalhe_r1 = (
                f"{pct_r1}% em rodovias federais (BRs)"
                if pct_r1 > 0
                else "Melhor tempo e distância"
            )
            tipo_unica = (
                "custo_beneficio"
                if preferencia_rota not in ("mais_rapida", "mais_economica")
                else preferencia_rota
            )
            rotas_alternativas = [
                {
                    "tipo": tipo_unica,
                    "titulo": "Sugestão 01",
                    "distancia": f"{dist_km} km",
                    "distancia_km": dist_km,
                    "duracao": dur_fmt,
                    "duracao_segundos": dur_seg,
                    "pct_federal": pct_r1,
                    "km_federal": rota_01_info["km_federal"],
                    "detalhes_estradas": detalhe_r1,
                    "selecionada": True,
                    "geometria": geometria,
                }
            ]
        else:
            # Duas opções distintas disponíveis
            assert rota_02_info is not None
            diff_segundos = abs(rota_02_info["duracao_segundos"] - rota_01_info["duracao_segundos"])
            tempo_diff_min = round(diff_segundos / 60)

            if criterio_aplicado in ("rodovias_federais", "mais_economica"):
                resumo_comparativo = (
                    f"Sugestão 02 selecionada: trajeto com {rota_02_info['pct_federal']}% em BRs "
                    f"({rota_02_info['km_federal']} km federais), priorizando rodovias federais."
                )
            else:
                sufixo_tempo = (
                    f", ~{tempo_diff_min} min mais rápida"
                    if tempo_diff_min >= 1
                    else ", tempo equivalente"
                )
                resumo_comparativo = (
                    f"Sugestão 01 selecionada: trajeto principal mais ágil "
                    f"({rota_01_info['distancia_km']} km{sufixo_tempo})."
                )

            tipo_r1 = (
                "custo_beneficio"
                if preferencia_rota not in ("mais_rapida", "mais_economica")
                else "mais_rapida"
            )
            tipo_r2 = (
                "rodovias_federais"
                if preferencia_rota not in ("mais_rapida", "mais_economica")
                else "mais_economica"
            )

            rotas_alternativas = [
                {
                    "tipo": tipo_r1,
                    "titulo": "Sugestão 01",
                    "distancia": f"{rota_01_info['distancia_km']} km",
                    "distancia_km": rota_01_info["distancia_km"],
                    "duracao": rota_01_info["duracao_fmt"],
                    "duracao_segundos": rota_01_info["duracao_segundos"],
                    "pct_federal": rota_01_info["pct_federal"],
                    "km_federal": rota_01_info["km_federal"],
                    "detalhes_estradas": "Menor tempo e despesas de viagem",
                    "selecionada": (rota_escolhida_info["indice"] == rota_01_info["indice"]),
                    "geometria": _extrair_geometria(rota_01_info["raw"]),
                },
                {
                    "tipo": tipo_r2,
                    "titulo": "Sugestão 02",
                    "distancia": f"{rota_02_info['distancia_km']} km",
                    "distancia_km": rota_02_info["distancia_km"],
                    "duracao": rota_02_info["duracao_fmt"],
                    "duracao_segundos": rota_02_info["duracao_segundos"],
                    "pct_federal": rota_02_info["pct_federal"],
                    "km_federal": rota_02_info["km_federal"],
                    "detalhes_estradas": (
                        f"{rota_02_info['pct_federal']}% em BRs ({rota_02_info['km_federal']} km)"
                        if rota_02_info["km_federal"] > 0
                        else "Traçado alternativo secundário"
                    ),
                    "selecionada": (rota_escolhida_info["indice"] == rota_02_info["indice"]),
                    "geometria": _extrair_geometria(rota_02_info["raw"]),
                },
            ]

        return {
            "provedor": "osrm",
            "distancia": f"{dist_km} km",
            "distancia_km": dist_km,
            "duracao": dur_fmt,
            "duracao_segundos": dur_seg,
            "passos": passos,
            "geometria": geometria,
            "rota_ecologica_disponivel": len(rotas_alternativas) > 1,
            "consumo_combustivel_ml": None,
            "consumo_combustivel_l": None,
            "co2_estimado_kg": None,
            "economia_eco_vs_rapida": None,
            "preferencia_rota": preferencia_rota,
            "criterio_aplicado": criterio_aplicado,
            "total_rotas_encontradas": len(rotas_alternativas),
            "rotas_alternativas": rotas_alternativas,
            "resumo_comparativo": resumo_comparativo,
            "status": "sucesso",
        }

    try:
        return await CIRCUIT_BREAKER_OSRM.executar(
            _requisitar_osrm_remoto, fallback_func=_fallback_geodesico
        )
    except Exception as exc:
        logger.warning("OSRM falhou (%s). Aplicando rota defensiva geodésica.", exc)
        return _fallback_geodesico()


# ══════════════════════════════════════════════════════════════════════════════
# Provedor 2: Google Maps Routes API v2 (Eco Routes + Consumo de Combustível)
# ══════════════════════════════════════════════════════════════════════════════


async def _calcular_via_google_maps(
    client: httpx.AsyncClient,
    lat_o: float,
    lon_o: float,
    lat_d: float,
    lon_d: float,
    tipo_veiculo: str = "combustao",
    preferencia_rota: str = "mais_rapida",
) -> dict[str, Any]:
    """
    Calcula rota via Google Maps Routes API v2.

    Retorna:
      - Rota mais rápida padrão ou rota ecológica conforme preferencia_rota
      - Rota ecológica (menor emissão de CO₂) quando disponível
      - Estimativa de consumo de combustível (mL) ou energia (wH) pelo vehicle model
      - Comparação de economia entre rota rápida e rota ecológica
      - Lista de rotas alternativas e resumo comparativo

    Documentação:
      https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes

    Nota: A Routes API v2 usa precisão 6 para polylines (diferente do padrão Google de 5).
    """
    if not GOOGLE_MAPS_API_KEY:
        return _resposta_erro("google_maps_chave_ausente", preferencia_rota=preferencia_rota)

    # Modelo de emissões do veículo (DIESEL, GASOLINE, ELECTRIC, HYBRID)
    fuel_type_map = {
        "combustao": "GASOLINE",
        "eletrico": "ELECTRIC",
        "diesel": "DIESEL",
        "hibrido": "HYBRID",
    }
    vehicle_emission_type = fuel_type_map.get(tipo_veiculo, "GASOLINE")

    payload = {
        "origin": {"location": {"latLng": {"latitude": lat_o, "longitude": lon_o}}},
        "destination": {"location": {"latLng": {"latitude": lat_d, "longitude": lon_d}}},
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
        "requestedReferenceRoutes": ["FUEL_EFFICIENT"],
        "extraComputations": ["FUEL_CONSUMPTION"],
        "vehicleInfo": {"emissionType": vehicle_emission_type},
        "polylineEncoding": "GEO_JSON_LINESTRING",
        "computeAlternativeRoutes": True,
        "routeModifiers": {
            "avoidHighways": False,
            "avoidFerries": False,
        },
    }

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": GOOGLE_MAPS_API_KEY,
        "X-Goog-FieldMask": (
            "routes.duration,routes.distanceMeters,routes.polyline,"
            "routes.legs.steps.navigationInstruction,"
            "routes.legs.steps.distanceMeters,"
            "routes.routeLabels,"
            "routes.travelAdvisory.fuelConsumptionMicroliters"
        ),
    }

    def _extrair_geometria_google(rota: dict[str, Any]) -> list[list[float]]:
        geo = rota.get("polyline", {})
        if "geoJsonLinestring" in geo:
            coords_geo = geo["geoJsonLinestring"].get("coordinates", [])
            return [[c[1], c[0]] for c in coords_geo]
        if "encodedPolyline" in geo:
            try:
                coords = _decode_polyline(geo["encodedPolyline"], precision=6)
                return [[lat, lon] for lat, lon in coords]
            except Exception as exc:
                logger.warning("Falha ao decodificar encodedPolyline (Google Maps): %s", exc)
        return []

    def _extrair_passos_google(rota: dict[str, Any]) -> list[str]:
        passos = []
        for leg in rota.get("legs", []):
            for step in leg.get("steps", []):
                instrucao = step.get("navigationInstruction", {})
                texto = instrucao.get("instructions", "").strip()
                dist_s = round(step.get("distanceMeters", 0) / 1000, 1)
                if texto and dist_s > 0.3:
                    passos.append(f"{texto} ({dist_s} km)")
        return passos[:8]

    try:
        resp = await client.post(
            GOOGLE_ROUTES_URL,
            json=payload,
            headers=headers,
            timeout=12.0,
        )

        if resp.status_code == 403:
            logger.warning("Google Maps API: chave inválida ou API não habilitada.")
            return _resposta_erro("google_maps_chave_invalida", preferencia_rota=preferencia_rota)

        if resp.status_code == 429:
            logger.warning("Google Maps API: rate limit atingido.")
            return _resposta_erro("google_maps_rate_limit", preferencia_rota=preferencia_rota)

        resp.raise_for_status()
        dados = resp.json()
        rotas = dados.get("routes", [])

        if not rotas:
            return _resposta_erro("google_maps_sem_rotas", preferencia_rota=preferencia_rota)

        # ── Rota principal (DEFAULT ou a primeira disponível) ─────────────────
        rota_principal = next(
            (r for r in rotas if "DEFAULT" in r.get("routeLabels", [])),
            rotas[0],
        )

        # ── Rota ecológica ────────────────────────────────────────────────────
        rota_eco = next(
            (r for r in rotas if "FUEL_EFFICIENT" in r.get("routeLabels", [])),
            None,
        )

        tem_rota_eco_distinta = rota_eco is not None and rota_eco is not rota_principal

        if preferencia_rota == "mais_economica" and rota_eco is not None:
            rota_ativa = rota_eco
            criterio_aplicado = "mais_economica"
        else:
            rota_ativa = rota_principal
            criterio_aplicado = "mais_rapida"

        dist_m = float(rota_ativa.get("distanceMeters", 0) or 0.0)
        dist_km = round(dist_m / 1000, 1)
        dur_seg = _parse_duracao_google(rota_ativa.get("duration", "0s"))
        dur_fmt = _formatar_duracao(dur_seg)

        # ── Geometria e Passos ────────────────────────────────────────────────
        geometria = _extrair_geometria_google(rota_ativa)
        passos = _extrair_passos_google(rota_ativa)

        # ── Consumo de combustível da rota ativa ──────────────────────────────
        advisory = rota_ativa.get("travelAdvisory", {})
        consumo_ul = advisory.get("fuelConsumptionMicroliters")  # em microlitros
        consumo_ml: float | None = None
        consumo_l: float | None = None
        co2_kg: float | None = None

        if consumo_ul is not None:
            try:
                consumo_ul_val = float(consumo_ul)
                consumo_ml = round(consumo_ul_val / 1_000.0, 1)  # µL → mL
                consumo_l = round(consumo_ml / ML_TO_L, 2)  # mL → L
                if vehicle_emission_type in ("GASOLINE", "HYBRID"):
                    co2_kg = round(consumo_l * CO2_POR_LITRO_GASOLINA_KG, 2)
                elif vehicle_emission_type == "DIESEL":
                    co2_kg = round(consumo_l * 2.68, 2)  # CO₂/L diesel
            except (ValueError, TypeError):
                consumo_ml = None
                consumo_l = None
                co2_kg = None

        # ── Economia: Rota Rápida vs Ecológica ───────────────────────────────
        economia_eco: dict[str, Any] | None = None
        if tem_rota_eco_distinta and rota_eco is not None:
            advisory_principal = rota_principal.get("travelAdvisory", {})
            consumo_p_ul = advisory_principal.get("fuelConsumptionMicroliters")
            advisory_eco = rota_eco.get("travelAdvisory", {})
            consumo_eco_ul = advisory_eco.get("fuelConsumptionMicroliters")
            dur_eco_seg = _parse_duracao_google(rota_eco.get("duration", "0s"))
            dur_p_seg = _parse_duracao_google(rota_principal.get("duration", "0s"))
            dist_eco_km = round(float(rota_eco.get("distanceMeters", 0) or 0.0) / 1000, 1)

            try:
                c_p_val = float(consumo_p_ul) if consumo_p_ul is not None else None
                c_e_val = float(consumo_eco_ul) if consumo_eco_ul is not None else None
            except (ValueError, TypeError):
                c_p_val, c_e_val = None, None

            if c_p_val is not None and c_e_val is not None:
                economizado_ul = c_p_val - c_e_val
                economizado_ml = round(economizado_ul / 1_000.0, 1)
                economizado_l = round(economizado_ml / ML_TO_L, 2)
                tempo_extra_seg = dur_eco_seg - dur_p_seg
                mins_extra = abs(tempo_extra_seg) // 60

                economia_eco = {
                    "distancia_eco_km": dist_eco_km,
                    "duracao_eco_segundos": dur_eco_seg,
                    "consumo_eco_l": round(c_e_val / 1_000_000.0, 2),
                    "economizado_l": economizado_l,
                    "tempo_extra_minutos": mins_extra,
                    "vale_a_pena": economizado_l > 0 and mins_extra <= 15,
                }

        # ── Resumo comparativo e rotas alternativas ──────────────────────────
        rotas_alternativas: list[dict[str, Any]] = []
        if tem_rota_eco_distinta and rota_eco is not None:
            dist_p_km = round(float(rota_principal.get("distanceMeters", 0) or 0.0) / 1000, 1)
            dur_p_seg = _parse_duracao_google(rota_principal.get("duration", "0s"))
            dist_e_km = round(float(rota_eco.get("distanceMeters", 0) or 0.0) / 1000, 1)
            dur_e_seg = _parse_duracao_google(rota_eco.get("duration", "0s"))

            tipo_r1 = (
                "custo_beneficio"
                if preferencia_rota not in ("mais_rapida", "mais_economica")
                else "mais_rapida"
            )
            tipo_r2 = (
                "rodovias_federais"
                if preferencia_rota not in ("mais_rapida", "mais_economica")
                else "mais_economica"
            )

            rotas_alternativas = [
                {
                    "tipo": tipo_r1,
                    "titulo": "Sugestão 01",
                    "distancia": f"{dist_p_km} km",
                    "distancia_km": dist_p_km,
                    "duracao": _formatar_duracao(dur_p_seg),
                    "duracao_segundos": dur_p_seg,
                    "detalhes_estradas": "Menor tempo e despesas de viagem",
                    "selecionada": (criterio_aplicado in ("mais_rapida", "custo_beneficio")),
                    "geometria": _extrair_geometria_google(rota_principal),
                },
                {
                    "tipo": tipo_r2,
                    "titulo": "Sugestão 02",
                    "distancia": f"{dist_e_km} km",
                    "distancia_km": dist_e_km,
                    "duracao": _formatar_duracao(dur_e_seg),
                    "duracao_segundos": dur_e_seg,
                    "detalhes_estradas": "Prioriza infraestrutura rodoviária e sustentabilidade",
                    "selecionada": (criterio_aplicado in ("mais_economica", "rodovias_federais")),
                    "geometria": _extrair_geometria_google(rota_eco),
                },
            ]
            if criterio_aplicado in ("mais_economica", "rodovias_federais"):
                resumo_comparativo = "Sugestão 02 selecionada: prioriza maior trecho rodoviário estruturado e sustentabilidade."
            else:
                resumo_comparativo = (
                    "Sugestão 01 selecionada: menor tempo de percurso com tráfego inteligente."
                )
        else:
            tipo_unica = (
                "custo_beneficio"
                if preferencia_rota not in ("mais_rapida", "mais_economica")
                else preferencia_rota
            )
            rotas_alternativas = [
                {
                    "tipo": tipo_unica,
                    "titulo": "Sugestão 01",
                    "distancia": f"{dist_km} km",
                    "distancia_km": dist_km,
                    "duracao": dur_fmt,
                    "duracao_segundos": dur_seg,
                    "detalhes_estradas": "Traçado exclusivo com melhor tempo e despesas",
                    "selecionada": True,
                    "geometria": geometria,
                }
            ]
            resumo_comparativo = "Sugestão 01 disponível para este percurso rodoviário (traçado principal com melhor tempo e distância)."

        return {
            "provedor": "google_maps",
            "distancia": f"{dist_km} km",
            "distancia_km": dist_km,
            "duracao": dur_fmt,
            "duracao_segundos": dur_seg,
            "passos": passos,
            "geometria": geometria,
            "rota_ecologica_disponivel": rota_eco is not None,
            "consumo_combustivel_ml": consumo_ml,
            "consumo_combustivel_l": consumo_l,
            "co2_estimado_kg": co2_kg,
            "economia_eco_vs_rapida": economia_eco,
            "preferencia_rota": preferencia_rota,
            "criterio_aplicado": criterio_aplicado,
            "total_rotas_encontradas": len(rotas_alternativas),
            "rotas_alternativas": rotas_alternativas,
            "resumo_comparativo": resumo_comparativo,
            "status": "sucesso",
        }

    except httpx.HTTPStatusError as exc:
        logger.warning("Google Maps Routes API HTTP %d: %s", exc.response.status_code, exc)
        return _resposta_erro(
            f"google_maps_http_{exc.response.status_code}", preferencia_rota=preferencia_rota
        )
    except Exception as exc:
        logger.warning("Google Maps Routes API erro: %s", exc)
        return _resposta_erro("erro_google_maps", preferencia_rota=preferencia_rota)


# ══════════════════════════════════════════════════════════════════════════════
# Função pública principal — orquestrador com fallback automático
# ══════════════════════════════════════════════════════════════════════════════


@cached_async(ttl_segundos=3600.0, prefixo="rota")
async def calcular_rota_osrm_async(
    client: httpx.AsyncClient,
    lat_o: float,
    lon_o: float,
    lat_d: float,
    lon_d: float,
    tipo_veiculo: str = "combustao",
    provedor: Literal["auto", "osrm", "google"] = "auto",
    preferencia_rota: Literal[
        "mais_rapida", "mais_economica", "custo_beneficio", "rodovias_federais"
    ]
    | str = "mais_rapida",
) -> dict[str, Any]:
    """
    Orquestrador de roteamento com seleção de provedor, preferência de rota e fallback automático.

    Lógica de seleção:
      - "auto" (padrão): usa Google Maps se GOOGLE_MAPS_API_KEY configurada, senão OSRM.
      - "google": força Google Maps, retorna erro se chave ausente.
      - "osrm": força OSRM sempre (gratuito, sem chave).

    Critério de Rota:
      - "mais_rapida" (padrão): prioriza o menor tempo de percurso em rodovias.
      - "mais_economica": prioriza o menor consumo de combustível e percurso mais curto.

    Args:
        client:            httpx.AsyncClient compartilhado.
        lat_o/lon_o:       Coordenadas da origem.
        lat_d/lon_d:       Coordenadas do destino.
        tipo_veiculo:      "combustao" | "eletrico" | "diesel" | "hibrido"
        provedor:          "auto" | "osrm" | "google"
        preferencia_rota:  "mais_rapida" | "mais_economica"

    Returns:
        dict com chaves: provedor, distancia, distancia_km, duracao, duracao_segundos,
        passos, geometria, rota_ecologica_disponivel, consumo_combustivel_ml,
        consumo_combustivel_l, co2_estimado_kg, economia_eco_vs_rapida, preferencia_rota,
        criterio_aplicado, total_rotas_encontradas, rotas_alternativas, resumo_comparativo, status.
    """
    if (
        lat_o is None
        or lon_o is None
        or lat_d is None
        or lon_d is None
        or (lat_o, lon_o) == (0.0, 0.0)
        or (lat_d, lon_d) == (0.0, 0.0)
        or math.isnan(lat_o)
        or math.isnan(lon_o)
        or math.isnan(lat_d)
        or math.isnan(lon_d)
    ):
        return _resposta_erro("erro_coordenadas", preferencia_rota=preferencia_rota)

    usar_google = provedor == "google" or (provedor == "auto" and bool(GOOGLE_MAPS_API_KEY))

    if usar_google:
        resultado = await _calcular_via_google_maps(
            client,
            lat_o,
            lon_o,
            lat_d,
            lon_d,
            tipo_veiculo=tipo_veiculo,
            preferencia_rota=preferencia_rota,
        )
        # Fallback automático para OSRM se Google falhar
        if resultado["status"] != "sucesso" and provedor == "auto":
            logger.info("Google Maps falhou (%s). Usando OSRM como fallback.", resultado["status"])
            resultado = await _calcular_via_osrm(
                client,
                lat_o,
                lon_o,
                lat_d,
                lon_d,
                preferencia_rota=preferencia_rota,
            )
        return resultado

    return await _calcular_via_osrm(
        client,
        lat_o,
        lon_o,
        lat_d,
        lon_d,
        preferencia_rota=preferencia_rota,
    )
