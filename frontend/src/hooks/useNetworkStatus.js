import { useState, useEffect } from 'react';
import { obterDiagnosticoRede } from '../services/api';

/**
 * Hook customizado para monitoramento em tempo real do estado e qualidade da rede.
 * 
 * Escuta eventos 'online', 'offline' e variações de 'navigator.connection'
 * para fornecer telemetria precisa de RTT, downlink e status da conexão.
 */
export function useNetworkStatus() {
  const [qualidadeRede, setQualidadeRede] = useState(() => obterDiagnosticoRede());

  useEffect(() => {
    const handleConexao = () => {
      setQualidadeRede(obterDiagnosticoRede());
    };

    window.addEventListener('online', handleConexao);
    window.addEventListener('offline', handleConexao);

    const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
    if (conn) {
      conn.addEventListener('change', handleConexao);
    }

    return () => {
      window.removeEventListener('online', handleConexao);
      window.removeEventListener('offline', handleConexao);
      if (conn) {
        conn.removeEventListener('change', handleConexao);
      }
    };
  }, []);

  return qualidadeRede;
}

export default useNetworkStatus;
