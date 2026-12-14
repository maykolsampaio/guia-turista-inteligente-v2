import React, { useState } from 'react';
import PropTypes from 'prop-types';

const MAPA_ESTILOS = {
  cultural: { label: 'Cultural & Histórico', icone: '🏛️' },
  gastronomico: { label: 'Gastronômico & Boêmio', icone: '🍲' },
  ecoturismo: { label: 'Ecoturismo & Natureza', icone: '🌿' },
  familia: { label: 'Família & Conforto', icone: '👨‍👩‍👧‍👦' },
  economico: { label: 'Econômico & Mochileiro', icone: '🎒' },
};

/**
 * Extrai e estrutura dados de atrativos ou gastronomia para escaneabilidade imediata:
 * Nome, Categoria e Destaque principal.
 */
function extrairInfoItem(itemStr, tipo = 'atrativo') {
  if (!itemStr) return { nome: '', categoria: '', destaque: '' };

  let nome = itemStr;
  let destaque = '';
  let categoria = tipo === 'gastronomia' ? '🍽️ Gastronomia' : '📍 Ponto Turístico';

  const matchParenteses = itemStr.match(/^(.+?)\s*\((.+?)\)$/);
  if (matchParenteses) {
    nome = matchParenteses[1].trim();
    destaque = matchParenteses[2].trim();
  } else {
    const partesAmp = itemStr.split(/\s*&\s*/);
    if (partesAmp.length > 1) {
      nome = partesAmp[0].trim();
      destaque = partesAmp.slice(1).join(' & ').trim();
    }
  }

  const textoLower = itemStr.toLowerCase();
  if (tipo === 'gastronomia') {
    if (textoLower.includes('pizza')) categoria = '🍕 Pizzaria';
    else if (textoLower.includes('bar') || textoLower.includes('lounge') || textoLower.includes('quiosque')) categoria = '🍸 Bar & Lounge';
    else if (textoLower.includes('café') || textoLower.includes('lanchonete') || textoLower.includes('pastel')) categoria = '☕ Café & Lanches';
    else if (textoLower.includes('sorvete') || textoLower.includes('doceria')) categoria = '🍨 Sobremesas';
    else if (textoLower.includes('frutos do mar') || textoLower.includes('peixada') || textoLower.includes('caranguejo')) categoria = '🦞 Frutos do Mar';
    else categoria = '🍽️ Cozinha Típica';
  } else {
    if (textoLower.includes('praia') || textoLower.includes('lagoa') || textoLower.includes('rio') || textoLower.includes('delta')) categoria = '🏖️ Praia & Natureza';
    else if (textoLower.includes('igreja') || textoLower.includes('catedral') || textoLower.includes('histórico') || textoLower.includes('porto')) categoria = '🏛️ Patrimônio Histórico';
    else if (textoLower.includes('parque') || textoLower.includes('mirante') || textoLower.includes('ponte')) categoria = '🌿 Mirante & Parque';
    else if (textoLower.includes('cerâmica') || textoLower.includes('cultural') || textoLower.includes('museu')) categoria = '🎨 Cultura & Arte';
    else categoria = '📍 Atrativo Local';
  }

  return { nome, categoria, destaque };
}

/**
 * Suaviza e higieniza textos do guia turístico para garantir sobriedade editorial:
 * - Remove marcadores decorativos de emojis (🌟, 🍲, 💡, 📅, 📌, 🌅, ☀️, 🌙, 🍴, ✨) em inícios de linhas
 * - Converte cabeçalhos em caixa alta herdados de registros legados para tom humanizado
 */
