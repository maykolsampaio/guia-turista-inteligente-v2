"""Módulo de Resiliência: Padrão Circuit Breaker e Retentativas Assíncronas.

Implementa os estados canônicos CLOSED, OPEN e HALF_OPEN para isolar falhas de
serviços externos (OSRM, Open-Meteo, Nominatim, Overpass) e evitar o esgotamento
de conexões e bloqueio de workers assíncronos.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from enum import Enum
from typing import Any, TypeVar

import httpx

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CircuitState(str, Enum):
    """Estados canônicos de ciclo de vida do Circuit Breaker."""

    CLOSED = "CLOSED"  # Circuito fechado: requisições trafegam normalmente
    OPEN = "OPEN"  # Circuito aberto: falhas excederam limite, chamadas externas bloqueadas
    HALF_OPEN = "HALF_OPEN"  # Meio aberto: período de teste para validar recuperação


class CircuitBreakerOpenException(Exception):
    """Exceção levantada quando uma chamada é rejeitada por circuito aberto sem fallback."""

    def __init__(self, nome: str, tempo_restante: float):
        super().__init__(
            f"Circuit Breaker '{nome}' está ABERTO. Chamada externa evitada defensivamente. "
            f"Tempo restante de resfriamento: {tempo_restante:.1f}s."
        )
        self.nome = nome
        self.tempo_restante = tempo_restante


class CircuitBreaker:
    """Implementação assíncrona e thread-safe do padrão Circuit Breaker."""

    def __init__(
        self,
        nome: str,
        falhas_limite: int = 3,
        tempo_recuperacao_segundos: float = 20.0,
        excecoes_monitoradas: tuple[type[Exception], ...] | None = None,
    ):
        self.nome = nome
        self.falhas_limite = max(1, falhas_limite)
        self.tempo_recuperacao_segundos = max(0.05, float(tempo_recuperacao_segundos))
        self.excecoes_monitoradas = excecoes_monitoradas or (
            httpx.RequestError,
            httpx.TimeoutException,
            httpx.HTTPStatusError,
            TimeoutError,
            ConnectionError,
            asyncio.TimeoutError,
        )

        self._estado: CircuitState = CircuitState.CLOSED
        self._contador_falhas: int = 0
        self._ultimo_erro_timestamp: float = 0.0
        self._total_sucessos: int = 0
        self._total_falhas: int = 0
        self._total_rejeicoes: int = 0
        self._aberturas_circuito: int = 0
        self._lock = asyncio.Lock()

    @property
    def estado(self) -> CircuitState:
        """Verifica e atualiza o estado atual considerando janela de resfriamento."""
        if self._estado == CircuitState.OPEN:
            tempo_decorrido = time.time() - self._ultimo_erro_timestamp
            if tempo_decorrido >= self.tempo_recuperacao_segundos:
                return CircuitState.HALF_OPEN
        return self._estado

    async def executar(
        self,
        coro_func: Callable[..., Awaitable[T]],
        fallback_func: Callable[..., Awaitable[T] | T] | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Executa a corrotina sob a proteção do Circuit Breaker com fallback automático."""
        async with self._lock:
            estado_atual = self.estado

            if estado_atual == CircuitState.OPEN:
                self._total_rejeicoes += 1
                tempo_restante = max(
                    0.0,
                    self.tempo_recuperacao_segundos - (time.time() - self._ultimo_erro_timestamp),
                )
                logger.info(
                    "Circuit Breaker [%s] ABERTO. Bloqueando chamada externa. Restam %.1fs de cooldown.",
                    self.nome,
                    tempo_restante,
                )
                if fallback_func is not None:
                    res_fb = fallback_func(*args, **kwargs)
                    if asyncio.iscoroutine(res_fb):
                        return await res_fb
                    return res_fb  # type: ignore[return-value]
                raise CircuitBreakerOpenException(self.nome, tempo_restante)

            if estado_atual == CircuitState.HALF_OPEN:
                self._estado = CircuitState.HALF_OPEN
                logger.info(
                    "Circuit Breaker [%s] em HALF_OPEN. Testando recuperação do serviço remoto.",
                    self.nome,
                )

        # Executa chamada externa
        try:
            resultado = await coro_func(*args, **kwargs)
            await self._registrar_sucesso()
            return resultado
        except Exception as exc:
            if isinstance(exc, self.excecoes_monitoradas):
                await self._registrar_falha(exc)
                if fallback_func is not None:
                    res_fb = fallback_func(*args, **kwargs)
                    if asyncio.iscoroutine(res_fb):
                        return await res_fb
                    return res_fb  # type: ignore[return-value]
            raise

    async def _registrar_sucesso(self) -> None:
        """Registra sucesso na chamada e fecha o circuito se estiver em recuperação."""
        async with self._lock:
            self._total_sucessos += 1
            if self._estado in (CircuitState.HALF_OPEN, CircuitState.OPEN):
                logger.info(
                    "Circuit Breaker [%s] recuperado com sucesso. Transição para CLOSED.",
                    self.nome,
                )
            self._contador_falhas = 0
            self._estado = CircuitState.CLOSED

    async def _registrar_falha(self, exc: Exception) -> None:
        """Registra falha transitória ou permanente e avalia abertura do circuito."""
        async with self._lock:
            self._total_falhas += 1
            self._contador_falhas += 1
            self._ultimo_erro_timestamp = time.time()

            logger.warning(
                "Circuit Breaker [%s] registrou falha (%s). Consecutivas: %d/%d.",
                self.nome,
                type(exc).__name__,
                self._contador_falhas,
                self.falhas_limite,
            )

            if (
                self._contador_falhas >= self.falhas_limite
                or self._estado == CircuitState.HALF_OPEN
            ):
                if self._estado != CircuitState.OPEN:
                    self._aberturas_circuito += 1
                    logger.error(
                        "Circuit Breaker [%s] ABRIU! Protegendo sistema por %.1fs.",
                        self.nome,
                        self.tempo_recuperacao_segundos,
                    )
                self._estado = CircuitState.OPEN

    def obter_metricas(self) -> dict[str, Any]:
        """Retorna telemetria e diagnóstico do Circuit Breaker."""
        return {
            "nome": self.nome,
            "estado": self.estado.value,
            "falhas_consecutivas": self._contador_falhas,
            "falhas_limite": self.falhas_limite,
            "tempo_recuperacao_segundos": self.tempo_recuperacao_segundos,
            "total_sucessos": self._total_sucessos,
            "total_falhas": self._total_falhas,
            "total_rejeicoes": self._total_rejeicoes,
            "aberturas_circuito": self._aberturas_circuito,
            "esta_aberto": self.estado == CircuitState.OPEN,
        }

    def forcar_abertura(self) -> None:
        """Abre o circuito imediatamente para testes de degradação graciosa."""
        self._estado = CircuitState.OPEN
        self._ultimo_erro_timestamp = time.time()
        self._aberturas_circuito += 1

    def reset(self) -> None:
        """Restaura o estado inicial do Circuit Breaker."""
        self._estado = CircuitState.CLOSED
        self._contador_falhas = 0
        self._ultimo_erro_timestamp = 0.0


