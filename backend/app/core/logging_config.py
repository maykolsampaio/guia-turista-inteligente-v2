"""Módulo de Configuração de Logging Estruturado e Rastreabilidade Contextual.

Implementa Correlation ID (X-Request-ID) usando contextvars para rastrear requisições
de ponta a ponta em ambientes assíncronos e formatadores estruturados para auditoria.
"""

from __future__ import annotations

import contextvars
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

# ContextVar assíncrono para propagação de Correlation ID / Request ID em toda a call stack
CORRELATION_ID_CTX: contextvars.ContextVar[str] = contextvars.ContextVar(
    "correlation_id", default=""
)


def obter_correlation_id() -> str:
    """Retorna o Correlation ID ativo no contexto assíncrono atual."""
    return CORRELATION_ID_CTX.get()


def definir_correlation_id(cid: str) -> None:
    """Registra o Correlation ID no contexto assíncrono da requisição atual."""
    CORRELATION_ID_CTX.set(cid)


class CorrelationIdFilter(logging.Filter):
    """Filtro de logging que injeta o correlation_id em todos os registros emitidos."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = obter_correlation_id() or "-"
        return True


class StructuredJsonFormatter(logging.Formatter):
    """Formatador de logs em formato JSON estruturado para observabilidade corporativa."""

    def format(self, record: logging.LogRecord) -> str:
        log_data: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": getattr(record, "correlation_id", "-"),
        }

        # Informações de localização do código para avisos e erros
        if record.levelno >= logging.WARNING:
            log_data["modulo"] = record.module
            log_data["funcao"] = record.funcName
            log_data["linha"] = record.lineno

        # Captura stack trace de exceções se presente
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data, ensure_ascii=False)


def configurar_logging(nivel: int = logging.INFO, formato_json: bool = False) -> None:
    """Configura o logger raiz da aplicação com filtros de rastreabilidade e formatador padronizado."""
    root_logger = logging.getLogger()
    root_logger.setLevel(nivel)

    # Limpa handlers pré-existentes para evitar logs duplicados
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(nivel)
    console_handler.addFilter(CorrelationIdFilter())

    if formato_json:
        console_handler.setFormatter(StructuredJsonFormatter())
    else:
        # Formato de console legível com Correlation ID visível
        console_format = (
            "%(asctime)s [%(levelname)s] [req:%(correlation_id)s] %(name)s: %(message)s"
        )
        console_handler.setFormatter(logging.Formatter(console_format, datefmt="%H:%M:%S"))

    root_logger.addHandler(console_handler)
