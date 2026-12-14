import React from 'react';
import PropTypes from 'prop-types';

/**
 * Componente Toast acessível para exibição de alertas do sistema.
 * 
 * Atende às diretrizes WCAG 2.1 AA:
 * - Região de live region com role="alert" / aria-live="assertive" para erros críticos
 * - role="status" / aria-live="polite" para mensagens informativas e de sucesso
 * - Botão de fechamento acessível por teclado (Tab + Enter/Espaço) com aria-label explícito
 */
export default function Toast({ toasts, onRemove }) {
  if (!toasts || !toasts.length) return null;

  return (
    <div className="toast-container" role="region" aria-label="Notificações do Sistema">
      {toasts.map((t) => {
        const isError = t.tipo === 'error';
        const role = isError ? 'alert' : 'status';
        const ariaLive = isError ? 'assertive' : 'polite';

        return (
          <article
            key={t.id}
            className={`toast ${t.tipo || 'info'}`}
            role={role}
            aria-live={ariaLive}
          >
            <span className="toast-icon" aria-hidden="true">
              {t.tipo === 'success' ? '✅' : isError ? '❌' : t.tipo === 'warning' ? '⚠️' : 'ℹ️'}
            </span>
            <div className="toast-message">{t.mensagem}</div>
            <button
              type="button"
              className="toast-close-btn"
              onClick={() => onRemove(t.id)}
              aria-label="Fechar notificação"
              title="Fechar notificação"
            >
              ✕
            </button>
          </article>
        );
      })}
    </div>
  );
}

Toast.propTypes = {
  toasts: PropTypes.arrayOf(
    PropTypes.shape({
      id: PropTypes.oneOfType([PropTypes.string, PropTypes.number]).isRequired,
      mensagem: PropTypes.string.isRequired,
      tipo: PropTypes.oneOf(['success', 'error', 'warning', 'info']),
    })
  ),
  onRemove: PropTypes.func.isRequired,
};
