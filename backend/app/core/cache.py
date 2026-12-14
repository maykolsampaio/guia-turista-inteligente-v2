"""Módulo de Cache em Memória com TTL, LRU e Controle de Concorrência."""

import asyncio
import functools
import logging
import time
from typing import Any, Callable, Coroutine

logger = logging.getLogger("app.cache")


class CacheMemoriaTTL:
    """Cache em memória thread-safe e assíncrono com suporte a TTL e limite de capacidade (LRU simples)."""

    def __init__(self, capacidade_maxima: int = 1000):
        self.capacidade_maxima = capacidade_maxima
        self._armazenamento: dict[str, tuple[Any, float]] = {}
        self._lock = asyncio.Lock()
        self._hits = 0
        self._misses = 0

    async def obter(self, chave: str) -> Any | None:
        """Recupera um item do cache se ainda estiver válido."""
        agora = time.time()
        async with self._lock:
            if chave not in self._armazenamento:
                self._misses += 1
                return None

            valor, expira_em = self._armazenamento[chave]
            if agora > expira_em:
                # Item expirado, descarta defensivamente
                del self._armazenamento[chave]
                self._misses += 1
                return None

            self._hits += 1
            return valor

    async def definir(self, chave: str, valor: Any, ttl_segundos: float = 3600.0) -> None:
        """Armazena um item com prazo de expiração (TTL em segundos)."""
        agora = time.time()
        expira_em = agora + ttl_segundos

        async with self._lock:
            # Despejo LRU/FIFO defensivo se exceder a capacidade máxima
            if (
                len(self._armazenamento) >= self.capacidade_maxima
                and chave not in self._armazenamento
            ):
                # Remove o item que expira mais cedo
                chave_mais_antiga = min(
                    self._armazenamento.keys(), key=lambda k: self._armazenamento[k][1]
                )
                del self._armazenamento[chave_mais_antiga]

            self._armazenamento[chave] = (valor, expira_em)

    async def invalidar(self, chave: str) -> bool:
        """Remove explicitamente uma chave do cache."""
        async with self._lock:
            if chave in self._armazenamento:
                del self._armazenamento[chave]
                return True
            return False

    async def limpar(self) -> None:
        """Esvazia integralmente o cache e zera contadores."""
        async with self._lock:
            self._armazenamento.clear()
            self._hits = 0
            self._misses = 0

    async def estatisticas(self) -> dict[str, Any]:
        """Retorna telemetria de taxa de acerto (hit ratio), volume e eficiência."""
        agora = time.time()
        async with self._lock:
            total_solicitacoes = self._hits + self._misses
            taxa_acerto_pct = (
                round((self._hits / total_solicitacoes) * 100, 2) if total_solicitacoes > 0 else 0.0
            )
            # Remove itens já expirados da contagem ativa
            chaves_validas = [k for k, v in self._armazenamento.items() if v[1] >= agora]
            return {
                "tamanho_atual": len(chaves_validas),
                "capacidade_maxima": self.capacidade_maxima,
                "hits": self._hits,
                "misses": self._misses,
                "total_consultas": total_solicitacoes,
                "taxa_acerto_pct": taxa_acerto_pct,
            }


# Instância singleton para uso em serviços de geocodificação, clima e rotas
CACHE_SISTEMA = CacheMemoriaTTL(capacidade_maxima=2000)

# Semáforos para controle de concorrência e proteção contra rate limiting de APIs públicas
SEMAFORO_GEOCODING = asyncio.Semaphore(15)
SEMAFORO_CLIMA = asyncio.Semaphore(20)
SEMAFORO_ROTA = asyncio.Semaphore(10)
SEMAFORO_POSTOS = asyncio.Semaphore(6)


def cached_async(ttl_segundos: float = 3600.0, prefixo: str = ""):
    """Decorador assíncrono para cachear chamadas de serviço externo de forma transparente."""

    def decorador(func: Callable[..., Coroutine[Any, Any, Any]]):
        @functools.wraps(func)
        async def envelope(*args, **kwargs):
            # Gera chave de cache baseada nos argumentos serializáveis (ignorando httpx.AsyncClient)
            argumentos_chave = []
            for arg in args:
                if (
                    not hasattr(arg, "get")
                    and not hasattr(arg, "post")
                    and not hasattr(arg, "request")
                ):
                    argumentos_chave.append(str(arg).strip().lower())
            for k, v in sorted(kwargs.items()):
                if not hasattr(v, "get") and not hasattr(v, "post") and not hasattr(v, "request"):
                    argumentos_chave.append(f"{k}={str(v).strip().lower()}")

            chave_composta = f"{prefixo or func.__name__}:{':'.join(argumentos_chave)}"

            # 1. Tenta recuperar do cache
            resultado_cache = await CACHE_SISTEMA.obter(chave_composta)
            if resultado_cache is not None:
                return resultado_cache

            # 2. Executa a função original caso seja cache miss
            resultado = await func(*args, **kwargs)

            # 3. Armazena no cache se resultado for válido
            if resultado is not None:
                await CACHE_SISTEMA.definir(chave_composta, resultado, ttl_segundos=ttl_segundos)

            return resultado

        return envelope

    return decorador
