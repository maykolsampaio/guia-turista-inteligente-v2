import React from 'react';

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="footer-content">
        <p>
          <strong>Guia do Turista Brasil</strong> — Consultor inteligente de viagens com rotas, clima e guia turístico gerado com Python e IA.
        </p>
        <p style={{ fontSize: '0.8rem' }}>
          Arquitetura Desacoplada: Front-End em <strong>React (Vite)</strong> comunicando-se via REST com <strong>FastAPI Assíncrono Concorrente</strong>.
        </p>
      </div>
    </footer>
  );
}
