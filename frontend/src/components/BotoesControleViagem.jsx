import React, { useState } from 'react';
import PropTypes from 'prop-types';
import { exportarGPXAPI } from '../services/api';

/**
 * Barra unificada de botões de controle de ação da viagem (Maps, WhatsApp, GPX, Imprimir, Excluir).
 * Posicionada no topo do resultado, logo após as abas de navegação.
 */
export default function BotoesControleViagem({
  roteiro,
  dadosMapa,
  onExcluirViagem,
}) {
  const [exportandoGPX, setExportandoGPX] = useState(false);

  const origem = roteiro?.origem || dadosMapa?.origem;
  const destino = roteiro?.destino || dadosMapa?.destino;
  const distancia = roteiro?.percurso?.distancia || dadosMapa?.distancia || '';
  const duracao = roteiro?.percurso?.duracao || dadosMapa?.duracao || '';
  const clima = roteiro?.clima;
  const geometria = roteiro?.percurso?.geometria || dadosMapa?.geometria || [];
  const viagemId = roteiro?.id || dadosMapa?.id;

  if (!origem || !destino) return null;

  const urlGoogleMaps = `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(origem)}&destination=${encodeURIComponent(destino)}`;

  const textoClima = clima?.temperatura
    ? `\n🌤️ *Clima*: ${clima.temperatura} (${clima.condicao || ''})`
    : '';
  const textoParaCompartilhar = `🚗 *Roteiro de Viagem*: ${origem} ➔ ${destino}\n🛣️ *Distância*: ${distancia || 'N/D'}\n⏱️ *Tempo*: ${duracao || 'N/D'}${textoClima}\n\nGerado pelo Guia do Turista Brasil!`;
  const urlWhatsapp = `https://api.whatsapp.com/send?text=${encodeURIComponent(textoParaCompartilhar)}`;

  const handleExportarGPX = async () => {
    if (exportandoGPX) return;
    setExportandoGPX(true);
    try {
      const distNum =
        typeof distancia === 'string'
          ? parseFloat(distancia.replace(' km', '').replace(',', '.'))
          : typeof distancia === 'number'
            ? distancia
            : null;

      await exportarGPXAPI({
        origem,
        destino,
        geometria,
        distancia_km: distNum,
      });
    } catch (err) {
      alert(`Falha ao exportar GPX: ${err.message}`);
    } finally {
      setExportandoGPX(false);
    }
  };

  const handleConfirmarExclusao = () => {
    const destinoNome = destino?.split(',')[0] || destino;
    if (window.confirm(`Deseja realmente excluir a viagem salva para ${destinoNome}?`)) {
      onExcluirViagem?.(roteiro || dadosMapa);
    }
  };

  return (
    <div
      className="hero-action-buttons resultado-acoes-topo"
      role="toolbar"
      aria-label="Ações de controle do roteiro"
    >
      <a
        href={urlGoogleMaps}
        target="_blank"
        rel="noopener noreferrer"
        className="btn-action-pill"
        title="Abrir navegação no Google Maps (nova aba)"
        aria-label="Abrir rota no Google Maps (abre em nova aba)"
      >
        <span aria-hidden="true">🗺️</span> Abrir no Maps
        <span className="sr-only"> (abre em nova aba)</span>
      </a>

      <a
        href={urlWhatsapp}
        target="_blank"
        rel="noopener noreferrer"
        className="btn-action-pill btn-whatsapp"
        title="Compartilhar resumo no WhatsApp (nova aba)"
        aria-label="Compartilhar resumo da viagem no WhatsApp (abre em nova aba)"
      >
        <span aria-hidden="true">💬</span> WhatsApp
        <span className="sr-only"> (abre em nova aba)</span>
      </a>

      {geometria && geometria.length > 0 && (
        <button
          type="button"
          className="btn-action-pill btn-gpx"
          onClick={handleExportarGPX}
          disabled={exportandoGPX}
          title="Baixar arquivo GPX para navegadores GPS"
          aria-label="Baixar rota em formato GPX para GPS"
        >
          <span aria-hidden="true">📥</span> {exportandoGPX ? 'Gerando...' : 'Baixar GPX'}
        </button>
      )}

      <button
        type="button"
        className="btn-action-pill btn-print"
        onClick={() => window.print()}
        title="Imprimir ou salvar relatório de viagem em PDF"
        aria-label="Imprimir relatório da viagem"
      >
        <span aria-hidden="true">🖨️</span> Imprimir
      </button>

      {onExcluirViagem && (
        <button
          type="button"
          onClick={handleConfirmarExclusao}
          className="btn-action-pill btn-danger-pill"
          title="Excluir este roteiro"
          aria-label={`Excluir roteiro de ${origem} para ${destino}`}
        >
          <span aria-hidden="true">🗑️</span> Excluir
        </button>
      )}
    </div>
  );
}

BotoesControleViagem.propTypes = {
  roteiro: PropTypes.shape({
    id: PropTypes.oneOfType([PropTypes.string, PropTypes.number]),
    origem: PropTypes.string,
    destino: PropTypes.string,
    percurso: PropTypes.object,
    clima: PropTypes.object,
  }),
  dadosMapa: PropTypes.shape({
    id: PropTypes.oneOfType([PropTypes.string, PropTypes.number]),
    origem: PropTypes.string,
    destino: PropTypes.string,
    distancia: PropTypes.string,
    duracao: PropTypes.string,
    geometria: PropTypes.array,
  }),
  onExcluirViagem: PropTypes.func,
};