async def executar_com_retry_async(
    coro_factory: Callable[[], Awaitable[T]],
    max_tentativas: int = 2,
    delay_inicial: float = 0.2,
    backoff_fator: float = 2.0,
    excecoes_retry: tuple[type[Exception], ...] = (
        httpx.ConnectTimeout,
        httpx.ConnectError,
        httpx.ReadTimeout,
    ),
) -> T:
    """Executa corrotina com retentativas defensivas e backoff curto para falhas transitórias de conexão."""
    tentativa = 0
    delay = delay_inicial

    while True:
        tentativa += 1
        try:
            return await coro_factory()
        except excecoes_retry as exc:
            if tentativa >= max_tentativas:
                logger.warning(
                    "Retry assíncrono esgotado após %d tentativa(s) (%s). Propagando exceção.",
                    tentativa,
                    type(exc).__name__,
                )
                raise
            logger.info(
                "Falha transitória (%s). Retentando em %.2fs (tentativa %d/%d)...",
                type(exc).__name__,
                delay,
                tentativa,
                max_tentativas,
            )
            await asyncio.sleep(delay)
            delay *= backoff_fator


# ─── Instâncias Globais de Circuit Breakers por Domínio ────────────────────────
CIRCUIT_BREAKER_OSRM = CircuitBreaker("OSRM", falhas_limite=3, tempo_recuperacao_segundos=20.0)
CIRCUIT_BREAKER_CLIMA = CircuitBreaker(
    "Open-Meteo-Clima", falhas_limite=3, tempo_recuperacao_segundos=20.0
)
CIRCUIT_BREAKER_GEO = CircuitBreaker(
    "Open-Meteo-Geocoding", falhas_limite=3, tempo_recuperacao_segundos=20.0
)
CIRCUIT_BREAKER_OVERPASS = CircuitBreaker(
    "Overpass-OSM", falhas_limite=3, tempo_recuperacao_segundos=20.0
)
CIRCUIT_BREAKER_ELEVATION = CircuitBreaker(
    "Open-Meteo-Elevation", falhas_limite=3, tempo_recuperacao_segundos=20.0
)

REGISTRO_CIRCUIT_BREAKERS: dict[str, CircuitBreaker] = {
    "osrm": CIRCUIT_BREAKER_OSRM,
    "clima": CIRCUIT_BREAKER_CLIMA,
    "geocoding": CIRCUIT_BREAKER_GEO,
    "overpass": CIRCUIT_BREAKER_OVERPASS,
    "elevacao": CIRCUIT_BREAKER_ELEVATION,
}
