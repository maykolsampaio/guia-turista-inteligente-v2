import { useState, useEffect, useRef, useCallback } from 'react';
import {
  sincronizarTelemetriaSessao,
  buscarTelemetria,
  limparDadosVisitanteAPI,
  obterDiagnosticoRede,
} from '../services/api';
import {
  obterSessaoVisitante,
  obterTempoRestanteVisitante,
} from '../services/visitanteStorage';

/**
 * Hook customizado para monitoramento e controle da sessão do usuário.
 * 
 * Gerencia:
 * - Duração contínua da sessão em segundos
 * - Contagem regressiva do TTL de 2 horas do visitante
 * - Detecção de expiração e expurgo automático de dados voláteis
 * - Limpeza ao fechar janela/aba ('beforeunload' e 'pagehide')
 * - Sincronização periódica da telemetria de sessão com o backend
 */
export function useSessionTimer({ usuario, onSessionExpired, onTelemetriaUpdate }) {
  // Determina o início da sessão com base no perfil e modo do usuário ativo
  const obterInicioUsuario = useCallback((user) => {
    if (user?.criado_em) {
      const ms = user.criado_em > 1000000000000 ? user.criado_em : user.criado_em * 1000;
      if (ms <= Date.now()) return ms;
    }
    if (user?.e_visitante) {
      const { sessao } = obterSessaoVisitante();
      if (sessao?.criado_em) {
        return sessao.criado_em;
      }
    }
    return Date.now();
  }, []);

  const [sessionStartTime, setSessionStartTime] = useState(() => obterInicioUsuario(usuario));
  const sessionStartRef = useRef(sessionStartTime);
  const isSyncingTelemetryRef = useRef(false);
  const userIdAnteriorRef = useRef(usuario?.id);

  const [tempoSessaoSegundos, setTempoSessaoSegundos] = useState(() => {
    return Math.max(0, Math.floor((Date.now() - sessionStartRef.current) / 1000));
  });
  const [tempoRestanteVisitante, setTempoRestanteVisitante] = useState(() => obterTempoRestanteVisitante());

  const resetSessionTimer = useCallback((customStart = null) => {
    const inicio = customStart || Date.now();
    sessionStartRef.current = inicio;
    setSessionStartTime(inicio);
    const decorrido = Math.max(0, Math.floor((Date.now() - inicio) / 1000));
    setTempoSessaoSegundos(decorrido);
    setTempoRestanteVisitante(obterTempoRestanteVisitante());
  }, []);

  // 1. Sincroniza / reinicia o cronômetro sempre que o usuário ativo mudar (Google <-> Visitante)
  useEffect(() => {
    if (usuario?.id && usuario.id !== userIdAnteriorRef.current) {
      userIdAnteriorRef.current = usuario.id;
      const novoInicio = obterInicioUsuario(usuario);
      sessionStartRef.current = novoInicio;
      setSessionStartTime(novoInicio);
      const decorrido = Math.max(0, Math.floor((Date.now() - novoInicio) / 1000));
      setTempoSessaoSegundos(decorrido);
      setTempoRestanteVisitante(obterTempoRestanteVisitante());
    }
  }, [usuario?.id, usuario?.criado_em, usuario?.e_visitante, obterInicioUsuario]);

  // 2. Cronômetro contínuo da sessão e cálculo do tempo restante do visitante
  useEffect(() => {
    const timer = setInterval(() => {
      const decorrido = Math.max(0, Math.floor((Date.now() - sessionStartRef.current) / 1000));
      setTempoSessaoSegundos(decorrido);
      if (usuario?.e_visitante) {
        setTempoRestanteVisitante(obterTempoRestanteVisitante());
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [usuario?.e_visitante]);

  // 3. Monitoramento ativo de expiração da sessão temporária de visitante (2 horas)
  useEffect(() => {
    if (!usuario?.e_visitante) return;

    const checarExpiracao = () => {
      const { expirou } = obterSessaoVisitante();
      if (expirou) {
        if (usuario?.id) {
          limparDadosVisitanteAPI(usuario.id);
        }
        onSessionExpired?.();
        resetSessionTimer();
      }
    };

    const interval = setInterval(checarExpiracao, 10000);
    return () => clearInterval(interval);
  }, [usuario?.e_visitante, usuario?.id, onSessionExpired, resetSessionTimer]);

  // 4. Limpeza de dados voláteis do visitante ao fechar a aba ou reiniciar o navegador
  useEffect(() => {
    if (!usuario?.e_visitante || !usuario?.id) return;

    const handleEncerrarAba = () => {
      limparDadosVisitanteAPI(usuario.id, { keepalive: true, useBeacon: true });
    };

    window.addEventListener('pagehide', handleEncerrarAba);
    window.addEventListener('beforeunload', handleEncerrarAba);
    return () => {
      window.removeEventListener('pagehide', handleEncerrarAba);
      window.removeEventListener('beforeunload', handleEncerrarAba);
    };
  }, [usuario?.e_visitante, usuario?.id]);

  // 5. Sincronização periódica da telemetria de sessão com o servidor FastAPI
  useEffect(() => {
    const sincronizar = async () => {
      if (isSyncingTelemetryRef.current) return;
      isSyncingTelemetryRef.current = true;
      try {
        const rede = obterDiagnosticoRede();
        const inicioTimestamp = sessionStartRef.current;
        await sincronizarTelemetriaSessao({
          user_id: usuario?.id || 'visitante-demo',
          user_nome: usuario?.nome || 'Visitante',
          modo_auth: usuario?.e_visitante ? 'visitante' : 'google',
          tempo_inicio: inicioTimestamp / 1000,
          tempo_total_sessao_segundos: Math.max(0, (Date.now() - inicioTimestamp) / 1000),
          tipo_conexao: rede.tipo,
          rtt_ms: rede.rtt_ms,
          downlink_mbps: rede.downlink_mbps,
          status_rede: rede.status_rede,
        });

        if (onTelemetriaUpdate) {
          try {
            const telem = await buscarTelemetria(usuario?.id || 'visitante-demo');
            onTelemetriaUpdate(telem);
          } catch {
            // Ignora falha silenciosa de telemetria
          }
        }
      } finally {
        isSyncingTelemetryRef.current = false;
      }
    };

    sincronizar();
    const interval = setInterval(sincronizar, 20000);
    return () => clearInterval(interval);
  }, [usuario?.id, usuario?.nome, usuario?.e_visitante, onTelemetriaUpdate]);

  return {
    sessionStartTime,
    tempoSessaoSegundos,
    tempoRestanteVisitante,
    resetSessionTimer,
  };
}

export default useSessionTimer;
