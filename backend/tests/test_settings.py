"""Testes automatizados para o módulo de configuração centralizada com Pydantic-Settings.

Valida:
1. Valores padrão, tipagem e carregamento declarativo das configurações.
2. Validação de intervalos estritos (porta TCP, tamanho mínimo de chaves secretas).
3. Resolução de aliases de variáveis de ambiente (GEMINI_API_KEY, CORS_ORIGINS).
4. Sanitização defensiva de origens CORS (eliminação de wildcards e espaçamentos).
5. Métodos utilitários de ambiente e compatibilidade retroativa com código legado.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from app.core import config
from app.core.config import (
    ESTADOS_BRASIL,
    Settings,
    settings,
)
from pydantic import ValidationError


class TestSettingsPydantic:
    """Suíte de testes de integridade para a classe Settings (BaseSettings)."""

    def test_settings_singleton_e_valores_padrao(self) -> None:
        """Verifica se a instância singleton de configurações possui valores padrão saudáveis."""
        assert isinstance(settings, Settings)
        assert settings.app_name == "Guia do Turista Inteligente - API REST"
        assert settings.app_version == "2.0.0"
        assert settings.port == 8001
        assert isinstance(settings.base_dir, Path)
        assert isinstance(settings.viagens_file, Path)
        assert len(settings.secret_key) >= 16
        assert len(settings.sistema_api_key) >= 8

    def test_validacao_porta_tcp_intervalo_invalido(self) -> None:
        """Garante que portas TCP fora do intervalo de 1 a 65535 lancem ValidationError."""
        # Porta superior a 65535
        with pytest.raises(ValidationError) as exc_info:
            Settings(port=70000)
        assert "port" in str(exc_info.value)

        # Porta inferior a 1
        with pytest.raises(ValidationError) as exc_info_zero:
            Settings(port=0)
        assert "port" in str(exc_info_zero.value)

    def test_validacao_tamanho_minimo_secret_keys(self) -> None:
        """Garante que chaves secretas inseguras ou muito curtas sejam rejeitadas na inicialização."""
        with pytest.raises(ValidationError) as exc_secret:
            Settings(secret_key="curta")
        assert "secret_key" in str(exc_secret.value)

        with pytest.raises(ValidationError) as exc_sistema:
            Settings(sistema_api_key="123")
        assert "sistema_api_key" in str(exc_sistema.value)

    def test_resolucao_aliases_variaveis_ambiente(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Verifica se aliases canônicos como GEMINI_API_KEY e CORS_ORIGINS são mapeados corretamente."""
        monkeypatch.setenv("GEMINI_API_KEY", "chave-gemini-via-alias-teste-12345")
        monkeypatch.setenv("CORS_ORIGINS", "https://turista.exemplo.com.br,https://app.turista.com")
        monkeypatch.setenv("PORT", "9090")

        instancia = Settings()
        assert instancia.gemini_key == "chave-gemini-via-alias-teste-12345"
        assert instancia.port == 9090
        assert "https://turista.exemplo.com.br" in instancia.obter_origens_cors()
        assert "https://app.turista.com" in instancia.obter_origens_cors()

    def test_obter_origens_cors_fallback_e_sanitizacao(self) -> None:
        """Testa o comportamento de higienização de CORS, eliminando wildcards perigosos."""
        # Caso 1: Sem origens configuradas -> Fallback para localhost/127.0.0.1
        cfg_padrao = Settings(allowed_origins_raw="")
        origens_padrao = cfg_padrao.obter_origens_cors()
        assert "http://localhost:3000" in origens_padrao
        assert "http://localhost:5173" in origens_padrao

        # Caso 2: Tentativa de injetar wildcard "*" permissivo -> Deve descartar "*"
        cfg_wildcard = Settings(
            allowed_origins_raw="*, https://seguro.com.br,   http://localhost:8080   "
        )
        origens_sanitizadas = cfg_wildcard.obter_origens_cors()
        assert "*" not in origens_sanitizadas
        assert "https://seguro.com.br" in origens_sanitizadas
        assert "http://localhost:8080" in origens_sanitizadas

    def test_deteccao_ambiente_producao(self) -> None:
        """Testa a checagem booleana de ambiente de produção (e_producao)."""
        cfg_dev = Settings(environment="development")
        assert cfg_dev.e_producao() is False

        cfg_staging = Settings(environment="staging")
        assert cfg_staging.e_producao() is False

        cfg_prod = Settings(environment="production")
        assert cfg_prod.e_producao() is True

        cfg_prod_curto = Settings(environment="PROD")
        assert cfg_prod_curto.e_producao() is True

    def test_compatibilidade_retroativa_constantes_exportadas(self) -> None:
        """Garante que constantes históricas do módulo config permaneçam acessíveis."""
        assert config.PORT == settings.port
        assert config.SECRET_KEY == settings.secret_key
        assert config.SISTEMA_API_KEY == settings.sistema_api_key
        assert config.DATA_DIR == settings.data_dir
        assert config.VIAGENS_FILE == settings.viagens_file
        assert isinstance(ESTADOS_BRASIL, dict)
        assert ESTADOS_BRASIL["PI"] == "Piauí"
        assert ESTADOS_BRASIL["SP"] == "São Paulo"
        assert hasattr(config, "ANP_PRECOS_BASE_URL")
