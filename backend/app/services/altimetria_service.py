"""altimetria_service.py.

=====================
Serviço de análise altimétrica e cálculo do impacto do relevo no consumo veicular.

Utiliza a API pública do Open-Meteo Elevation (gratuita, sem chave) para extrair
a altitude e calcular o perfil topográfico da rota (desnível, ganho e perda de elevação).
Aplica modelos físicos de esforço gravitacional (subidas de serra vs descidas com cut-off/regeneração).
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

OPEN_METEO_ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"

# Base de fallback de altitudes conhecidas (em metros acima do nível do mar)
ALTITUDES_CIDADES_CONHECIDAS: dict[str, float] = {
    "piripiri": 170.0,
    "pedro ii": 600.0,
    "ubajara": 840.0,
    "teresina": 72.0,
    "parnaiba": 5.0,
    "luis correia": 6.0,
    "fortaleza": 21.0,
    "sobral": 70.0,
    "juazeiro do norte": 377.0,
    "sao paulo": 760.0,
    "santos": 2.0,
    "campinas": 685.0,
    "campos do jordao": 1628.0,
    "rio de janeiro": 5.0,
    "petropolis": 838.0,
    "belo horizonte": 858.0,
    "ouro preto": 1179.0,
    "curitiba": 934.0,
    "florianopolis": 3.0,
    "porto alegre": 10.0,
    "gramado": 830.0,
    "brasilia": 1172.0,
    "goiania": 749.0,
    "salvador": 8.0,
    "recife": 4.0,
    "natal": 30.0,
    "joao pessoa": 40.0,
    "maceio": 7.0,
    "aracaju": 4.0,
    "sao luis": 24.0,
    "belem": 10.0,
    "manaus": 92.0,
    "cuiaba": 165.0,
    "campo grande": 592.0,
    "palmas": 230.0,
}


def estimar_altitude_cidade(cidade: str, uf: str = "") -> float:
    """Retorna altitude conhecida de fallback ou 150m como padrão neutro."""
    cidade_norm = cidade.strip().lower()
    return ALTITUDES_CIDADES_CONHECIDAS.get(cidade_norm, 150.0)


async def consultar_elevacao_coordenadas(
    client: httpx.AsyncClient,
    coordenadas: list[tuple[float, float]],
) -> list[float]:
    """Consulta a elevação em metros para uma lista de coordenadas via Open-Meteo.

    Args:
        client: Cliente HTTP assíncrono.
        coordenadas: Lista de (latitude, longitude).

    Returns:
        Lista de altitudes em metros para cada coordenada.
    """
    if not coordenadas:
        return []

    # Amostra no máximo 25 pontos uniformes para manter a chamada rápida e precisa
    if len(coordenadas) > 25:
        step = max(1, len(coordenadas) // 24)
        amostras = [coordenadas[i] for i in range(0, len(coordenadas), step)]
        if amostras[-1] != coordenadas[-1]:
            amostras.append(coordenadas[-1])
    else:
        amostras = coordenadas

    lats = [f"{c[0]:.4f}" for c in amostras]
    lons = [f"{c[1]:.4f}" for c in amostras]

    params = {
        "latitude": ",".join(lats),
        "longitude": ",".join(lons),
    }

    try:
        resp = await client.get(OPEN_METEO_ELEVATION_URL, params=params, timeout=6.0)
        resp.raise_for_status()
        dados = resp.json()
        elevacoes = dados.get("elevation", [])
        if isinstance(elevacoes, list) and len(elevacoes) > 0:
            return [float(e) for e in elevacoes]
    except Exception as exc:
        logger.warning("Falha ao consultar elevação na Open-Meteo: %s", exc)

    return []


def analisar_perfil_altimetrico(
    altitudes: list[float],
    distancia_km: float = 100.0,
    cidade_origem: str = "",
    cidade_destino: str = "",
) -> dict[str, Any]:
    """Analisa a lista de altitudes de uma rota e calcula desnível, ganho/perda de elevação e o impacto no consumo veicular.

    Classificações:
      - 'serra_subida': Desnível positivo forte ou grande ganho de altitude (piora consumo).
      - 'serra_descida': Desnível negativo forte (melhora consumo com cut-off e regeneração EV).
      - 'ondulado': Múltiplas subidas e descidas moderadas (ligeiro aumento de consumo).
      - 'plano': Variações leves de terreno (consumo nominal).
    """
    if not altitudes or len(altitudes) < 2:
        # Fallback usando estimativa entre origem e destino
        alt_o = estimar_altitude_cidade(cidade_origem)
        alt_d = estimar_altitude_cidade(cidade_destino)
        altitudes = [alt_o, alt_d]

    alt_origem = round(altitudes[0], 1)
    alt_destino = round(altitudes[-1], 1)
    alt_min = round(min(altitudes), 1)
    alt_max = round(max(altitudes), 1)

    desnivel_liquido = round(alt_destino - alt_origem, 1)

    ganho_acumulado = 0.0
    perda_acumulada = 0.0

    for i in range(1, len(altitudes)):
        diff = altitudes[i] - altitudes[i - 1]
        if diff > 0:
            ganho_acumulado += diff
        else:
            perda_acumulada += abs(diff)

    ganho_acumulado = round(ganho_acumulado, 1)
    perda_acumulada = round(perda_acumulada, 1)

    dist_ref = max(1.0, float(distancia_km))

    # Classificação topográfica
    # 1. Serra / Subida Acentuada
    if desnivel_liquido >= 250.0 or (
        ganho_acumulado >= 450.0 and ganho_acumulado > perda_acumulada * 1.5
    ):
        perfil = "serra_subida"
        # Impacto calibrado ao desnível, ganho acumulado e distância percorrida
        if dist_ref <= 150.0:
            acrescimo = min(28.0, max(10.0, (ganho_acumulado / 35.0)))
        else:
            taxa_100km = (ganho_acumulado / dist_ref) * 100.0
            acrescimo = min(
                28.0,
                max(6.0, 6.0 + (taxa_100km * 0.10) + (max(0.0, desnivel_liquido) / 250.0)),
            )
        impacto_pct = round(acrescimo, 1)
        descricao = (
            f"Rota de subida acentuada (+{desnivel_liquido:.0f}m de desnível, "
            f"+{ganho_acumulado:.0f}m de subidas acumuladas). Maior esforço do motor: consumo estimado {impacto_pct:+.1f}%."
        )

    # 2. Serra / Descida Favorável
    elif desnivel_liquido <= -250.0 or (
        perda_acumulada >= 450.0 and perda_acumulada > ganho_acumulado * 1.5
    ):
        perfil = "serra_descida"
        # Economia proporcional ao declive (entre -8% e -18% para combustão / -22% para EV)
        if dist_ref <= 150.0:
            economia = min(18.0, max(8.0, (perda_acumulada / 45.0)))
        else:
            taxa_descida_100km = (perda_acumulada / dist_ref) * 100.0
            economia = min(
                18.0,
                max(
                    5.0,
                    5.0 + (taxa_descida_100km * 0.08) + (abs(min(0.0, desnivel_liquido)) / 300.0),
                ),
            )
        impacto_pct = round(-economia, 1)
        descricao = (
            f"Rota favorável em declive ({desnivel_liquido:.0f}m de desnível, "
            f"-{perda_acumulada:.0f}m de descidas acumuladas). Benefício de cut-off e regeneração: consumo {impacto_pct:.1f}%."
        )

    # 3. Terreno Ondulado (Sobe e Desce)
    elif ganho_acumulado >= 200.0 and perda_acumulada >= 200.0:
        perfil = "ondulado"
        taxa_ondulado_100km = (ganho_acumulado / dist_ref) * 100.0
        impacto_pct = round(min(9.5, max(3.0, 3.0 + (taxa_ondulado_100km * 0.04))), 1)
        descricao = (
            f"Terreno ondulado com relevo dinâmico (+{ganho_acumulado:.0f}m de subidas / -{perda_acumulada:.0f}m de descidas). "
            f"Acréscimo de consumo de {impacto_pct:+.1f}% devido a retomadas de aceleração."
        )

    # 4. Predominantemente Plano
    else:
        perfil = "plano"
        impacto_pct = 0.0
        descricao = (
            f"Terreno predominantemente plano ({alt_min:.0f}m a {alt_max:.0f}m de altitude). "
            "Consumo rodoviário padrão dentro da média nominal."
        )

    return {
        "altitude_origem_m": alt_origem,
        "altitude_destino_m": alt_destino,
        "altitude_minima_m": alt_min,
        "altitude_maxima_m": alt_max,
        "desnivel_m": desnivel_liquido,
        "desnivel_liquido_m": desnivel_liquido,
        "ganho_elevacao_m": ganho_acumulado,
        "perda_elevacao_m": perda_acumulada,
        "perfil_relevo": perfil,
        "impacto_consumo_pct": impacto_pct,
        "descricao_relevo": descricao,
        "pontos_altimetria": altitudes,
    }


def aplicar_altimetria_ao_consumo(
    consumo_base: float,
    tipo_veiculo: str,
    impacto_consumo_pct: float,
) -> float:
    """Ajusta a eficiência energética (km/l ou km/kWh) com base no impacto da altimetria.

    Se impacto for positivo (+15% de consumo de combustível):
        Eficiência cai: km_por_unidade diminui.
    Se impacto for negativo (-12% de consumo / descida favorável):
        Eficiência sobe: km_por_unidade aumenta.
    """
    if impacto_consumo_pct == 0.0:
        return round(consumo_base, 2)

    # Para veículos elétricos (EV), descidas regeneram até 25% a mais de energia
    fator_impacto = impacto_consumo_pct
    if tipo_veiculo == "eletrico" and impacto_consumo_pct < 0:
        fator_impacto = impacto_consumo_pct * 1.25  # Mais eficiente na regeneração

    multiplicador_litros_ou_kwh = 1.0 + (fator_impacto / 100.0)
    # Eficiência em km/unidade é o inverso da quantidade gasta
    consumo_ajustado = consumo_base / multiplicador_litros_ou_kwh
    return round(max(0.5, consumo_ajustado), 2)