function humanizarTextoGuia(texto) {
  if (!texto) return '';
  return texto
    // Remove emojis decorativos de início de linha ou marcadores de tópicos
    .replace(/^[🌟🍲💡📅📌🌅☀️🌙🍴✨🍽️🧭•-]\s*/gm, '')
    // Higieniza títulos robotizados antigos
    .replace(/^IDENTIDADE & EXPERIÊNCIA (LOCAL|CULTURAL)( EM .*)?$/gm, 'Identidade e Atmosfera Local')
    .replace(/^(SABORES LOCAIS & GASTRONOMIA AUTÊNTICA|CULINÁRIA E SABORES LOCAIS)$/gm, 'Tradições Gastronômicas')
    .replace(/^(DICA DE OURO DO VIAJANTE(\s*\(CLIMA & LOGÍSTICA\))?|DICA DE OURO)$/gm, 'Orientações Práticas e Clima')
    .replace(/^ROTEIRO SUGERIDO DE (\d+) DIA\(S\)( \(.*\))?$/gm, 'Roteiro Sugerido ($1 Dia)')
    .replace(/^ROTEIRO DE (\d+) DIA\(S\)( \(.*\))?$/gm, 'Roteiro Sugerido ($1 Dia)')
    .replace(/^CRONOGRAMA (DIA A DIA|DE \d+ DIAS)( \(.*\))?:?$/gm, 'Cronograma Sugerido');
}

