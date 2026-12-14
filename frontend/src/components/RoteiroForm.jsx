import React, { useState, useEffect, useCallback } from 'react';
import {
  detectarLocalizacaoNavegador,
  getSugestoesPorRaio,
  CATALOGO_DESTINOS_BRASIL,
  obterCoordenadasAproximadas,
} from '../services/geolocation';

const UFS = [
  'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA',
  'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN',
  'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'
];

const COMBUSTIVEIS_OPCOES = [
  { id: 'gasolina', label: 'Gasolina Comum' },
  { id: 'etanol', label: 'Etanol' },
  { id: 'diesel', label: 'Diesel S10' },
];

const ESTILOS_VIAGEM_OPCOES = [
  { id: 'cultural', label: 'Cultural', icone: '🏛️' },
  { id: 'gastronomico', label: 'Gastronômico', icone: '🍲' },
  { id: 'ecoturismo', label: 'Ecoturismo', icone: '🌿' },
  { id: 'familia', label: 'Família', icone: '👨‍👩‍👧‍👦' },
  { id: 'economico', label: 'Econômico', icone: '🎒' },
];

const DIAS_OPCOES = [1, 2, 3, 4, 5];

export default function RoteiroForm({
  onSubmit,
  onCancel,
  loading,
  onToast,
  valoresIniciais,
  onOrigemChange,
}) {

  const [origemCidade, setOrigemCidade] = useState(valoresIniciais?.origem_cidade || 'Piripiri');
  const [origemUf, setOrigemUf] = useState(valoresIniciais?.origem_uf || 'PI');
  const [destinoCidade, setDestinoCidade] = useState(valoresIniciais?.destino_cidade || 'Juazeiro do Norte');
  const [destinoUf, setDestinoUf] = useState(valoresIniciais?.destino_uf || 'CE');
  const [tipoVeiculo, setTipoVeiculo] = useState(valoresIniciais?.tipo_veiculo || 'combustao');
  const [preferenciaRota, setPreferenciaRota] = useState(valoresIniciais?.preferencia_rota || 'custo_beneficio');

  // Parâmetros de IA: Duração da Viagem e Perfil do Viajante (suporta de 1 a todos perfis)
  const [diasEstadia, setDiasEstadia] = useState(valoresIniciais?.dias_estadia || 1);
  const [estilosViagem, setEstilosViagem] = useState(() => {
    if (Array.isArray(valoresIniciais?.estilos_viagem) && valoresIniciais.estilos_viagem.length > 0) {
      return valoresIniciais.estilos_viagem;
    }
    if (valoresIniciais?.estilo_viagem) {
      const parts = String(valoresIniciais.estilo_viagem)
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      if (parts.length > 0) return parts;
    }
    return ['cultural', 'gastronomico'];
  });

  const handleAlternarEstilo = (id) => {
    setEstilosViagem((prev) => {
      if (prev.includes(id)) {
        // Regra "de um a todos": garantir que ao menos 1 perfil permaneça ativo
        if (prev.length <= 1) {
          onToast?.('Ao menos um perfil de viajante deve permanecer selecionado.', 'info');
          return prev;
        }
        return prev.filter((item) => item !== id);
      }
      return [...prev, id];
    });
  };

  // Parâmetros opcionais de consumo, veículo e combustível
  const [mostrarAvancado, setMostrarAvancado] = useState(false);
  const [tipoCombustivel, setTipoCombustivel] = useState('gasolina');
  const [consumoKmL, setConsumoKmL] = useState(12);
  const [capacidadeTanque, setCapacidadeTanque] = useState(50);
  const [consumoKmKwh, setConsumoKmKwh] = useState(6.5);
  const [capacidadeBateria, setCapacidadeBateria] = useState(60);
  const [precoCustomizado, setPrecoCustomizado] = useState('');
  const [numPassageiros, setNumPassageiros] = useState(1);

  const [localizacaoDetectada, setLocalizacaoDetectada] = useState(null);
  const [sugestoesLocais, setSugestoesLocais] = useState([]);

  // Atualiza as sugestões com base na localização (destinos acima de 400km)
  const atualizarSugestoes = useCallback((coords, cidade, uf) => {
    if (coords?.latitude && coords?.longitude) {
      const lista = getSugestoesPorRaio(coords.latitude, coords.longitude, cidade, 400);
      setSugestoesLocais(lista);
    } else {
      const ref = CATALOGO_DESTINOS_BRASIL.find((d) => d.destinoUf === uf);
      if (ref) {
        const lista = getSugestoesPorRaio(ref.lat, ref.lon, cidade, 400);
        setSugestoesLocais(lista);
      } else {
        const lista = getSugestoesPorRaio(-4.2733, -41.7769, cidade, 400);
        setSugestoesLocais(lista);
      }
    }
  }, []);

  // 1. Detecção Automática da Localização do Usuário ao Carregar a Página
  useEffect(() => {
    let cancelado = false;

    async function carregarLocalizacaoInicial() {
      try {
        const loc = await detectarLocalizacaoNavegador();
        if (cancelado) return;

        setOrigemCidade(loc.cidade);
        setOrigemUf(loc.uf);
        setLocalizacaoDetectada(loc);

        // Calcula as 4 sugestões acima de 400km
        const lista = getSugestoesPorRaio(loc.latitude, loc.longitude, loc.cidade, 400);
        setSugestoesLocais(lista);

        // Define automaticamente o destino sugerido como padrão
        if (lista.length > 0) {
          setDestinoCidade(lista[0].destino);
          setDestinoUf(lista[0].destinoUf);
        }

        // Notifica o componente pai/mapa sobre a localização detectada
        onOrigemChange?.({
          lat: loc.latitude,
          lon: loc.longitude,
          cidade: loc.cidade,
          uf: loc.uf,
          zoom: 9,
        });

        if (onToast) {
          onToast(`Localização detectada: ${loc.cidade}, ${loc.uf} — Mapa posicionado!`, 'success');
        }
      } catch {
        if (!cancelado) {
          atualizarSugestoes(null, 'Piripiri', 'PI');
          onOrigemChange?.({
            lat: -4.2733,
            lon: -41.7769,
            cidade: 'Piripiri',
            uf: 'PI',
            zoom: 9,
          });
        }
      }
    }

    carregarLocalizacaoInicial();

    return () => {
      cancelado = true;
    };
  }, [onToast, atualizarSugestoes, onOrigemChange]);

  const handleOrigemCidadeChange = (e) => {
    const novaCidade = e.target.value;
    setOrigemCidade(novaCidade);
    if (!localizacaoDetectada) {
      atualizarSugestoes(null, novaCidade, origemUf);
      const coords = obterCoordenadasAproximadas(novaCidade, origemUf);
      if (coords) {
        onOrigemChange?.({
          lat: coords.lat,
          lon: coords.lon,
          cidade: coords.cidade,
          uf: coords.uf,
          zoom: 9,
        });
      }
    }
  };

  const handleOrigemUfChange = (e) => {
    const novaUf = e.target.value;
    setOrigemUf(novaUf);
    if (!localizacaoDetectada) {
      atualizarSugestoes(null, origemCidade, novaUf);
      const coords = obterCoordenadasAproximadas(origemCidade, novaUf);
      if (coords) {
        onOrigemChange?.({
          lat: coords.lat,
          lon: coords.lon,
          cidade: coords.cidade,
          uf: coords.uf,
          zoom: 9,
        });
      }
    }
  };


  const isSubmittingFormRef = React.useRef(false);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (loading || isSubmittingFormRef.current) return;
    if (!origemCidade || !origemUf || !destinoCidade || !destinoUf) return;

    isSubmittingFormRef.current = true;
    setTimeout(() => {
      isSubmittingFormRef.current = false;
    }, 800);

    const limparCidade = (texto) => {
      if (!texto) return '';
      return texto
        .replace(/\s*[([{]?[-/,]\s*[A-Za-z]{2}[)\]}]?\s*$/, '')
        .replace(/\s*\([A-Za-z\s]+\)\s*$/, '')
        .trim();
    };

    const payload = {
      origem_cidade: limparCidade(origemCidade),
      origem_uf: origemUf.toUpperCase().trim(),
      destino_cidade: limparCidade(destinoCidade),
      destino_uf: destinoUf.toUpperCase().trim(),
      dias_estadia: parseInt(diasEstadia, 10) || 1,
      estilo_viagem: estilosViagem.join(','),
      estilos_viagem: estilosViagem,
      tipo_veiculo: tipoVeiculo,
      preferencia_rota: preferenciaRota,
      tipo_combustivel: tipoVeiculo === 'eletrico' ? 'eletricidade' : tipoCombustivel,
      consumo: tipoVeiculo === 'eletrico' ? parseFloat(consumoKmKwh) || 6.5 : parseFloat(consumoKmL) || 12,
      preco_unitario: precoCustomizado ? parseFloat(precoCustomizado) : null,
      capacidade_tanque_l: tipoVeiculo === 'combustao' ? parseFloat(capacidadeTanque) || 50 : null,
      capacidade_bateria_kwh: tipoVeiculo === 'eletrico' ? parseFloat(capacidadeBateria) || 60 : null,
      num_passageiros: parseInt(numPassageiros, 10) || 1,
    };

    onSubmit(payload);
  };

  const aplicarDestinoSugerido = (sugestao) => {
    if (loading) return;
    setDestinoCidade(sugestao.destino);
    setDestinoUf(sugestao.destinoUf);
    if (onToast) {
      onToast(`Destino selecionado: ${sugestao.destino} (${sugestao.tag} • ${sugestao.distanciaAprox})`, 'info');
    }
  };

  return (
    <section className="card card--planejador-unificado" aria-labelledby="form-planejador-title">
      <header className="card-header">
        <div>
          <h2 id="form-planejador-title" className="card-title">
            <span aria-hidden="true">🗺️</span> Planejador de Viagens
          </h2>
          <p className="card-subtitle">
            Roteiro inteligente com mapa rodoviário, paradas e custos.
          </p>
        </div>
      </header>

      <form onSubmit={handleSubmit} className="form-grid" aria-label="Planejador unificado de viagens">
        {/* Linha 1: Origem e Destino em Grid Coeso */}
        <div className="location-row-grid">
          {/* Origem */}
          <div className="form-group">
            <label htmlFor="origem-cidade" className="form-label">
              Cidade de Origem
              {localizacaoDetectada && (
                <span className="badge-localizacao-gps" title="Origem detectada por GPS/IP">
                  📍 GPS
                </span>
              )}
            </label>
            <input
              id="origem-cidade"
              type="text"
              required
              className="form-input"
              placeholder="Ex: Piripiri"
              value={origemCidade}
              onChange={handleOrigemCidadeChange}
              disabled={loading}
              autoComplete="address-level2"
            />
          </div>

          <div className="form-group form-group--uf">
            <label htmlFor="origem-uf" className="form-label">
              UF
            </label>
            <select
              id="origem-uf"
              className="form-select"
              value={origemUf}
              onChange={handleOrigemUfChange}
              disabled={loading}
              autoComplete="address-level1"
            >
              {UFS.map((uf) => (
                <option key={`origem-${uf}`} value={uf}>
                  {uf}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Linha 2: Destino */}
        <div className="location-row-grid">
          <div className="form-group">
            <label htmlFor="destino-cidade" className="form-label">
              Cidade de Destino
            </label>
            <input
              id="destino-cidade"
              type="text"
              required
              className="form-input"
              placeholder="Ex: Juazeiro do Norte"
              value={destinoCidade}
              onChange={(e) => setDestinoCidade(e.target.value)}
              disabled={loading}
              autoComplete="address-level2"
            />
          </div>

          <div className="form-group form-group--uf">
            <label htmlFor="destino-uf" className="form-label">
              UF
            </label>
            <select
              id="destino-uf"
              className="form-select"
              value={destinoUf}
              onChange={(e) => setDestinoUf(e.target.value)}
              disabled={loading}
              autoComplete="address-level1"
            >
              {UFS.map((uf) => (
                <option key={`destino-${uf}`} value={uf}>
                  {uf}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Destinos Sugeridos Acima de 400 km */}
        <div className="destinos-sugeridos-bloco">
          <span className="form-label" id="label-destinos-sugeridos">
            Sugestões (acima de 400 km):
          </span>
          <div className="quick-tags-container" role="group" aria-labelledby="label-destinos-sugeridos">
            {sugestoesLocais.map((s, idx) => (
              <button
                key={idx}
                type="button"
                className={`quick-tag-btn ${destinoCidade === s.destino ? 'active' : ''}`}
                onClick={() => aplicarDestinoSugerido(s)}
                disabled={loading}
                aria-pressed={destinoCidade === s.destino}
                aria-label={`Selecionar destino ${s.destino}, ${s.destinoUf}, a cerca de ${s.distanciaAprox}`}
                title={`Destino: ${s.destino}/${s.destinoUf} • Distância estimada: ${s.distanciaAprox}`}
              >
                <span>🚗 {s.destino} ({s.destinoUf})</span>
                {s.distanciaKm && <span className="tag-badge-dist">📍 {s.distanciaAprox}</span>}
              </button>
            ))}
          </div>
        </div>

        {/* Linha Integrada: Modo de Transporte & Veículo */}
        <div className="veiculo-seletor-container">
          <span id="label-veiculo-seletor" className="form-label">Tipo de Veículo:</span>
          <div className="veiculo-toggle-group" role="radiogroup" aria-labelledby="label-veiculo-seletor">
            <button
              type="button"
              role="radio"
              aria-checked={tipoVeiculo === 'combustao'}
              className={`veiculo-toggle-btn ${tipoVeiculo === 'combustao' ? 'veiculo-toggle-btn--ativo' : ''}`}
              onClick={() => setTipoVeiculo('combustao')}
              disabled={loading}
              aria-label="Veículo a combustão: gasolina, etanol ou diesel"
            >
              <span className="veiculo-icon" aria-hidden="true">⛽</span>
              <div>
                <strong>Combustão</strong>
                <small>Gasolina, etanol ou diesel</small>
              </div>
            </button>

            <button
              type="button"
              role="radio"
              aria-checked={tipoVeiculo === 'eletrico'}
              className={`veiculo-toggle-btn ${tipoVeiculo === 'eletrico' ? 'veiculo-toggle-btn--ativo' : ''}`}
              onClick={() => setTipoVeiculo('eletrico')}
              disabled={loading}
              aria-label="Veículo 100% elétrico: recarga rápida"
            >
              <span className="veiculo-icon" aria-hidden="true">⚡</span>
              <div>
                <strong>100% Elétrico</strong>
                <small>Eletropostos e recarga</small>
              </div>
            </button>
          </div>

          {/* Acordeão de Ajustes de Consumo e Preço integrado ao Tipo de Veículo */}
          <div className="config-avancada-wrapper">
            <button
              type="button"
              className="btn-toggle-avancado"
              onClick={() => setMostrarAvancado(!mostrarAvancado)}
              aria-expanded={mostrarAvancado}
              aria-controls="parametros-consumo-painel"
            >
              <span>⚙️ {mostrarAvancado ? 'Ocultar' : 'Personalizar'} Parâmetros de Consumo e Preço</span>
              <span className="toggle-chevron" aria-hidden="true">{mostrarAvancado ? '▲' : '▼'}</span>
            </button>

            {mostrarAvancado && (
              <div id="parametros-consumo-painel" className="parametros-painel">
                {tipoVeiculo === 'combustao' ? (
                  <div className="parametros-grid">
                    <div className="form-group">
                      <label htmlFor="tipo-combustivel-sel" className="form-label">
                        Combustível
                      </label>
                      <select
                        id="tipo-combustivel-sel"
                        className="form-select"
                        value={tipoCombustivel}
                        onChange={(e) => setTipoCombustivel(e.target.value)}
                      >
                        {COMBUSTIVEIS_OPCOES.map((op) => (
                          <option key={op.id} value={op.id}>
                            {op.label}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="form-group">
                      <label htmlFor="consumo-km-l" className="form-label">
                        Consumo Médio (km/l)
                      </label>
                      <input
                        id="consumo-km-l"
                        type="number"
                        step="0.1"
                        min="1"
                        max="50"
                        className="form-input"
                        value={consumoKmL}
                        onChange={(e) => setConsumoKmL(e.target.value)}
                      />
                    </div>

                    <div className="form-group">
                      <label htmlFor="capacidade-tanque-l" className="form-label">
                        Tanque (Litros)
                      </label>
                      <input
                        id="capacidade-tanque-l"
                        type="number"
                        step="1"
                        min="10"
                        max="150"
                        placeholder="50"
                        className="form-input"
                        value={capacidadeTanque}
                        onChange={(e) => setCapacidadeTanque(e.target.value)}
                      />
                    </div>

                    <div className="form-group">
                      <label htmlFor="preco-custom-l" className="form-label">
                        Preço Litro (R$) <small>(vazio = média ANP)</small>
                      </label>
                      <input
                        id="preco-custom-l"
                        type="number"
                        step="0.01"
                        min="0"
                        placeholder="Ex: 5.89 (ANP)"
                        className="form-input"
                        value={precoCustomizado}
                        onChange={(e) => setPrecoCustomizado(e.target.value)}
                      />
                    </div>
                  </div>
                ) : (
                  <div className="parametros-grid">
                    <div className="form-group">
                      <label htmlFor="consumo-km-kwh" className="form-label">
                        Eficiência (km/kWh)
                      </label>
                      <input
                        id="consumo-km-kwh"
                        type="number"
                        step="0.1"
                        min="1"
                        max="20"
                        className="form-input"
                        value={consumoKmKwh}
                        onChange={(e) => setConsumoKmKwh(e.target.value)}
                      />
                    </div>

                    <div className="form-group">
                      <label htmlFor="capacidade-bateria-kwh" className="form-label">
                        Bateria (kWh)
                      </label>
                      <input
                        id="capacidade-bateria-kwh"
                        type="number"
                        step="1"
                        min="10"
                        max="250"
                        placeholder="60"
                        className="form-input"
                        value={capacidadeBateria}
                        onChange={(e) => setCapacidadeBateria(e.target.value)}
                      />
                    </div>

                    <div className="form-group">
                      <label htmlFor="preco-custom-kwh" className="form-label">
                        Preço do kWh (R$) <small>(vazio = R$ 0,90 padrão)</small>
                      </label>
                      <input
                        id="preco-custom-kwh"
                        type="number"
                        step="0.01"
                        min="0"
                        placeholder="Ex: 0.90"
                        className="form-input"
                        value={precoCustomizado}
                        onChange={(e) => setPrecoCustomizado(e.target.value)}
                      />
                    </div>
                  </div>
                )}

                {/* Rateio de Despesas por Ocupante */}
                <div className="parametros-grid" style={{ marginTop: '0.85rem' }}>
                  <div className="form-group">
                    <label htmlFor="num-passageiros" className="form-label">
                      <span aria-hidden="true">👥</span> Ocupantes / Rateio
                    </label>
                    <input
                      id="num-passageiros"
                      type="number"
                      min="1"
                      max="8"
                      step="1"
                      className="form-input"
                      value={numPassageiros}
                      onChange={(e) => setNumPassageiros(Math.max(1, Math.min(8, parseInt(e.target.value, 10) || 1)))}
                      disabled={loading}
                      aria-label="Número de ocupantes no veículo para cálculo de rateio"
                    />
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Linha Integrada: Customização do Roteiro IA (Dias & Perfil do Viajante) */}
        <div className="ia-params-container">
          <div className="ia-dias-group">
            <span id="label-duracao-viagem" className="form-label">Duração da Viagem:</span>
            <div className="dias-toggle-group" role="radiogroup" aria-labelledby="label-duracao-viagem">
              {DIAS_OPCOES.map((d) => (
                <button
                  key={`dia-${d}`}
                  type="button"
                  role="radio"
                  aria-checked={diasEstadia === d}
                  className={`dia-toggle-btn ${diasEstadia === d ? 'active' : ''}`}
                  onClick={() => setDiasEstadia(d)}
                  disabled={loading}
                  aria-label={`Roteiro planejado para ${d} ${d === 1 ? 'dia' : 'dias'}`}
                  title={`Planejar roteiro para ${d} ${d === 1 ? 'dia' : 'dias'}`}
                >
                  <span>{d} {d === 1 ? 'dia' : 'dias'}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="ia-estilo-group">
            <span id="label-perfil-viajante" className="form-label">
              Perfil do Viajante (de 1 a todos):
            </span>
            <div
              className="estilos-toggle-group"
              role="group"
              aria-labelledby="label-perfil-viajante"
            >
              {ESTILOS_VIAGEM_OPCOES.map((est) => {
                const selecionado = estilosViagem.includes(est.id);
                return (
                  <button
                    key={est.id}
                    type="button"
                    role="checkbox"
                    aria-checked={selecionado}
                    className={`estilo-toggle-btn ${selecionado ? 'active' : ''}`}
                    onClick={() => handleAlternarEstilo(est.id)}
                    disabled={loading}
                    aria-label={`Perfil de viagem ${est.label}${selecionado ? ' (selecionado)' : ''}`}
                    title={`${selecionado ? 'Desmarcar' : 'Selecionar'} perfil ${est.label}`}
                  >
                    <span aria-hidden="true">{est.icone}</span>
                    <span>{est.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Grupo de Ações Primária e Cancelamento de Requisição */}
        <div className="form-action-group" style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <button
            type="submit"
            className="btn-primary btn-primary--unificado"
            disabled={loading}
            aria-busy={loading}
            aria-live="polite"
            style={{ flex: 1, minWidth: '260px' }}
          >
            {loading ? (
              <>
                <span className="spinner" aria-hidden="true" />
                <span>Planejando Viagem...</span>
              </>
            ) : (
              <>
                <span aria-hidden="true">🚀</span>
                <span>Planejar Viagem</span>
              </>
            )}
          </button>

          {loading && onCancel && (
            <button
              type="button"
              className="btn-cancelar-requisicao"
              onClick={onCancel}
              aria-label="Cancelar planejamento de viagem em andamento"
              title="Cancelar requisição em andamento"
            >
              <span aria-hidden="true">✕</span>
              <span>Cancelar</span>
            </button>
          )}
        </div>
      </form>
    </section>
  );
}
