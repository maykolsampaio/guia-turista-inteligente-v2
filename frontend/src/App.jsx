import React, { useCallback } from 'react';
import Header from './components/Header';
import RoteiroForm from './components/RoteiroForm';
import RoteiroResult from './components/RoteiroResult';
import HistoricoViagens from './components/HistoricoViagens';
import TelemetriaCard from './components/TelemetriaCard';
import Toast from './components/Toast';
import Footer from './components/Footer';
import ErrorBoundary from './components/ErrorBoundary';
import BotoesControleViagem from './components/BotoesControleViagem';

// Carregamento sob demanda (Code Splitting & Lazy Loading) para isolar a biblioteca Leaflet
const MapaRota = React.lazy(() => import('./components/MapaRota'));

function MapaLoadingFallback() {
  return (
    <article
      className="mapa-card mapa-skeleton-container"
      role="status"
      aria-live="polite"
      aria-label="Carregando módulo do mapa interativo"
    >
      <div className="mapa-skeleton-content">
        <span className="spinner-rota" aria-hidden="true" />
        <p className="mapa-skeleton-texto">Carregando mapa interativo e traçado rodoviário...</p>
      </div>
    </article>
  );
}

import { useToasts } from './hooks/useToasts';
import { useTheme } from './hooks/useTheme';
import { useNetworkStatus } from './hooks/useNetworkStatus';
import { useAuth } from './hooks/useAuth';
import { useSessionTimer } from './hooks/useSessionTimer';
import { useViagem } from './hooks/useViagem';

/**
 * Componente Raiz da Aplicação SPA - Guia do Turista Inteligente.
 * 
 * Segue Clean Code e Arquitetura React modularizada através de Custom Hooks:
 * - useToasts: Notificações reativas com auto-dismiss
 * - useTheme: Alternância dinâmica de tema Claro/Escuro
 * - useNetworkStatus: Telemetria de rede e diagnósticos em tempo real
 * - useAuth: Sessão híbrida (Visitante com TTL 2h vs Conta Google persistente)
 * - useSessionTimer: Cronômetro de sessão e limpeza graciosa no encerramento
 * - useViagem: Orquestração do planejamento com IA, rota rodoviária e paradas
 * - ErrorBoundary: Isolamento de falhas de runtime na renderização
 */
