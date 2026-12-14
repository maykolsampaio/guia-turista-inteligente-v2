import React from 'react';
import PropTypes from 'prop-types';

/**
 * Componente ErrorBoundary para captura e isolamento gracioso de falhas em runtime.
 * 
 * Evita que erros em componentes complexos (como o Mapa Leaflet ou parsers de dados)
 * causem tela branca total na aplicação SPA, fornecendo recuperação assistida.
 * 
 * Atende às diretrizes WCAG 2.1 AA (role="alert", contraste e navegação por teclado).
 */
export class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('ErrorBoundary capturou uma falha não tratada:', error, errorInfo);
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null });
    if (this.props.onReset) {
      this.props.onReset();
    }
  };

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      const titulo = this.props.title || 'Algo inesperado aconteceu nesta seção';
      const descricao =
        this.props.description ||
        'Ocorreu uma instabilidade pontual ao renderizar este módulo. Os dados da sua aplicação continuam preservados.';

      return (
        <article className="error-boundary-card" role="alert" aria-live="assertive">
          <header className="error-boundary-header">
            <span className="error-boundary-icon" aria-hidden="true">
              ⚠️
            </span>
            <h2 className="error-boundary-title">{titulo}</h2>
          </header>

          <p className="error-boundary-desc">{descricao}</p>

          <div className="error-boundary-actions">
            <button
              type="button"
              className="btn-retry"
              onClick={this.handleReset}
              aria-label="Tentar recarregar esta seção novamente"
            >
              🔄 Tentar Novamente
            </button>
          </div>

          {import.meta.env?.DEV && this.state.error && (
            <details className="error-boundary-details">
              <summary>Detalhes Técnicos (Modo Desenvolvimento)</summary>
              <pre>{this.state.error.toString()}</pre>
            </details>
          )}
        </article>
      );
    }

    return this.props.children;
  }
}

ErrorBoundary.propTypes = {
  children: PropTypes.node,
  fallback: PropTypes.node,
  title: PropTypes.string,
  description: PropTypes.string,
  onReset: PropTypes.func,
};

export default ErrorBoundary;
