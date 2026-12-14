"""Configurações, fixtures globais e mocks do pytest para o ecossistema de testes do backend.

Garante:
1. Sandbox isolada para persistência (tmp_path), impedindo mutação dos dados de produção.
2. Fixtures reutilizáveis para TestClient com lifespan ativo.
3. Mocks padronizados e determinísticos para serviços externos (OSRM, Open-Meteo, Overpass, Gemini).
4. Fixtures de autenticação HMAC e autorização de papéis.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Generator
from unittest.mock import AsyncMock, patch

import pytest
from app.core.config import PONTOS_FILE, VIAGENS_FILE
from app.core.dependencies import gerar_token_sessao_hmac
from app.main import app
from fastapi.testclient import TestClient


# ─── 1. Fixture de Sandbox de Armazenamento (Autouse) ─────────────────────────
@pytest.fixture(autouse=True)
def sandbox_armazenamento(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Path, None, None]:
    """Redireciona todo o armazenamento JSON e locks para uma sandbox temporária isolada por teste."""
    sandbox_data_dir = tmp_path / "data"
    sandbox_data_dir.mkdir(parents=True, exist_ok=True)

    sandbox_viagens = sandbox_data_dir / "viagens.json"
    sandbox_pontos = sandbox_data_dir / "pontos.json"

    # Copia os dados iniciais reais como semente de teste sem mutação do repositório
    if VIAGENS_FILE.exists():
        shutil.copy2(VIAGENS_FILE, sandbox_viagens)
    else:
        sandbox_viagens.write_text(json.dumps({"usuarios": {}}), encoding="utf-8")

    if PONTOS_FILE.exists():
        shutil.copy2(PONTOS_FILE, sandbox_pontos)
    else:
        sandbox_pontos.write_text(json.dumps({}), encoding="utf-8")

    # Aplica monkeypatch em todas as referências dos módulos de persistência
    monkeypatch.setattr("app.core.config.DATA_DIR", sandbox_data_dir)
    monkeypatch.setattr("app.core.config.VIAGENS_FILE", sandbox_viagens)
    monkeypatch.setattr("app.core.config.PONTOS_FILE", sandbox_pontos)

    monkeypatch.setattr("app.core.config.settings.data_dir", sandbox_data_dir)
    monkeypatch.setattr("app.core.config.settings.viagens_file", sandbox_viagens)
    monkeypatch.setattr("app.core.config.settings.pontos_file", sandbox_pontos)

    monkeypatch.setattr("app.services.storage_service.DATA_DIR", sandbox_data_dir)
    monkeypatch.setattr("app.services.storage_service.VIAGENS_FILE", sandbox_viagens)
    monkeypatch.setattr("app.services.storage_service.PONTOS_FILE", sandbox_pontos)

    monkeypatch.setattr("app.main.DATA_DIR", sandbox_data_dir)
    monkeypatch.setattr("app.main.VIAGENS_FILE", sandbox_viagens)

    yield sandbox_data_dir


# ─── 2. Fixture do TestClient com Lifespan Ativo ──────────────────────────────
@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Instância de TestClient executada sob o contexto gerenciado do lifespan."""
    with TestClient(app) as test_client:
        yield test_client


# ─── 3. Fixtures de Autenticação e Autorização ────────────────────────────────
@pytest.fixture
def token_visitante() -> str:
    """Gera um token de sessão HMAC válido para perfil de visitante."""
    return gerar_token_sessao_hmac("visitante-mock-testes", e_visitante=True)


@pytest.fixture
def token_usuario() -> str:
    """Gera um token de sessão HMAC válido para usuário comum autenticado."""
    return gerar_token_sessao_hmac("usuario-mock-corporativo", e_visitante=False)


@pytest.fixture
def headers_visitante(token_visitante: str) -> dict[str, str]:
    """Cabeçalhos HTTP padrão com Bearer token para visitante."""
    return {
        "Authorization": f"Bearer {token_visitante}",
        "X-User-Id": "visitante-mock-testes",
        "X-Request-ID": "test-req-visitante-001",
    }


@pytest.fixture
def headers_usuario(token_usuario: str) -> dict[str, str]:
    """Cabeçalhos HTTP padrão com Bearer token para usuário autenticado."""
    return {
        "Authorization": f"Bearer {token_usuario}",
        "X-User-Id": "usuario-mock-corporativo",
        "X-Request-ID": "test-req-usuario-001",
    }


# ─── 4. Payloads Canônicos de Simulação de Mocks ──────────────────────────────
MOCK_COORDENADAS_TERESINA = (-5.0892, -42.8016, "Teresina, Piauí, Brasil")
MOCK_COORDENADAS_PARNAIBA = (-2.9038, -41.7772, "Parnaíba, Piauí, Brasil")

MOCK_PAYLOAD_CLIMA: dict[str, Any] = {
    "temperatura": 28.5,
    "descricao": "Parcialmente Nublado",
    "icone": "02d",
    "umidade": 65,
    "vento_kmh": 14.2,
    "sensacao_termica": 30.1,
}