export default function App() {
  const { toasts, addToast, removeToast } = useToasts();
  const { theme, toggleTheme } = useTheme();
  const qualidadeRede = useNetworkStatus();

  const {
    usuario,
    usuarioGoogleSalvo,
    loginComGoogle,
    alternarModoVisitante,
    reativarSessaoGoogle,
    logout,
    resetarSessaoVisitante,
  } = useAuth();

  const userIdAtivo = usuario?.id || 'visitante-demo';

  const {
    apiStatus,
    roteiroAtual,
    custosCalculados,
    viagens,
    telemetria,
    setTelemetria,
    loading,
    dadosMapa,
    carregandoMapa,
    erroMapa,
    tipoVeiculoAtivo,
    preferenciaRotaAtiva,
    localizacaoUsuario,
    setLocalizacaoUsuario,
    abaAtiva,
    setAbaAtiva,
    planejarViagem,
    cancelarRequisicao,
    alternarTipoVeiculoNoMapa,
    alternarPreferenciaRotaNoMapa,
    selecionarViagem,
    atualizarRoteiro,
    atualizarHistorico,
    excluirViagem,
    limparDadosViagem,
  } = useViagem(userIdAtivo);

  const handleSessionExpired = useCallback(() => {
    addToast(
      'Sua sessão temporária de visitante expirou (limite de 2 horas). Os dados foram limpos por segurança.',
      'warning'
    );
    limparDadosViagem();
    resetarSessaoVisitante();
  }, [addToast, limparDadosViagem, resetarSessaoVisitante]);

  const {
    sessionStartTime,
    tempoSessaoSegundos,
    tempoRestanteVisitante,
    resetSessionTimer,
  } = useSessionTimer({
    usuario,
    onSessionExpired: handleSessionExpired,
    onTelemetriaUpdate: setTelemetria,
  });

  // Handlers de Autenticação e Alternância de Modo
  const handleGoogleSuccess = async (resOuCred) => {
    try {
      const novoUser = await loginComGoogle(resOuCred);
      limparDadosViagem();
      await atualizarHistorico(novoUser.id);
      resetSessionTimer();
      addToast(`Bem-vindo, ${novoUser.nome}! Conectado via Google.`, 'success');
    } catch (err) {
      addToast(err.message || 'Falha ao autenticar com Google.', 'error');
    }
  };

  const handleAlternarVisitante = async () => {
    try {
      limparDadosViagem();
      const novoUser = await alternarModoVisitante();
      await atualizarHistorico(novoUser.id);
      resetSessionTimer();
      addToast('Modo visitante ativado. A sessão Google foi mantida e oculta.', 'info');
    } catch {
      addToast('Erro ao alternar para modo visitante.', 'error');
    }
  };

  const handleReativarGoogle = async () => {
    try {
      limparDadosViagem();
      const googleUser = reativarSessaoGoogle();
      await atualizarHistorico(googleUser.id);
      resetSessionTimer();
      addToast(`Sessão restaurada: bem-vindo de volta, ${googleUser.nome}!`, 'success');
    } catch {
      addToast('Erro ao reativar sessão Google.', 'error');
    }
  };

  const handleLogout = async () => {
    try {
      limparDadosViagem();
      const novoUser = await logout();
      await atualizarHistorico(novoUser?.id);
      resetSessionTimer();
      addToast('Você saiu da sua conta Google.', 'info');
    } catch {
      addToast('Erro ao sair da conta.', 'error');
    }
  };

  // Handlers de Planejamento e Ações da Viagem
  const handlePlanejarViagem = useCallback(
    (formData) => {
      planejarViagem(formData, usuario, addToast);
    },
    [planejarViagem, usuario, addToast]
  );

  const handleCancelarRequisicao = useCallback(() => {
    cancelarRequisicao(addToast);
  }, [cancelarRequisicao, addToast]);

  const handleAlternarTipoVeiculoNoMapa = useCallback(
    (novoTipo) => {
      alternarTipoVeiculoNoMapa(novoTipo, addToast);
    },
    [alternarTipoVeiculoNoMapa, addToast]
  );

  const handleAlternarPreferenciaRotaNoMapa = useCallback(
    (novaPreferencia) => {
      alternarPreferenciaRotaNoMapa(novaPreferencia, addToast);
    },
    [alternarPreferenciaRotaNoMapa, addToast]
  );


  const handleExcluirViagem = useCallback(
    (viagem) => {
      excluirViagem(viagem, userIdAtivo, addToast);
    },
    [excluirViagem, userIdAtivo, addToast]
  );

  return (
    <div className="app-layout" id="inicio">
      <Header
        usuario={usuario}
        usuarioGoogleSalvo={usuarioGoogleSalvo}
        theme={theme}
        onToggleTheme={toggleTheme}
        onGoogleSuccess={handleGoogleSuccess}
        onLoginVisitante={handleAlternarVisitante}
        onReativarGoogle={handleReativarGoogle}
        onLogout={handleLogout}
      />

      <main className="main-content">
        <h1 className="sr-only">Guia do Turista Brasil - Consultor inteligente de viagens</h1>

        <div className="grid-dashboard">
          {/* Coluna Principal: Formulário Unificado + Resultados Integrados */}
          <div className="main-column">
            <RoteiroForm
              onSubmit={handlePlanejarViagem}
              onCancel={handleCancelarRequisicao}
              loading={loading || carregandoMapa}
              onToast={addToast}
              onOrigemChange={setLocalizacaoUsuario}
            />

            {/* Alternador de Visualização (Abas) e Botões de Controle no Topo do Resultado */}
            {(roteiroAtual || dadosMapa) && (
              <div className="resultado-barra-topo">
                <nav className="view-tabs-container" aria-label="Abas de visualização da viagem">
                  <button
                    type="button"
                    className={`view-tab-btn ${abaAtiva === 'todos' ? 'active' : ''}`}
                    onClick={() => setAbaAtiva('todos')}
                    aria-pressed={abaAtiva === 'todos'}
                  >
                    ✨ Visão Geral
                  </button>
                  <button
                    type="button"
                    className={`view-tab-btn ${abaAtiva === 'mapa' ? 'active' : ''}`}
                    onClick={() => setAbaAtiva('mapa')}
                    aria-pressed={abaAtiva === 'mapa'}
                  >
                    🗺️ Mapa & Paradas
                  </button>
                  <button
                    type="button"
                    className={`view-tab-btn ${abaAtiva === 'guia' ? 'active' : ''}`}
                    onClick={() => setAbaAtiva('guia')}
                    aria-pressed={abaAtiva === 'guia'}
                  >
                    📖 Guia & Clima
                  </button>
                </nav>

                <BotoesControleViagem
                  roteiro={roteiroAtual}
                  dadosMapa={dadosMapa}
                  onExcluirViagem={handleExcluirViagem}
                />
              </div>
            )}

            {/* Visualização de Mapa Interativo com ErrorBoundary e Suspense (Code Splitting) */}
            {(abaAtiva === 'todos' || abaAtiva === 'mapa') && (
              <ErrorBoundary title="Instabilidade no Mapa de Rota Interativo">
                <React.Suspense fallback={<MapaLoadingFallback />}>
                  <MapaRota
                    abaAtiva={abaAtiva}
                    dadosMapa={dadosMapa}
                    tipoVeiculo={tipoVeiculoAtivo}
                    preferenciaRota={preferenciaRotaAtiva}
                    carregando={carregandoMapa}
                    erro={erroMapa}
                    custos={custosCalculados}
                    localizacaoUsuario={localizacaoUsuario}
                    onAlternarTipoVeiculo={handleAlternarTipoVeiculoNoMapa}
                    onAlternarPreferenciaRota={handleAlternarPreferenciaRotaNoMapa}
                  />
                </React.Suspense>
              </ErrorBoundary>
            )}

            {/* Visualização de Roteiro Turístico com IA com ErrorBoundary isolado */}
            {(abaAtiva === 'todos' || abaAtiva === 'guia') && (
              <ErrorBoundary title="Instabilidade no Guia Turístico com IA">
                <RoteiroResult
                  key={roteiroAtual?.id || 'roteiro-padrao'}
                  roteiro={roteiroAtual}
                  onUpdateRoteiro={atualizarRoteiro}
                  onExcluirViagem={handleExcluirViagem}
                />
              </ErrorBoundary>
            )}
          </div>

          {/* Coluna Lateral Semântica: Telemetria e Histórico de Viagens */}
          <aside className="sidebar-section" aria-label="Painel Lateral Informativo e Ferramentas">
            <TelemetriaCard
              telemetria={telemetria}
              apiStatus={apiStatus}
              usuario={usuario}
              totalViagens={viagens.length}
              sessaoInfo={{
                tempoInicio: sessionStartTime,
                tempoTotalSegundos: tempoSessaoSegundos,
                tempoRestanteSegundos: tempoRestanteVisitante,
                rede: qualidadeRede,
              }}
            />

            <HistoricoViagens
              viagens={viagens}
              onSelectViagem={selecionarViagem}
              onExcluirViagem={handleExcluirViagem}
              loading={loading}
            />
          </aside>
        </div>
      </main>

      <Footer />
      <Toast toasts={toasts} onRemove={removeToast} />
    </div>
  );
}
