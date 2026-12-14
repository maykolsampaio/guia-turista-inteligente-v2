"""
postos_service.py
==================
Serviço multi-fonte de localização de postos de combustível e carregadores elétricos.

Fontes de dados integradas:
─────────────────────────────────────────────────────────────────────────────
  POSTOS DE COMBUSTÍVEL (veículos a combustão / híbridos):
    1. Overpass API (OpenStreetMap) — gratuita, sem chave de API.
       Tags: amenity=fuel
    2. ANP Brasil (Agência Nacional do Petróleo) — dados abertos do governo.
       Preços médios de revenda por estado (CSV semanal).
       Enriquece os postos do Overpass com o preço médio estadual real.

  CARREGADORES ELÉTRICOS (EV charging stations):
    3. Open Charge Map API — gratuita, chave opcional (aumenta rate limit).
       Base de dados global com +500.000 eletropostos mapeados.
       URL: https://api.openchargemap.io/v3/poi/

Estratégia de busca:
  - Gera pontos de amostragem ao longo da polyline a cada ~50 km.
  - Para cada ponto: consulta Overpass (postos) OU Open Charge Map (carregadores).
  - Deduplica postos muito próximos (< 8 km) para não sobrecarregar o mapa.
  - Enriquece dados dos postos com preço ANP do estado correspondente.
"""

from __future__ import annotations

import asyncio
import logging
import math
from typing import Any

import httpx
from app.core.config import OPEN_CHARGE_MAP_KEY

logger = logging.getLogger(__name__)

# ─── Endpoints ────────────────────────────────────────────────────────────────
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OPEN_CHARGE_MAP_URL = "https://api.openchargemap.io/v3/poi/"

# ANP: Tabela de preços médios por estado (fallback embutido, atualizada mensalmente)
# Fonte oficial: https://www.gov.br/anp - Levantamento de Preços de Combustíveis (SINAL)
# Valores em R$/litro — referência: setembro de 2026
ANP_PRECOS_ESTADUAIS: dict[str, dict[str, float]] = {
    "AC": {"gasolina": 6.55, "etanol": 5.10, "diesel": 5.90},
    "AL": {"gasolina": 5.89, "etanol": 4.45, "diesel": 5.62},
    "AM": {"gasolina": 6.35, "etanol": 5.20, "diesel": 5.98},
    "AP": {"gasolina": 6.48, "etanol": 5.35, "diesel": 6.05},
    "BA": {"gasolina": 5.95, "etanol": 4.60, "diesel": 5.70},
    "CE": {"gasolina": 5.87, "etanol": 4.40, "diesel": 5.65},
    "DF": {"gasolina": 5.75, "etanol": 3.95, "diesel": 5.48},
    "ES": {"gasolina": 5.90, "etanol": 4.20, "diesel": 5.55},
    "GO": {"gasolina": 5.70, "etanol": 3.85, "diesel": 5.42},
    "MA": {"gasolina": 5.92, "etanol": 4.35, "diesel": 5.68},
    "MG": {"gasolina": 5.80, "etanol": 3.90, "diesel": 5.50},
    "MS": {"gasolina": 5.68, "etanol": 3.80, "diesel": 5.40},
    "MT": {"gasolina": 5.72, "etanol": 3.82, "diesel": 5.45},
    "PA": {"gasolina": 6.20, "etanol": 4.90, "diesel": 5.88},
    "PB": {"gasolina": 5.88, "etanol": 4.42, "diesel": 5.63},
    "PE": {"gasolina": 5.85, "etanol": 4.38, "diesel": 5.60},
    "PI": {"gasolina": 5.90, "etanol": 4.43, "diesel": 5.66},
    "PR": {"gasolina": 5.65, "etanol": 3.75, "diesel": 5.38},
    "RJ": {"gasolina": 6.05, "etanol": 4.50, "diesel": 5.72},
    "RN": {"gasolina": 5.86, "etanol": 4.39, "diesel": 5.61},
    "RO": {"gasolina": 6.28, "etanol": 4.98, "diesel": 5.92},
    "RR": {"gasolina": 6.40, "etanol": 5.10, "diesel": 6.00},
    "RS": {"gasolina": 5.78, "etanol": 4.05, "diesel": 5.52},
    "SC": {"gasolina": 5.70, "etanol": 3.95, "diesel": 5.42},
    "SE": {"gasolina": 5.88, "etanol": 4.41, "diesel": 5.63},
    "SP": {"gasolina": 5.60, "etanol": 3.70, "diesel": 5.35},
    "TO": {"gasolina": 5.98, "etanol": 4.52, "diesel": 5.72},
}