export default function RoteiroResult({
  roteiro,
  onUpdateRoteiro,
  onExcluirViagem,
}) {
  const [expandidoGuia, setExpandidoGuia] = useState(true);

  if (!roteiro) return null;

  // Listagem de Atrativos e Gastronomia
  const listaAtrativos = roteiro.atrativos_recomendados || [];
  const totalAtrativos = listaAtrativos.length;

  const listaGastronomia = roteiro.gastronomia_recomendada || [];
  const totalGastronomia = listaGastronomia.length;

  const nomeCidadeDestino = roteiro.destino?.split(',')[0] || roteiro.destino;
  const chavesEstilos = typeof roteiro.estilo_viagem === 'string'
    ? roteiro.estilo_viagem.split(',').map((e) => e.trim()).filter(Boolean)
    : Array.isArray(roteiro.estilos_viagem)
      ? roteiro.estilos_viagem
      : ['cultural'];

  const estilosInfo = (chavesEstilos.length > 0 ? chavesEstilos : ['cultural']).map(
    (c) => MAPA_ESTILOS[c] || MAPA_ESTILOS.cultural
  );
  const iconesEstilos = estilosInfo.map((e) => e.icone).join(' ');
  const labelsEstilos = estilosInfo.map((e) => e.label).join(' + ');

  const guiaTexto = roteiro.guia_turistico || '';

  // Separação dos blocos do guia resumido
  const guiaHumanizado = humanizarTextoGuia(guiaTexto);
  const paragrafosGuia = guiaHumanizado ? guiaHumanizado.split('\n\n').filter((p) => p.trim()) : [];
  const paragrafosVisiveis = expandidoGuia
    ? paragrafosGuia
    : paragrafosGuia.slice(0, 2);

  return (
    <article className="result-container animate-fade-in" aria-labelledby="resultado-titulo">
      {/* Hero do Roteiro - Limpo e Focado */}
      <header className="result-hero">
        <div>
          <div className="result-meta-badges">
            <span className="hero-badge-pill">
              <span aria-hidden="true">{iconesEstilos}</span> {labelsEstilos} · {roteiro.dias_estadia || 1} {roteiro.dias_estadia === 1 ? 'Dia' : 'Dias'}
            </span>
          </div>
          <h3 id="resultado-titulo" className="result-route-title">
            🚗 {roteiro.origem} ➔ {roteiro.destino}
          </h3>
        </div>
      </header>

      {/* Card Compacto de Clima no Destino (Card de deslocamento redundante eliminado) */}
      {roteiro.clima && (
        <section className="clima-resumo-card" aria-label={`Condições do tempo em ${nomeCidadeDestino}`}>
          <div className="clima-resumo-conteudo">
            <span className="clima-resumo-icone" aria-hidden="true">{roteiro.clima.icone || '🌤️'}</span>
            <div className="clima-resumo-info">
              <span className="clima-resumo-rotulo">Clima no Destino ({nomeCidadeDestino})</span>
              <strong className="clima-resumo-valor">
                {roteiro.clima.temperatura} · {roteiro.clima.condicao}
              </strong>
            </div>
          </div>
          {roteiro.clima.sensacao && (
            <span className="clima-resumo-sensacao">
              Sensação: {roteiro.clima.sensacao}
            </span>
          )}
        </section>
      )}

      {/* =========================================================================
          ELEMENTO IA: Guia do Viajante com Curadoria Humanizada & Expansão Sob Demanda
          ========================================================================= */}
      <section className="guia-ia-card animate-fade-in" aria-label="Guia do Viajante com Curadoria Inteligente">
        <header className="guia-ia-header">
          <div className="guia-ia-title-box">
            <h4 className="guia-ia-title">
              <span aria-hidden="true">🧭</span>
              <span>Guia do Viajante</span>
            </h4>
          </div>
        </header>

        {/* Corpo do Guia com Redução Inicial de Texto e Expansão Sob Demanda */}
        <div className="guia-ia-corpo" role="region" aria-live="polite" aria-label="Conteúdo do guia turístico">
          {guiaTexto ? (
            <div className="guia-ia-texto-formatado">
              {paragrafosVisiveis.map((paragrafo, idx) => {
                const linhas = paragrafo.split('\n').map((l) => l.trim()).filter(Boolean);
                return (
                  <div key={idx} className="guia-ia-secao-bloco">
                    {linhas.map((linha, lIdx) => {
                      const isTituloSecao = /^(Identidade e Atmosfera|Roteiro Sugerido|Cronograma Sugerido|Tradições Gastronômicas|Orientações Práticas)/i.test(linha);
                      const isSubtopico = /^(Dia \d+|Manhã:|Tarde:|Noite:)/i.test(linha);

                      if (isTituloSecao) {
                        return (
                          <h5 key={lIdx} className="guia-ia-titulo-secao">
                            {linha}
                          </h5>
                        );
                      }

                      if (isSubtopico) {
                        const separadorIndex = linha.indexOf(':');
                        if (separadorIndex !== -1) {
                          const rotulo = linha.slice(0, separadorIndex + 1);
                          const resto = linha.slice(separadorIndex + 1);
                          return (
                            <p key={lIdx} className="guia-ia-linha-subtopico">
                              <strong className="guia-subtopico-rotulo">{rotulo}</strong>
                              <span>{resto}</span>
                            </p>
                          );
                        }
                        return (
                          <h6 key={lIdx} className="guia-ia-subtitulo-dia">
                            {linha}
                          </h6>
                        );
                      }

                      return (
                        <p key={lIdx} className="guia-ia-paragrafo">
                          {linha}
                        </p>
                      );
                    })}
                  </div>
                );
              })}
              {/* Botão de Expansão / Recolhimento para controle ergonômico */}
              {paragrafosGuia.length > 2 && (
                <div className="guia-ia-expandir-box">
                  <button
                    type="button"
                    className="btn-expandir-guia"
                    onClick={() => setExpandidoGuia(!expandidoGuia)}
                    aria-expanded={expandidoGuia}
                  >
                    {expandidoGuia
                      ? '▲ Recolher detalhes do guia'
                      : `▼ Ver guia completo (${paragrafosGuia.length} tópicos)`}
                  </button>
                </div>
              )}
            </div>
          ) : (
            <p className="guia-ia-vazio">Nenhum guia disponível no momento para este destino.</p>
          )}
        </div>
      </section>

      {/* =========================================================================
          ELEMENTO 2: Pontos Turísticos & Atrativos (Nome, Categoria, Destaque)
          ========================================================================= */}
      {totalAtrativos > 0 && (
        <section className="turismo-section" aria-label="Pontos Turísticos e Atrativos">
          <header className="turismo-section-header">
            <div>
              <h4 className="turismo-section-title">
                <span aria-hidden="true">📍</span>
                <span>Pontos Turísticos & Atrativos</span>
              </h4>
              <p className="turismo-section-subtitle">
                Principais atrativos selecionados no destino.
              </p>
            </div>
            <span className="turismo-count-badge">{totalAtrativos} locais</span>
          </header>

          <div className="turismo-cards-grid" role="list">
            {listaAtrativos.map((atrativo, idx) => {
              const info = extrairInfoItem(atrativo, 'atrativo');
              const urlMapsLocal = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(atrativo + ' ' + roteiro.destino)}`;

              return (
                <article key={idx} className="turismo-card" role="listitem">
                  <div className="turismo-card-topo">
                    <span className="turismo-card-categoria">{info.categoria}</span>
                    <a
                      href={urlMapsLocal}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-maps-link-sutil"
                      title={`Abrir ${info.nome} no Google Maps`}
                      aria-label={`Abrir ${info.nome} no Google Maps (nova aba)`}
                    >
                      Maps ↗
                    </a>
                  </div>
                  <h5 className="turismo-card-nome">{info.nome}</h5>
                  {info.destaque && (
                    <p className="turismo-card-destaque">
                      <span className="turismo-destaque-rotulo">Destaque:</span> {info.destaque}
                    </p>
                  )}
                </article>
              );
            })}
          </div>
        </section>
      )}

      {/* =========================================================================
          ELEMENTO 3: Restaurantes & Gastronomia (Nome, Categoria, Destaque)
          ========================================================================= */}
      {totalGastronomia > 0 && (
        <section className="turismo-section" aria-label="Restaurantes e Gastronomia">
          <header className="turismo-section-header">
            <div>
              <h4 className="turismo-section-title">
                <span aria-hidden="true">🍽️</span>
                <span>Restaurantes & Gastronomia</span>
              </h4>
              <p className="turismo-section-subtitle">
                Sugestões gastronômicas recomendadas no destino.
              </p>
            </div>
            <span className="turismo-count-badge">{totalGastronomia} opções</span>
          </header>

          <div className="turismo-cards-grid" role="list">
            {listaGastronomia.map((local, idx) => {
              const info = extrairInfoItem(local, 'gastronomia');
              const urlMapsLocal = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(local + ' ' + roteiro.destino)}`;

              return (
                <article key={idx} className="turismo-card" role="listitem">
                  <div className="turismo-card-topo">
                    <span className="turismo-card-categoria">{info.categoria}</span>
                    <a
                      href={urlMapsLocal}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-maps-link-sutil"
                      title={`Abrir ${info.nome} no Google Maps`}
                      aria-label={`Abrir ${info.nome} no Google Maps (nova aba)`}
                    >
                      Maps ↗
                    </a>
                  </div>
                  <h5 className="turismo-card-nome">{info.nome}</h5>
                  {info.destaque && (
                    <p className="turismo-card-destaque">
                      <span className="turismo-destaque-rotulo">Destaque:</span> {info.destaque}
                    </p>
                  )}
                </article>
              );
            })}
          </div>
        </section>
      )}
    </article>
  );
}

RoteiroResult.propTypes = {
  roteiro: PropTypes.shape({
    id: PropTypes.string,
    origem: PropTypes.string,
    destino: PropTypes.string,
    guia_turistico: PropTypes.string,
    atrativos_recomendados: PropTypes.arrayOf(PropTypes.string),
    atrativos_visitados: PropTypes.arrayOf(PropTypes.string),
    gastronomia_recomendada: PropTypes.arrayOf(PropTypes.string),
    gastronomia_visitada: PropTypes.arrayOf(PropTypes.string),
    percurso: PropTypes.object,
    clima: PropTypes.object,
    dias_estadia: PropTypes.number,
    estilo_viagem: PropTypes.oneOfType([PropTypes.string, PropTypes.arrayOf(PropTypes.string)]),
    estilos_viagem: PropTypes.arrayOf(PropTypes.string),
  }),
  onUpdateRoteiro: PropTypes.func,
  onExcluirViagem: PropTypes.func,
};

