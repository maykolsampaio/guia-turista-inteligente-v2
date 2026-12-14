"""Serviços assíncronos de Geocodificação e Previsão Meteorológica (Open-Meteo)."""

import logging
import re
import unicodedata
from typing import Any

import httpx
from app.core.cache import SEMAFORO_CLIMA, SEMAFORO_GEOCODING, cached_async
from app.core.circuit_breaker import CIRCUIT_BREAKER_CLIMA, CIRCUIT_BREAKER_GEO
from app.core.config import ESTADOS_BRASIL

logger = logging.getLogger(__name__)


def _normalizar_chave(texto: str) -> str:
    """Remove acentos e converte para minúsculas para busca resiliente."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


# Catálogo local de coordenadas de fallback (garante funcionamento offline e resiliência)
COORDENADAS_FALLBACK_BRASIL: dict[tuple[str, str], tuple[float, float, str]] = {
    # Piauí e Destinos da Rota das Emoções
    ("piripiri", "pi"): (-4.2733, -41.7769, "Piripiri - PI"),
    ("pedro ii", "pi"): (-4.4258, -41.4586, "Pedro II - PI"),
    ("ubajara", "ce"): (-3.8569, -40.9236, "Ubajara - CE"),
    ("parnaiba", "pi"): (-2.9039, -41.7767, "Parnaíba - PI"),
    ("barra grande", "pi"): (-2.9133, -41.3533, "Barra Grande - PI"),
    ("cajueiro da praia", "pi"): (-2.9286, -41.3344, "Cajueiro da Praia - PI"),
    ("luis correia", "pi"): (-2.8794, -41.6669, "Luís Correia - PI"),
    ("teresina", "pi"): (-5.0919, -42.8034, "Teresina - PI"),
    ("campo maior", "pi"): (-4.8278, -42.1694, "Campo Maior - PI"),
    ("floriano", "pi"): (-6.7669, -43.0225, "Floriano - PI"),
    ("picos", "pi"): (-7.0772, -41.4669, "Picos - PI"),
    ("sao raimundo nonato", "pi"): (-9.0150, -42.6992, "São Raimundo Nonato - PI"),
    ("jericoacoara", "ce"): (-2.7958, -40.5139, "Jericoacoara - CE"),
    ("jijoca de jericoacoara", "ce"): (-2.7958, -40.5139, "Jijoca de Jericoacoara - CE"),
    ("barreirinhas", "ma"): (-2.7486, -42.8272, "Barreirinhas - MA"),
    ("sao luis", "ma"): (-2.5307, -44.3068, "São Luís - MA"),
    ("fortaleza", "ce"): (-3.7172, -38.5434, "Fortaleza - CE"),
    ("sobral", "ce"): (-3.6881, -40.3497, "Sobral - CE"),
    ("guaramiranga", "ce"): (-4.2636, -38.9325, "Guaramiranga - CE"),
    ("canoa quebrada", "ce"): (-4.5278, -37.7033, "Canoa Quebrada - CE"),
    ("juazeiro do norte", "ce"): (-7.2133, -39.3150, "Juazeiro do Norte - CE"),
    # Demais Capitais e Polos do Nordeste
    ("natal", "rn"): (-5.7945, -35.2110, "Natal - RN"),
    ("pipa", "rn"): (-6.2300, -35.0500, "Pipa - RN"),
    ("joao pessoa", "pb"): (-7.1195, -34.8450, "João Pessoa - PB"),
    ("recife", "pe"): (-8.0476, -34.8770, "Recife - PE"),
    ("olinda", "pe"): (-8.0089, -34.8553, "Olinda - PE"),
    ("porto de galinhas", "pe"): (-8.5066, -35.0028, "Porto de Galinhas - PE"),
    ("maceio", "al"): (-9.6658, -35.7353, "Maceió - AL"),
    ("maragogi", "al"): (-9.0122, -35.2217, "Maragogi - AL"),
    ("aracaju", "se"): (-10.9472, -37.0731, "Aracaju - SE"),
    ("salvador", "ba"): (-12.9714, -38.5014, "Salvador - BA"),
    ("morro de sao paulo", "ba"): (-13.3822, -38.9142, "Morro de São Paulo - BA"),
    ("lencois", "ba"): (-12.5636, -41.3897, "Lençóis - BA"),
    ("porto seguro", "ba"): (-16.4498, -39.0647, "Porto Seguro - BA"),
    # Sudeste
    ("sao paulo", "sp"): (-23.5505, -46.6333, "São Paulo - SP"),
    ("campos do jordao", "sp"): (-22.7394, -45.5913, "Campos do Jordão - SP"),
    ("ubatuba", "sp"): (-23.4332, -45.0834, "Ubatuba - SP"),
    ("santos", "sp"): (-23.9608, -46.3336, "Santos - SP"),
    ("campinas", "sp"): (-22.9056, -47.0608, "Campinas - SP"),
    ("rio de janeiro", "rj"): (-22.9068, -43.1729, "Rio de Janeiro - RJ"),
    ("paraty", "rj"): (-23.2178, -44.7131, "Paraty - RJ"),
    ("petropolis", "rj"): (-22.5049, -43.1798, "Petrópolis - RJ"),
    ("arraial do cabo", "rj"): (-22.9661, -42.0278, "Arraial do Cabo - RJ"),
    ("buzios", "rj"): (-22.7562, -41.8885, "Armação dos Búzios - RJ"),
    ("armacao dos buzios", "rj"): (-22.7562, -41.8885, "Armação dos Búzios - RJ"),
    ("ouro preto", "mg"): (-20.3856, -43.5035, "Ouro Preto - MG"),
    ("tiradentes", "mg"): (-21.1106, -44.1786, "Tiradentes - MG"),
    ("belo horizonte", "mg"): (-19.9167, -43.9345, "Belo Horizonte - MG"),
    ("capitolio", "mg"): (-20.6147, -46.0503, "Capitólio - MG"),
    # Sul
    ("curitiba", "pr"): (-25.4290, -49.2671, "Curitiba - PR"),
    ("foz do iguacu", "pr"): (-25.5469, -54.5882, "Foz do Iguaçu - PR"),
    ("florianopolis", "sc"): (-27.5954, -48.5480, "Florianópolis - SC"),
    ("balneario camboriu", "sc"): (-26.9926, -48.6353, "Balneário Camboriú - SC"),
    ("gramado", "rs"): (-29.3746, -50.8764, "Gramado - RS"),
    ("canela", "rs"): (-29.3653, -50.8094, "Canela - RS"),
    ("porto alegre", "rs"): (-30.0346, -51.2177, "Porto Alegre - RS"),
    # Centro-Oeste e Norte
    ("brasilia", "df"): (-15.7975, -47.8919, "Brasília - DF"),
    ("pirenopolis", "go"): (-15.8525, -48.9592, "Pirenópolis - GO"),
    ("caldas novas", "go"): (-17.7444, -48.6253, "Caldas Novas - GO"),
    ("goiania", "go"): (-16.6869, -49.2648, "Goiânia - GO"),
    ("alto paraiso de goias", "go"): (-14.1331, -47.5147, "Alto Paraíso de Goiás - GO"),
    ("bonito", "ms"): (-21.1256, -56.4822, "Bonito - MS"),
    ("campo grande", "ms"): (-20.4697, -54.6201, "Campo Grande - MS"),
    ("cuiaba", "mt"): (-15.6010, -56.0974, "Cuiabá - MT"),
    ("jalapao", "to"): (-10.5408, -46.4217, "Jalapão - TO"),
    ("palmas", "to"): (-10.2491, -48.3243, "Palmas - TO"),
    ("belem", "pa"): (-1.4558, -48.4902, "Belém - PA"),
    ("manaus", "am"): (-3.1190, -60.0217, "Manaus - AM"),
}


def obter_sigla_uf(admin1: str, uf_informada: str = "") -> str:
    """Converte o nome do estado para sigla canônica de 2 letras."""
    if admin1:
        admin1_norm = admin1.strip().lower()
        for sigla, nome in ESTADOS_BRASIL.items():
            if sigla.lower() == admin1_norm or nome.lower() == admin1_norm:
                return sigla
        for sigla, nome in ESTADOS_BRASIL.items():
            if nome.lower() in admin1_norm or admin1_norm in nome.lower():
                return sigla

    uf_cand = uf_informada.strip().upper()
    if uf_cand in ESTADOS_BRASIL:
        return uf_cand

    return uf_cand if uf_cand else admin1.strip()


@cached_async(ttl_segundos=86400.0, prefixo="geocoding")
async def buscar_coordenadas_async(
    client: httpx.AsyncClient, cidade: str, uf: str = ""
) -> tuple[float, float, str]:
    """Obtém (latitude, longitude, nome_formatado) de forma assíncrona e resiliente via Open-Meteo Geocoding com fallback."""
    termo = cidade.strip()
    if not termo:
        return 0.0, 0.0, ""

    uf_alvo = uf.strip().upper()

    # 1. Higieniza o termo da cidade removendo separadores de estado acidentais (ex: "Piripiri - PI" -> "Piripiri")
    if any(sep in termo for sep in [" - ", "-", "/", ","]):
        partes = [p.strip() for p in re.split(r"[-/,]", termo) if p.strip()]
        if len(partes) >= 2:
            termo = partes[0]
            possivel_uf = partes[1].upper().strip()
            if not uf_alvo and possivel_uf in ESTADOS_BRASIL:
                uf_alvo = possivel_uf
            elif not uf_alvo:
                for sigla_cand, nome_est in ESTADOS_BRASIL.items():
                    if _normalizar_chave(possivel_uf) == _normalizar_chave(nome_est):
                        uf_alvo = sigla_cand
                        break

    # Remove anotações entre parênteses como "Ubajara (CE)"
    termo = re.sub(r"\s*\([A-Za-z\s]+\)\s*$", "", termo).strip()

    nome_estado = ESTADOS_BRASIL.get(uf_alvo, "").lower()
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {
        "name": termo,
        "count": 10,
        "country_codes": "BR",
        "language": "pt",
        "format": "json",
    }

    # 2. Tenta Open-Meteo Geocoding com proteção de Circuit Breaker e semáforo
    async def _consultar_geocoding_remoto() -> tuple[float, float, str] | None:
        async with SEMAFORO_GEOCODING:
            resp = await client.get(url, params=params, timeout=5.0)
            resp.raise_for_status()
            resultados = resp.json().get("results", [])
            if resultados:
                item = resultados[0]
                if nome_estado:
                    for r in resultados:
                        if nome_estado in str(r.get("admin1", "")).lower():
                            item = r
                            break

                admin1 = str(item.get("admin1", "")).strip()
                sigla_uf = obter_sigla_uf(admin1, uf_alvo)
                sufixo_uf = f" - {sigla_uf}" if sigla_uf else ""
                nome_formatado = f"{item['name']}{sufixo_uf}"
                return float(item["latitude"]), float(item["longitude"]), nome_formatado
        return None

    try:
        resultado_geo = await CIRCUIT_BREAKER_GEO.executar(
            _consultar_geocoding_remoto, fallback_func=lambda: None
        )
        if resultado_geo:
            return resultado_geo
    except Exception as exc:
        logger.warning(
            "Geocodificação Open-Meteo falhou para '%s' (%s): %s. Recorrendo a fallbacks.",
            termo,
            uf_alvo,
            exc,
        )

    # 3. Fallback Determinístico Local: Catálogo Canônico de Coordenadas do Brasil
    chave_com_uf = (_normalizar_chave(termo), uf_alvo.lower())
    if chave_com_uf in COORDENADAS_FALLBACK_BRASIL:
        lat, lon, nome_f = COORDENADAS_FALLBACK_BRASIL[chave_com_uf]
        return lat, lon, nome_f

    # Tenta apenas pelo nome da cidade se UF não estiver no par exato
    cidade_norm = _normalizar_chave(termo)
    for (cid_k, uf_k), (lat, lon, nome_f) in COORDENADAS_FALLBACK_BRASIL.items():
        if cid_k == cidade_norm:
            sufixo = f" - {uf_alvo}" if uf_alvo else f" - {uf_k.upper()}"
            return lat, lon, f"{termo.title()}{sufixo}"

    # 4. Fallback Secundário via OpenStreetMap Nominatim
    try:
        query_nom = f"{termo}, {uf_alvo}, Brasil" if uf_alvo else f"{termo}, Brasil"
        url_nom = "https://nominatim.openstreetmap.org/search"
        async with SEMAFORO_GEOCODING:
            resp_nom = await client.get(
                url_nom,
                params={"q": query_nom, "format": "json", "limit": 1, "countrycodes": "br"},
                headers={"User-Agent": "GuiaTuristaInteligente/2.0"},
                timeout=3.5,
            )
            if resp_nom.status_code == 200:
                dados_nom = resp_nom.json()
                if dados_nom:
                    first = dados_nom[0]
                    lat = float(first["lat"])
                    lon = float(first["lon"])
                    sufixo_uf = f" - {uf_alvo}" if uf_alvo else ""
                    return lat, lon, f"{termo.title()}{sufixo_uf}"
    except Exception as exc:
        logger.warning("Fallback Nominatim falhou para '%s': %s", termo, exc)

    sufixo_uf = f" - {uf_alvo}" if uf_alvo else ""
    return 0.0, 0.0, f"{termo.title()}{sufixo_uf}"


@cached_async(ttl_segundos=900.0, prefixo="clima")
async def obter_clima_async(client: httpx.AsyncClient, lat: float, lon: float) -> dict[str, Any]:
    """Consulta condições meteorológicas atuais via Open-Meteo Forecast com cache de 15 minutos."""
    if lat == 0.0 and lon == 0.0:
        return {
            "temperatura": "N/D",
            "condicao": "Localização não identificada",
            "icone": "❓",
            "vento": "N/D",
            "umidade": "N/D",
            "sensacao": "N/D",
            "status": "erro_coordenadas",
        }

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": [
            "temperature_2m",
            "relative_humidity_2m",
            "apparent_temperature",
            "weather_code",
            "wind_speed_10m",
        ],
        "timezone": "auto",
    }

    def _fallback_clima() -> dict[str, Any]:
        return {
            "temperatura": "N/D",
            "condicao": "Serviço indisponível",
            "icone": "☁️",
            "vento": "N/D",
            "umidade": "N/D",
            "sensacao": "N/D",
            "status": "erro_timeout",
        }

    async def _consultar_clima_remoto() -> dict[str, Any]:
        async with SEMAFORO_CLIMA:
            resp = await client.get(url, params=params, timeout=5.0)
            resp.raise_for_status()
            dados = resp.json().get("current", {})
            temp = dados.get("temperature_2m", "N/D")
            umid = dados.get("relative_humidity_2m", "N/D")
            sens = dados.get("apparent_temperature", "N/D")
            vento = dados.get("wind_speed_10m", "N/D")
            code = dados.get("weather_code", 0)

            # Mapeamento WMO
            if code == 0:
                cond, icone = "Céu Limpo", "☀️"
            elif code in [1, 2, 3]:
                cond, icone = "Parcialmente Nublado", "⛅"
            elif code in [45, 48]:
                cond, icone = "Nevoeiro", "🌫️"
            elif code in [51, 53, 55, 61, 63, 65]:
                cond, icone = "Chuva", "🌧️"
            elif code in [80, 81, 82]:
                cond, icone = "Pancadas de Chuva", "🌦️"
            elif code in [95, 96, 99]:
                cond, icone = "Tempestade", "⛈️"
            else:
                cond, icone = "Nublado", "☁️"

            return {
                "temperatura": f"{temp}°C" if temp != "N/D" else "N/D",
                "condicao": cond,
                "icone": icone,
                "vento": f"{vento} km/h" if vento != "N/D" else "N/D",
                "umidade": f"{umid}%" if umid != "N/D" else "N/D",
                "sensacao": f"{sens}°C" if sens != "N/D" else "N/D",
                "status": "sucesso",
            }

    try:
        return await CIRCUIT_BREAKER_CLIMA.executar(
            _consultar_clima_remoto, fallback_func=_fallback_clima
        )
    except Exception as exc:
        logger.warning("Falha na consulta climática Open-Meteo (%s, %s): %s", lat, lon, exc)
        return _fallback_clima()