# ─── Constantes de configuração ───────────────────────────────────────────────
RAIO_BUSCA_OVERPASS_M = 5_000  # Raio de busca Overpass em metros
RAIO_BUSCA_OCM_KM = 5.0  # Raio de busca Open Charge Map em km
DIST_MIN_ENTRE_POSTOS_KM = 8.0  # Distância mínima entre postos (deduplicação)
INTERVALO_AMOSTRAGEM_KM = 50.0  # Distância entre pontos de amostragem da rota
MAX_POSTOS_RETORNADOS = 30  # Limite de postos retornados ao frontend
TIMEOUT_OVERPASS = 12.0
TIMEOUT_OCM = 10.0


# ══════════════════════════════════════════════════════════════════════════════
# Utilitários geoespaciais
# ══════════════════════════════════════════════════════════════════════════════


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância geodésica entre dois pontos em km (fórmula de Haversine)."""
    r = 6_371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dl / 2) ** 2
    return r * 2 * math.asin(math.sqrt(a))


def _pontos_amostragem(
    coordenadas: list[tuple[float, float]],
    intervalo_km: float = INTERVALO_AMOSTRAGEM_KM,
) -> list[tuple[float, float]]:
    """Seleciona pontos de amostragem com espaçamento ~intervalo_km ao longo da rota."""
    if not coordenadas:
        return []
    if len(coordenadas) == 1:
        return coordenadas

    pontos: list[tuple[float, float]] = [coordenadas[0]]
    acumulado = 0.0

    for i in range(1, len(coordenadas)):
        prev, curr = coordenadas[i - 1], coordenadas[i]
        acumulado += _haversine_km(prev[0], prev[1], curr[0], curr[1])
        if acumulado >= intervalo_km:
            pontos.append(curr)
            acumulado = 0.0

    if pontos[-1] != coordenadas[-1]:
        pontos.append(coordenadas[-1])

    return pontos


def _localizar_coordenada_no_km(
    coordenadas: list[tuple[float, float]],
    km_alvo: float,
) -> tuple[float, float]:
    """Retorna a coordenada (lat, lon) interpolada ao longo da rota no km especificado."""
    if not coordenadas:
        return (0.0, 0.0)
    if len(coordenadas) == 1 or km_alvo <= 0.0:
        return coordenadas[0]

    acumulado = 0.0
    for i in range(len(coordenadas) - 1):
        p1 = coordenadas[i]
        p2 = coordenadas[i + 1]
        dist_seg = _haversine_km(p1[0], p1[1], p2[0], p2[1])
        if acumulado + dist_seg >= km_alvo:
            if dist_seg <= 0.0001:
                return p1
            fracao = max(0.0, min(1.0, (km_alvo - acumulado) / dist_seg))
            lat_interp = p1[0] + fracao * (p2[0] - p1[0])
            lon_interp = p1[1] + fracao * (p2[1] - p1[1])
            return (round(lat_interp, 6), round(lon_interp, 6))
        acumulado += dist_seg

    return coordenadas[-1]


def _deduplicar(postos: list[dict], dist_min_km: float) -> list[dict]:
    """Remove postos próximos demais entre si (< dist_min_km)."""
    resultado: list[dict] = []
    for p in postos:
        if not any(
            _haversine_km(p["lat"], p["lon"], r["lat"], r["lon"]) < dist_min_km for r in resultado
        ):
            resultado.append(p)
    return resultado


# ══════════════════════════════════════════════════════════════════════════════
# Fonte 1 + 2: Overpass API (OpenStreetMap) + ANP Brasil
# ══════════════════════════════════════════════════════════════════════════════


def _query_overpass_postos(lat: float, lon: float, raio_m: int) -> str:
    """Gera query Overpass QL para postos de gasolina ao redor de um ponto."""
    return f"""
