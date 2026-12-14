import { useState, useCallback } from 'react';
import { loginVisitante, loginGoogle } from '../services/api';
import {
  obterSessaoVisitante,
  criarNovaSessaoVisitante,
  salvarSessaoVisitante,
} from '../services/visitanteStorage';

/**
 * Hook customizado para autenticação e gestão de identidade do usuário.
 * 
 * Gerencia a alternância contínua entre:
 * 1. Visitante Volátil (TTL 2h em sessionStorage)
 * 2. Conta Google Autenticada (OAuth2 / GSI persistente em localStorage)
 * Preserva a sessão Google em segundo plano quando o usuário alterna para visitante.
 */
export function useAuth() {
  const [usuarioGoogleSalvo, setUsuarioGoogleSalvo] = useState(() => {
    try {
      const salvo = localStorage.getItem('guia_turista_saved_google_user');
      return salvo ? JSON.parse(salvo) : null;
    } catch {
      return null;
    }
  });

  const [usuario, setUsuario] = useState(() => {
    try {
      const activeMode = localStorage.getItem('guia_turista_active_mode');
      if (activeMode === 'google') {
        const salvo = localStorage.getItem('guia_turista_saved_google_user');
        if (salvo) return JSON.parse(salvo);
      }
    } catch {
      /* ignore */
    }

    const { expirou, sessao } = obterSessaoVisitante();
    if (sessao && !expirou) {
      return sessao.usuario;
    }

    return criarNovaSessaoVisitante();
  });

  // Login com Google (via token JWT ou objeto de credencial)
  const loginComGoogle = useCallback(async (resOuCred) => {
    let novoUser = null;
    if (resOuCred.credential) {
      const resp = await loginGoogle(resOuCred.credential);
      novoUser = resp.usuario;
    } else if (resOuCred.usuario) {
      novoUser = resOuCred.usuario;
    }

    if (novoUser) {
      const agora = Date.now();
      const userComTimestamp = {
        ...novoUser,
        criado_em: novoUser.criado_em
          ? (novoUser.criado_em > 1000000000000 ? novoUser.criado_em : novoUser.criado_em * 1000)
          : agora,
      };
      setUsuario(userComTimestamp);
      setUsuarioGoogleSalvo(userComTimestamp);
      localStorage.setItem('guia_turista_saved_google_user', JSON.stringify(userComTimestamp));
      localStorage.setItem('guia_turista_active_mode', 'google');
      return userComTimestamp;
    }
    throw new Error('Dados de autenticação Google inválidos.');
  }, []);

  // Alterna para modo visitante preservando a conta Google salva
  const alternarModoVisitante = useCallback(async () => {
    localStorage.setItem('guia_turista_active_mode', 'visitante');
    const auth = await loginVisitante();
    salvarSessaoVisitante(auth.usuario);
    setUsuario(auth.usuario);
    return auth.usuario;
  }, []);

  // Reativa a sessão Google já conectada
  const reativarSessaoGoogle = useCallback(() => {
    if (!usuarioGoogleSalvo) {
      throw new Error('Nenhuma sessão Google salva encontrada.');
    }
    const userAtivo = {
      ...usuarioGoogleSalvo,
      criado_em: Date.now(),
    };
    setUsuario(userAtivo);
    localStorage.setItem('guia_turista_active_mode', 'google');
    return userAtivo;
  }, [usuarioGoogleSalvo]);

  // Logout definitivo da conta Google
  const logout = useCallback(async () => {
    localStorage.removeItem('guia_turista_saved_google_user');
    localStorage.removeItem('guia_turista_active_mode');
    setUsuarioGoogleSalvo(null);
    const auth = await loginVisitante();
    salvarSessaoVisitante(auth.usuario);
    setUsuario(auth.usuario);
    return auth.usuario;
  }, []);

  // Cria uma nova sessão volátil de visitante (ex: após expiração de TTL)
  const resetarSessaoVisitante = useCallback(() => {
    const novo = criarNovaSessaoVisitante();
    setUsuario(novo);
    return novo;
  }, []);

  return {
    usuario,
    setUsuario,
    usuarioGoogleSalvo,
    loginComGoogle,
    alternarModoVisitante,
    reativarSessaoGoogle,
    logout,
    resetarSessaoVisitante,
  };
}

export default useAuth;