MOCK_PAYLOAD_OSRM: dict[str, Any] = {
    "distancia_km": 338.4,
    "duracao_formatada": "4h 45min",
    "duracao_minutos": 285,
    "duracao_segundos": 17100.0,
    "polilinha_geo": [
        [-5.0892, -42.8016],
        [-4.5000, -42.5000],
        [-3.8000, -42.0000],
        [-2.9038, -41.7772],
    ],
    "status": "sucesso",
    "provedor": "osrm",
}

MOCK_PAYLOAD_OVERPASS_POSTOS: list[dict[str, Any]] = [
    {
        "id": 101,
        "nome": "Posto Ipiranga Rota Norte",
        "marca": "Ipiranga",
        "lat": -4.5000,
        "lon": -42.5000,
        "tipo": "combustivel",
        "combustiveis": ["gasolina", "etanol", "diesel"],
        "preco_estimado": 5.90,
    },
    {
        "id": 102,
        "nome": "Posto Petrobras BR Litoral",
        "marca": "Petrobras",
        "lat": -3.8000,
        "lon": -42.0000,
        "tipo": "combustivel",
        "combustiveis": ["gasolina", "diesel"],
        "preco_estimado": 5.85,
    },
]

MOCK_PAYLOAD_CARREGADORES_EV: list[dict[str, Any]] = [
    {
        "id": 201,
        "nome": "Eletroposto Shell Recharge",
        "operador": "Raízen / Shell",
        "lat": -4.5100,
        "lon": -42.5100,
        "potencia_kw": 50.0,
        "conectores": ["CCS2", "Type 2"],
        "disponibilidade": "operacional",
    }
]


MOCK_PAYLOAD_PLANO_ABASTECIMENTO: dict[str, Any] = {
    "precisa_abastecer": True,
    "total_paradas": 1,
    "paradas": [
        {
            "ordem": 1,
            "tipo": "combustivel",
            "nome": "Posto Ipiranga Rota Norte",
            "lat": -4.5000,
            "lon": -42.5000,
            "km_rota": 150.0,
            "distancia_acumulada_str": "150 km",
            "nivel_estimado_chegada_pct": 25.0,
            "quantidade_sugerida": "35 L",
            "unidade_energia": "litros",
            "tempo_estimado_parada_min": 15,
            "custo_estimado_parada": 206.50,
            "motivo_sugestao": "Autonomia restante abaixo da margem de segurança (25%).",
            "endereco": "BR-343, km 150",
            "brand": "Ipiranga",
            "combustiveis": ["gasolina", "etanol", "diesel"],
            "tomadas": None,
            "tensao": None,
            "rede": None,
        }
    ],
    "resumo_custo_total": 206.50,
    "tempo_total_paradas_min": 15,
}


# ─── 5. Fixtures de Mocks para Orquestração ───────────────────────────────────
@pytest.fixture
def mock_servicos_externos():
    """Mock determinístico global para todas as chamadas externas de rede HTTP."""
    with (
        patch(
            "app.services.clima_service.buscar_coordenadas_async",
            new_callable=AsyncMock,
        ) as mock_coords,
        patch(
            "app.services.clima_service.obter_clima_async",
            new_callable=AsyncMock,
        ) as mock_clima,
        patch(
            "app.routers.roteiros.calcular_rota_osrm_async",
            new_callable=AsyncMock,
        ) as mock_osrm,
        patch(
            "app.services.gemini_service.gerar_guia_ia_async",
            new_callable=AsyncMock,
        ) as mock_gemini,
        patch(
            "app.services.postos_service.buscar_postos_na_rota",
            new_callable=AsyncMock,
        ) as mock_postos,
        patch(
            "app.services.postos_service.sugerir_abastecimento_por_autonomia",
            new_callable=AsyncMock,
        ) as mock_abastecimento,
    ):
        mock_coords.side_effect = lambda client, cidade, uf: (
            MOCK_COORDENADAS_TERESINA if "teresina" in cidade.lower() else MOCK_COORDENADAS_PARNAIBA
        )
        mock_clima.return_value = MOCK_PAYLOAD_CLIMA
        mock_osrm.return_value = MOCK_PAYLOAD_OSRM
        mock_gemini.return_value = (
            "Roteiro exclusivo gerado com sucesso pelo modelo mock Gemini.",
            {"status": "sucesso", "origem": "mock_testes"},
        )
        mock_postos.return_value = MOCK_PAYLOAD_OVERPASS_POSTOS
        mock_abastecimento.return_value = MOCK_PAYLOAD_PLANO_ABASTECIMENTO

        yield {
            "mock_coords": mock_coords,
            "mock_clima": mock_clima,
            "mock_osrm": mock_osrm,
            "mock_gemini": mock_gemini,
            "mock_postos": mock_postos,
            "mock_abastecimento": mock_abastecimento,
        }