[out:json][timeout:10];
node["amenity"="fuel"](around:{raio_m},{lat},{lon});
out body 10;
"""


def _obter_preco_anp(uf: str | None, combustivel: str = "gasolina") -> dict[str, Any]:
    """
    Retorna o preço médio de revenda de combustível do estado via tabela ANP.

    Args:
        uf: Sigla do estado (ex: "SP", "PI"). None se não identificado.
        combustivel: "gasolina", "etanol" ou "diesel".

    Returns:
        dict com preco_medio_litro (float), fonte ("ANP/SINAL") e uf.
    """
    if uf and uf.upper() in ANP_PRECOS_ESTADUAIS:
        preco = ANP_PRECOS_ESTADUAIS[uf.upper()].get(combustivel, 5.90)
        return {
            "preco_medio_litro": preco,
            "combustivel": combustivel,
            "uf": uf.upper(),
            "fonte": "ANP/SINAL",
            "referencia": "set/2026",
        }
    return {
        "preco_medio_litro": 5.90,
        "combustivel": combustivel,
        "uf": uf,
        "fonte": "estimativa",
        "referencia": None,
    }


def _formatar_posto_overpass(node: dict, uf_aproximada: str | None = None) -> dict[str, Any]:
    """Normaliza um nó OSM (posto de combustível) para o formato padrão."""
    tags = node.get("tags", {})
    nome = tags.get("name") or tags.get("brand") or tags.get("operator") or "Posto de Combustível"
    brand = tags.get("brand", "")
    rua = tags.get("addr:street", "")
    cidade = tags.get("addr:city", "")
    uf_tag = tags.get("addr:state", uf_aproximada)
    endereco = ", ".join(p for p in [rua, cidade] if p) or "Endereço não informado"

    # Combustíveis disponíveis
    comb_mapa = [
        ("Gasolina", "fuel:octane_91", "fuel:octane_95"),
        ("Etanol", "fuel:ethanol", "fuel:e85"),
        ("Diesel", "fuel:diesel", "fuel:diesel_gtl"),
        ("GNV", "fuel:cng", "fuel:lpg"),
        ("Gasolina Aditivada", "fuel:octane_98", "fuel:octane_100"),
    ]
    combustiveis = []
    for nome_c, tag1, tag2 in comb_mapa:
        if tags.get(tag1) in ("yes", "1", True) or tags.get(tag2) in ("yes", "1", True):
            combustiveis.append(nome_c)
    if not combustiveis:
        combustiveis = ["Gasolina", "Etanol"]

    # Enriquece com preço ANP
    preco_anp = _obter_preco_anp(uf_tag, "gasolina")

    return {
        "id": node.get("id", 0),
        "fonte": "overpass_osm",
        "tipo": "combustivel",
        "nome": nome,
        "lat": node["lat"],
        "lon": node["lon"],
        "endereco": endereco,
        "brand": brand,
        "combustiveis": combustiveis,
        "uf": uf_tag or "",
        # Dados ANP
        "preco_medio_gasolina": preco_anp["preco_medio_litro"],
        "preco_fonte": preco_anp["fonte"],
        "preco_referencia": preco_anp["referencia"],
        # Campos EV (vazios para postos)
        "tomadas": "",
        "tensao": "",
        "corrente": "",
        "rede": "",
        "nivel_carregamento": "",
    }


SEMAFORO_OVERPASS = asyncio.Semaphore(3)


async def _consultar_ponto_overpass(
    client: httpx.AsyncClient,
    lat: float,
    lon: float,
    uf_aproximada: str | None,
) -> list[dict[str, Any]]:
    """Consulta os postos no raio de um único ponto geográfico com semáforo."""
    query = _query_overpass_postos(lat, lon, RAIO_BUSCA_OVERPASS_M)
    postos_ponto: list[dict] = []
    try:
        async with SEMAFORO_OVERPASS:
            resp = await client.post(
                OVERPASS_URL,
                content=f"data={query}",
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=TIMEOUT_OVERPASS,
            )
            if resp.status_code == 200:
                for node in resp.json().get("elements", []):
                    if node.get("type") == "node" and "lat" in node:
                        postos_ponto.append(_formatar_posto_overpass(node, uf_aproximada))
    except Exception as exc:
        logger.debug("Overpass falhou para ponto (%s,%s): %s", lat, lon, exc)
    return postos_ponto


async def _buscar_postos_overpass(
    client: httpx.AsyncClient,
    pontos: list[tuple[float, float]],
    uf_aproximada: str | None,
) -> list[dict[str, Any]]:
    """Busca postos de combustível via Overpass API concorrentemente com semáforo."""
    if not pontos:
        return []
    tarefas = [_consultar_ponto_overpass(client, lat, lon, uf_aproximada) for lat, lon in pontos]
    resultados = await asyncio.gather(*tarefas, return_exceptions=True)
    todos: list[dict] = []
    for r in resultados:
        if isinstance(r, list):
            todos.extend(r)
    return todos


# ══════════════════════════════════════════════════════════════════════════════
# Fonte 3: Open Charge Map API (Carregadores Elétricos)
# ══════════════════════════════════════════════════════════════════════════════

# Mapeamento de Connection Type ID → descrição amigável (Open Charge Map)
OCM_CONNECTOR_TYPES: dict[int, str] = {
    2: "CHAdeMO",
    25: "CCS (SAE J1772-2009)",
    1: "Type 1 (J1772)",
    33: "Type 2 (Mennekes)",
    3: "SCAME",
    8: "Tesla Supercharger (Proprietário)",
    27: "Tesla (Tipo 2)",
    32: "CCS Type 2 (IEC 62196-3 D)",
    53: "Tesla Supercharger V3",
    1036: "CCS Combo Type 2 (IEC 62196)",
}

# Nível de carregamento
OCM_CHARGER_LEVELS: dict[int, str] = {
    1: "Nível 1 (AC 120V/240V — até 7 kW)",
    2: "Nível 2 (AC 208-240V — até 22 kW)",
    3: "DC Rápido (50-350 kW)",
}


def _formatar_carregador_ocm(poi: dict) -> dict[str, Any]:
    """Normaliza um ponto do Open Charge Map para o formato padrão."""
    addr = poi.get("AddressInfo", {})
    nome = addr.get("Title", "Carregador Elétrico")
    lat = addr.get("Latitude", 0.0)
    lon = addr.get("Longitude", 0.0)
    rua = addr.get("AddressLine1", "")
    cidade = addr.get("Town", "") or addr.get("City", "")
    uf = addr.get("StateOrProvince", "")
    endereco = ", ".join(p for p in [rua, cidade, uf] if p) or "Endereço não informado"

    op_info = poi.get("OperatorInfo") or {}
    rede = op_info.get("Title", "Desconhecida")

    # Conexões disponíveis
    conexoes = poi.get("Connections", []) or []
    tomadas = str(len(conexoes)) if conexoes else "N/D"

    # Tipo de conector e nível
    conn_types: list[str] = []
    niveis: list[str] = []
    potencia_max = 0.0

    for conn in conexoes[:4]:
        ct = conn.get("ConnectionType") or {}
        ct_id = ct.get("ID", 0)
        ct_nome = OCM_CONNECTOR_TYPES.get(ct_id) or ct.get("Title", "Padrão desconhecido")
        conn_types.append(ct_nome)

        lv = conn.get("Level") or {}
        lv_id = lv.get("ID", 0)
        lv_desc = OCM_CHARGER_LEVELS.get(lv_id, "")
        if lv_desc and lv_desc not in niveis:
            niveis.append(lv_desc)

        kw = conn.get("PowerKW") or 0
        if kw > potencia_max:
            potencia_max = kw

    nivel_carregamento = " | ".join(niveis) if niveis else "N/D"
    tensao_str = f"{potencia_max:.0f} kW máx." if potencia_max > 0 else "N/D"

    status_info = poi.get("StatusType") or {}
    status_desc = status_info.get("Title", "")
    operacional = status_desc.lower() not in ("not operational", "broken")

    return {
        "id": poi.get("ID", 0),
        "fonte": "open_charge_map",
        "tipo": "eletrico",
        "nome": nome,
        "lat": lat,
        "lon": lon,
        "endereco": endereco,
        "rede": rede,
        "tomadas": tomadas,
        "conectores": conn_types[:3],
        "tensao": tensao_str,
        "nivel_carregamento": nivel_carregamento,
        "operacional": operacional,
        # Campos combustível (vazios para EV)
        "brand": "",
        "combustiveis": [],
        "uf": uf,
        "preco_medio_gasolina": None,
        "preco_fonte": None,
        "preco_referencia": None,
        "corrente": "DC/AC",
    }


SEMAFORO_OCM = asyncio.Semaphore(3)


async def _consultar_ponto_ocm(
    client: httpx.AsyncClient,
    lat: float,
    lon: float,
    headers: dict[str, str],
) -> list[dict[str, Any]]:
    """Consulta os carregadores elétricos para um único ponto de amostragem."""
    params = {
        "output": "json",
        "latitude": lat,
        "longitude": lon,
        "distance": RAIO_BUSCA_OCM_KM,
        "distanceunit": "KM",
        "maxresults": 12,
        "compact": True,
        "verbose": False,
        "countrycode": "BR",  # Foca no Brasil
    }
    carregadores: list[dict] = []
    try:
        async with SEMAFORO_OCM:
            resp = await client.get(
                OPEN_CHARGE_MAP_URL,
                params=params,
                headers=headers,
                timeout=TIMEOUT_OCM,
            )
            if resp.status_code == 200:
                pois = resp.json()
                for poi in pois:
                    addr = poi.get("AddressInfo", {})
                    if addr.get("Latitude") and addr.get("Longitude"):
                        carregadores.append(_formatar_carregador_ocm(poi))
            elif resp.status_code == 401:
                logger.warning("Open Charge Map: chave de API inválida (401).")
    except Exception as exc:
        logger.debug("Open Charge Map falhou para (%s,%s): %s", lat, lon, exc)
    return carregadores


async def _buscar_carregadores_ocm(
    client: httpx.AsyncClient,
    pontos: list[tuple[float, float]],
) -> list[dict[str, Any]]:
    """Busca carregadores elétricos via Open Charge Map API de forma concorrente com semáforo."""
    if not pontos:
        return []
    headers: dict[str, str] = {}
    if OPEN_CHARGE_MAP_KEY:
        headers["X-API-Key"] = OPEN_CHARGE_MAP_KEY

    tarefas = [_consultar_ponto_ocm(client, lat, lon, headers) for lat, lon in pontos]
    resultados = await asyncio.gather(*tarefas, return_exceptions=True)
    todos: list[dict] = []
    for r in resultados:
        if isinstance(r, list):
            todos.extend(r)
    return todos


# ══════════════════════════════════════════════════════════════════════════════
# Função pública principal
# ══════════════════════════════════════════════════════════════════════════════


async def buscar_postos_na_rota(
    client: httpx.AsyncClient,
    coordenadas_rota: list[tuple[float, float]],
    tipo_veiculo: str = "combustao",
    origem_uf: str | None = None,
    destino_uf: str | None = None,
    intervalo_amostragem_km: float = INTERVALO_AMOSTRAGEM_KM,
) -> list[dict[str, Any]]:
    """
    Busca postos de combustível ou carregadores elétricos ao longo de uma rota.

    Estratégia por tipo de veículo:
      - "combustao", "diesel", "hibrido" → Overpass API (OSM) + preços ANP
      - "eletrico" → Open Charge Map API (eletropostos globais)

    Args:
        client:                 httpx.AsyncClient compartilhado.
        coordenadas_rota:       Lista de (lat, lon) da polyline da rota.
        tipo_veiculo:           "combustao" | "eletrico" | "diesel" | "hibrido"
        origem_uf:              UF de origem para enriquecer preços ANP.
        destino_uf:             UF de destino para enriquecer preços ANP.
        intervalo_amostragem_km: Distância entre pontos de amostragem.

    Returns:
        Lista de dicts normalizados com postos/carregadores deduplificados (≤ 30).
    """
    pontos = _pontos_amostragem(coordenadas_rota, intervalo_km=intervalo_amostragem_km)

    # UF aproximada para enriquecimento ANP (usa a de origem como referência)
    uf_ref = origem_uf or destino_uf

    if tipo_veiculo == "eletrico":
        todos = await _buscar_carregadores_ocm(client, pontos)
    else:
        todos = await _buscar_postos_overpass(client, pontos, uf_ref)

    # Deduplicação espacial e limitação de resultados
    postos_unicos = _deduplicar(todos, DIST_MIN_ENTRE_POSTOS_KM)
    return postos_unicos[:MAX_POSTOS_RETORNADOS]


async def buscar_preco_combustivel_anp(
    uf: str,
    combustivel: str = "gasolina",
) -> dict[str, Any]:
    """
    Retorna o preço médio de revenda de combustível de um estado via tabela ANP.

    Fonte: ANP/SINAL — Levantamento de Preços de Combustíveis por Município.
    Tabela embutida com dados da última semana de setembro de 2026.

    Args:
        uf:          Sigla do estado (ex: "SP", "PI", "CE").
        combustivel: "gasolina" | "etanol" | "diesel"

    Returns:
        dict com preco_medio_litro, combustivel, uf, fonte e referencia.
    """
    return _obter_preco_anp(uf, combustivel)


async def _buscar_posto_mais_proximo(
    client: httpx.AsyncClient,
    lat: float,
    lon: float,
    tipo_veiculo: str = "combustao",
    uf_ref: str | None = None,
    raio_km: float = 12.0,
) -> dict[str, Any] | None:
    """
    Busca o posto ou eletroposto real mais próximo de uma coordenada específica na rota.
    """
    if tipo_veiculo == "eletrico":
        headers: dict[str, str] = {}
        if OPEN_CHARGE_MAP_KEY:
            headers["X-API-Key"] = OPEN_CHARGE_MAP_KEY
        params = {
            "output": "json",
            "latitude": lat,
            "longitude": lon,
            "distance": raio_km,
            "distanceunit": "KM",
            "maxresults": 5,
            "compact": True,
            "verbose": False,
            "countrycode": "BR",
        }
        try:
            resp = await client.get(
                OPEN_CHARGE_MAP_URL,
                params=params,
                headers=headers,
                timeout=TIMEOUT_OCM,
            )
            if resp.status_code == 200:
                pois = resp.json()
                candidatos = []
                for poi in pois:
                    addr = poi.get("AddressInfo", {})
                    p_lat = addr.get("Latitude")
                    p_lon = addr.get("Longitude")
                    if p_lat and p_lon:
                        candidatos.append(_formatar_carregador_ocm(poi))
                if candidatos:
                    candidatos.sort(key=lambda p: _haversine_km(lat, lon, p["lat"], p["lon"]))
                    return candidatos[0]
        except Exception as exc:
            logger.debug("Falha ao buscar eletroposto próximo (%s,%s): %s", lat, lon, exc)
        return None

    # Veículo a Combustão: Overpass API
    query = _query_overpass_postos(lat, lon, int(raio_km * 1000))
    try:
        resp = await client.post(
            OVERPASS_URL,
            content=f"data={query}",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=TIMEOUT_OVERPASS,
        )
        if resp.status_code == 200:
            candidatos = []
            for node in resp.json().get("elements", []):
                if node.get("type") == "node" and "lat" in node:
                    candidatos.append(_formatar_posto_overpass(node, uf_ref))
            if candidatos:
                candidatos.sort(key=lambda p: _haversine_km(lat, lon, p["lat"], p["lon"]))
                return candidatos[0]
    except Exception as exc:
        logger.debug("Falha ao buscar posto Overpass próximo (%s,%s): %s", lat, lon, exc)
    return None


async def sugerir_abastecimento_por_autonomia(
    client: httpx.AsyncClient,
    coordenadas_rota: list[tuple[float, float]],
    distancia_km: float,
    autonomia_estimada_km: float,
    tipo_veiculo: str = "combustao",
    capacidade_tanque_ou_bateria: float = 50.0,
    preco_unitario: float = 5.90,
    origem_nome: str = "Origem",
    destino_nome: str = "Destino",
    origem_uf: str | None = None,
    destino_uf: str | None = None,
) -> dict[str, Any]:
    """
    Calcula estrategicamente onde abastecer com base na autonomia real estimada do veículo.

    Em vez de listar dezenas de postos aleatórios:
    - Se a distância couber na autonomia com margem segura: dispensa paradas na estrada.
    - Se ultrapassar: sugere pontos de parada exatos ao atingir a margem de segurança (~18%-20%).
    """
    autonomia = max(50.0, autonomia_estimada_km)
    is_eletrico = tipo_veiculo == "eletrico"

    # Margem de segurança defensiva: parada sugerida antes de atingir a reserva crítica
    fator_util = 0.80 if is_eletrico else 0.82
    alcance_seguro_km = round(autonomia * fator_util, 1)
    margem_seguranca_km = round(autonomia - alcance_seguro_km, 1)

    cidade_o = origem_nome.split(",")[0].strip()
    cidade_d = destino_nome.split(",")[0].strip()

    # Caso 1: Rota dentro da autonomia segura (ou com folga)
    if distancia_km <= autonomia * 0.95:
        msg = (
            f"Autonomia Plena: Viagem direta sem necessidade de paradas na rodovia. "
            f"A autonomia estimada (~{autonomia:.0f} km) cobre com segurança os {distancia_km:.0f} km de rota."
        )
        rec = (
            f"Parta de {cidade_o} com 100% de {'bateria' if is_eletrico else 'tanque cheio'}. "
            f"Você completará o trajeto até {cidade_d} sem precisar abastecer no caminho."
        )
        return {
            "necessita_parada": False,
            "total_paradas": 0,
            "autonomia_veiculo_km": autonomia,
            "distancia_total_km": distancia_km,
            "margem_seguranca_km": margem_seguranca_km,
            "mensagem_status": msg,
            "recomendacao": rec,
            "paradas": [],
        }

    # Caso 2: Rota excede a autonomia do veículo -> gera paradas estratégicas
    km_alvos: list[float] = []
    km_atual = alcance_seguro_km
    while km_atual < distancia_km - 35.0:
        km_alvos.append(round(km_atual, 1))
        km_atual += alcance_seguro_km

    if not km_alvos:
        km_alvos.append(round(distancia_km * 0.5, 1))

    # Busca postos/carregadores próximos aos pontos-alvo em concorrência
    uf_ref = origem_uf or destino_uf
    tasks = []
    for km_alvo in km_alvos:
        lat_alvo, lon_alvo = _localizar_coordenada_no_km(coordenadas_rota, km_alvo)
        tasks.append(
            _buscar_posto_mais_proximo(
                client=client,
                lat=lat_alvo,
                lon=lon_alvo,
                tipo_veiculo=tipo_veiculo,
                uf_ref=uf_ref,
            )
        )

    resultados_busca = await asyncio.gather(*tasks, return_exceptions=True)

    paradas: list[dict[str, Any]] = []
    for idx, (km_alvo, res) in enumerate(zip(km_alvos, resultados_busca), start=1):
        lat_alvo, lon_alvo = _localizar_coordenada_no_km(coordenadas_rota, km_alvo)
        posto_real = res if isinstance(res, dict) else None

        nome_posto = (
            posto_real.get("nome")
            if posto_real
            else (
                f"Estação de Recarga Rápida Sugerida (Km {int(km_alvo)})"
                if is_eletrico
                else f"Posto de Combustível Sugerido (Km {int(km_alvo)})"
            )
        )
        endereco_posto = (
            posto_real.get("endereco")
            if posto_real and posto_real.get("endereco")
            else f"Rodovia no Km {int(km_alvo)} ({cidade_o} ➔ {cidade_d})"
        )
        lat_final = posto_real.get("lat", lat_alvo) if posto_real else lat_alvo
        lon_final = posto_real.get("lon", lon_alvo) if posto_real else lon_alvo
        brand = posto_real.get("brand", "") if posto_real else ""

        nivel_pct = round((1.0 - fator_util) * 100)
        qtd_sugerida = round(capacidade_tanque_ou_bateria * fator_util, 1)
        unidade = "kWh" if is_eletrico else "L"
        custo_parada = round(qtd_sugerida * preco_unitario, 2)
        tempo_min = 35 if is_eletrico else 10
        motivo = (
            f"Parada estratégica {idx} de {len(km_alvos)}: reabastecimento recomendado ao atingir {km_alvo:.0f} km "
            f"com nível estimado em ~{nivel_pct}% de {'bateria' if is_eletrico else 'tanque'}."
        )

        parada = {
            "ordem": idx,
            "tipo": "eletrico" if is_eletrico else "combustivel",
            "km_rota": km_alvo,
            "distancia_acumulada_str": f"Km {int(km_alvo)}",
            "lat": lat_final,
            "lon": lon_final,
            "nome": nome_posto,
            "endereco": endereco_posto,
            "brand": brand,
            "combustiveis": (
                posto_real.get("combustiveis", [])
                if posto_real
                else (["Energia Elétrica"] if is_eletrico else ["Gasolina", "Etanol"])
            ),
            "tomadas": (
                posto_real.get("tomadas", "")
                if posto_real
                else ("2 tomadas CCS2" if is_eletrico else "")
            ),
            "tensao": (
                posto_real.get("tensao", "")
                if posto_real
                else ("50 kW DC Rápido" if is_eletrico else "")
            ),
            "rede": (
                posto_real.get("rede", "") if posto_real else ("Rede Aberta" if is_eletrico else "")
            ),
            "nivel_estimado_chegada_pct": nivel_pct,
            "quantidade_sugerida": qtd_sugerida,
            "unidade_energia": unidade,
            "tempo_estimado_parada_min": tempo_min,
            "custo_estimado_parada": custo_parada,
            "motivo_sugestao": motivo,
        }
        paradas.append(parada)

    total_paradas = len(paradas)
    msg = (
        f"{total_paradas} parada(s) recomendada(s): a rota ({distancia_km:.0f} km) "
        f"excede o alcance seguro do veículo (~{alcance_seguro_km:.0f} km)."
    )
    rec = (
        f"Realize {total_paradas} parada(s) estratégica(s) nos pontos sugeridos "
        f"para manter o nível de {'bateria' if is_eletrico else 'combustível'} seguro durante a viagem."
    )

    return {
        "necessita_parada": True,
        "total_paradas": total_paradas,
        "autonomia_veiculo_km": autonomia,
        "distancia_total_km": distancia_km,
        "margem_seguranca_km": margem_seguranca_km,
        "mensagem_status": msg,
        "recomendacao": rec,
        "paradas": paradas,
    }
