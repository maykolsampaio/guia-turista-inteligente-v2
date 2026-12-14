"""gpx_service.py.

================
Serviço de geração de arquivos GPX (GPS Exchange Format 1.1) para exportação de rotas rodoviárias.
Permite aos viajantes importar traçados, pontos de parada e altimetria em dispositivos GPS
físicos (Garmin) e aplicativos de navegação (Strava, OsmAnd, Wikiloc, Google Earth).
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


def gerar_xml_gpx(
    origem: str,
    destino: str,
    geometria: list[list[float]],
    paradas: list[dict[str, Any]] | None = None,
    altitudes: list[float] | None = None,
    distancia_km: float | None = None,
) -> str:
    """Gera uma string XML compatível com o padrão GPX 1.1 da TopoGrafix.

    Args:
        origem: Nome ou endereço da origem da viagem.
        destino: Nome ou endereço do destino da viagem.
        geometria: Lista de pares [latitude, longitude] representando a polyline da rota.
        paradas: Lista opcional de dicionários com dados de postos ou paradas estratégicas.
        altitudes: Lista opcional de altitudes em metros para enriquecer os trackpoints.
        distancia_km: Distância total da rota em km (opcional para metadados).

    Returns:
        String contendo o documento XML completo com declaração e encoding UTF-8.
    """
    agora_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    titulo_rota = f"Roteiro {origem} para {destino}"

    # Elemento raiz <gpx>
    gpx = ET.Element(
        "gpx",
        {
            "version": "1.1",
            "creator": "Guia do Turista Inteligente (FastAPI + React)",
            "xmlns": "http://www.topografix.com/GPX/1/1",
            "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
            "xsi:schemaLocation": "http://www.topografix.com/GPX/1/1 http://www.topografix.com/GPX/1/1/gpx.xsd",
        },
    )

    # <metadata>
    metadata = ET.SubElement(gpx, "metadata")
    meta_name = ET.SubElement(metadata, "name")
    meta_name.text = titulo_rota

    meta_desc = ET.SubElement(metadata, "desc")
    desc_extra = f" (Distância: {distancia_km:.1f} km)" if distancia_km else ""
    meta_desc.text = f"Traçado rodoviário planejado pelo Guia do Turista Inteligente: {origem} até {destino}{desc_extra}."

    meta_time = ET.SubElement(metadata, "time")
    meta_time.text = agora_iso

    # Waypoints: Origem (se houver geometria)
    if geometria and len(geometria) >= 1:
        wpt_origem = ET.SubElement(
            gpx,
            "wpt",
            {"lat": f"{geometria[0][0]:.6f}", "lon": f"{geometria[0][1]:.6f}"},
        )
        wpt_o_name = ET.SubElement(wpt_origem, "name")
        wpt_o_name.text = f"Partida: {origem}"
        wpt_o_desc = ET.SubElement(wpt_origem, "desc")
        wpt_o_desc.text = f"Ponto de início da rota em {origem}"
        wpt_o_sym = ET.SubElement(wpt_origem, "sym")
        wpt_o_sym.text = "Flag, Green"

    # Waypoints: Paradas de Abastecimento / Autonomia (se fornecidas)
    if paradas:
        for idx, parada in enumerate(paradas, start=1):
            coords = parada.get("coordenadas") or {}
            lat = coords.get("lat") or parada.get("lat")
            lon = coords.get("lon") or parada.get("lon")
            if lat is not None and lon is not None:
                nome_parada = parada.get("nome") or f"Parada {idx}"
                wpt_p = ET.SubElement(
                    gpx,
                    "wpt",
                    {"lat": f"{float(lat):.6f}", "lon": f"{float(lon):.6f}"},
                )
                wpt_p_name = ET.SubElement(wpt_p, "name")
                wpt_p_name.text = f"🛑 Parada #{idx}: {nome_parada}"
                wpt_p_desc = ET.SubElement(wpt_p, "desc")
                desc_p = (
                    f"{parada.get('bandeira', 'Posto')} - "
                    f"km {parada.get('km_na_rota', 0):.0f} da rota"
                )
                if parada.get("tipo") == "eletroposto":
                    desc_p += f" | {parada.get('potencia_kw', 50)} kW"
                wpt_p_desc.text = desc_p
                wpt_p_sym = ET.SubElement(wpt_p, "sym")
                wpt_p_sym.text = "Gas Station"

    # Waypoints: Destino (se houver geometria)
    if geometria and len(geometria) >= 2:
        wpt_destino = ET.SubElement(
            gpx,
            "wpt",
            {"lat": f"{geometria[-1][0]:.6f}", "lon": f"{geometria[-1][1]:.6f}"},
        )
        wpt_d_name = ET.SubElement(wpt_destino, "name")
        wpt_d_name.text = f"Chegada: {destino}"
        wpt_d_desc = ET.SubElement(wpt_destino, "desc")
        wpt_d_desc.text = f"Ponto final da rota em {destino}"
        wpt_d_sym = ET.SubElement(wpt_destino, "sym")
        wpt_d_sym.text = "Flag, Red"

    # Track: <trk> com <trkseg> e os pontos da rota
    if geometria:
        trk = ET.SubElement(gpx, "trk")
        trk_name = ET.SubElement(trk, "name")
        trk_name.text = titulo_rota

        trk_type = ET.SubElement(trk, "type")
        trk_type.text = "Driving"

        trkseg = ET.SubElement(trk, "trkseg")

        alt_list = (
            altitudes if (altitudes is not None and len(altitudes) == len(geometria)) else None
        )

        for i, ponto in enumerate(geometria):
            if len(ponto) >= 2:
                lat, lon = ponto[0], ponto[1]
                trkpt = ET.SubElement(
                    trkseg,
                    "trkpt",
                    {"lat": f"{float(lat):.6f}", "lon": f"{float(lon):.6f}"},
                )
                if alt_list is not None and alt_list[i] is not None:
                    ele = ET.SubElement(trkpt, "ele")
                    ele.text = f"{float(alt_list[i]):.1f}"
                elif len(ponto) >= 3 and ponto[2] is not None:
                    ele = ET.SubElement(trkpt, "ele")
                    ele.text = f"{float(ponto[2]):.1f}"

    # Serialização com indentação (Python 3.9+)
    ET.indent(gpx, space="  ", level=0)
    xml_corpo = ET.tostring(gpx, encoding="utf-8", xml_declaration=True).decode("utf-8")
    return xml_corpo
