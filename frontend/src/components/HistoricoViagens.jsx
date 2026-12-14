import React from 'react';
import PropTypes from 'prop-types';

export default function HistoricoViagens({
  viagens,
  onSelectViagem,
  onExcluirViagem,
  onRefresh,
  loading,
}) {
  return (
    <section className="card sidebar-section" aria-labelledby="historico-titulo">
      <header className="card-header" style={{ marginBottom: '0.75rem' }}>
        <div>
          <h3 id="historico-titulo" className="card-title" style={{ fontSize: '1.15rem' }}>
            <span aria-hidden="true">🗂️</span> Viagens Salvas
          </h3>
          <p className="card-subtitle" style={{ fontSize: '0.8rem' }}>
            Histórico de viagens salvas
          </p>
        </div>
      </header>

      <div className="history-list" role="list">
        {viagens.length === 0 ? (
          <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', textAlign: 'center', padding: '1rem 0' }}>
            Nenhuma viagem registrada ainda.
          </p>
        ) : (
          viagens.map((v, index) => (
            <article
              key={v.id || index}
              role="listitem"
              className="history-item"
            >
              <div
                className="history-item-clickable"
                role="button"
                tabIndex={0}
                onClick={() => onSelectViagem && onSelectViagem(v)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    if (onSelectViagem) onSelectViagem(v);
                  }
                }}
                aria-label={`Carregar roteiro de ${v.origem} para ${v.destino}`}
              >
                <div className="history-item-header">
                  <span className="history-route">
                    🚗 {v.origem} ➔ {v.destino}
                  </span>
                  <span style={{ fontSize: '0.75rem', color: '#34d399', fontWeight: '600' }}>
                    ⚡ {v.percurso?.duracao}
                  </span>
                </div>
                <div
                  className="history-details"
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    marginTop: '0.5rem',
                    gap: '0.5rem',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontSize: '0.8rem' }}>
                    <span>{v.clima?.icone} {v.clima?.temperatura}</span>
                    <span>•</span>
                    <span>🛣️ {v.percurso?.distancia}</span>
                  </div>
                </div>
              </div>

              {onExcluirViagem && (
                <div className="history-item-actions" style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '0.35rem' }}>
                  <button
                    type="button"
                    className="btn-excluir-viagem"
                    onClick={(e) => {
                      e.stopPropagation();
                      if (window.confirm(`Deseja realmente excluir a viagem para ${v.destino}?`)) {
                        onExcluirViagem(v);
                      }
                    }}
                    title={`Excluir viagem para ${v.destino}`}
                    aria-label={`Excluir viagem de ${v.origem} para ${v.destino}`}
                  >
                    <span aria-hidden="true" style={{ marginRight: '3px' }}>🗑️</span>
                    <span>Excluir</span>
                  </button>
                </div>
              )}
            </article>
          ))
        )}
      </div>
    </section>
  );
}

HistoricoViagens.propTypes = {
  viagens: PropTypes.arrayOf(
    PropTypes.shape({
      id: PropTypes.string,
      origem: PropTypes.string,
      destino: PropTypes.string,
      criado_em: PropTypes.string,
      clima: PropTypes.object,
    })
  ),
  onSelectViagem: PropTypes.func.isRequired,
  onExcluirViagem: PropTypes.func,
  onRefresh: PropTypes.func,
  loading: PropTypes.bool,
};
