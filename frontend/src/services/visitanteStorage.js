/**
 * Gerenciador de Persistência Volátil e Controle de Expiração de Visitantes.
 * 
 * Regras de Negócio:
 * 1. Ao reiniciar o navegador web ou fechar a aba, os dados são limpos via sessionStorage.
 * 2. O tempo máximo de persistência é de 2 horas (7.200.000 ms) a partir do início da sessão.
 * 3. Usuários Google utilizam localStorage e não são afetados pela política volátil de visitantes.
 */

export const DURACAO_MAXIMA_VISITANTE_MS = 2 * 60 * 60 * 1000; // 2 horas em milissegundos
export const CHAVE_SESSAO_VISITANTE = 'guia_turista_sessao_visitante';

/**
 * Recupera os dados da sessão do visitante se ainda válidos.
 * @returns {{ expirou: boolean, sessao: object | null }}
 */
export function obterSessaoVisitante() {
  try {
    const raw = sessionStorage.getItem(CHAVE_SESSAO_VISITANTE);
    if (!raw) {
      return { expirou: false, sessao: null };
    }

    const dados = JSON.parse(raw);
    const agora = Date.now();

    // Validação estrita do tempo de 2 horas
    if (!dados.criado_em || agora - dados.criado_em > DURACAO_MAXIMA_VISITANTE_MS || (dados.expira_em && agora >= dados.expira_em)) {
      limparSessaoVisitante();
      return { expirou: true, sessao: null };
    }

    return { expirou: false, sessao: dados };
  } catch {
    limparSessaoVisitante();
    return { expirou: false, sessao: null };
  }
}

/**
 * Salva ou atualiza a sessão do visitante no sessionStorage com expiração em 2 horas.
 * @param {object} usuario
 * @returns {object} Dados gravados com metadados de expiração
 */
export function salvarSessaoVisitante(usuario) {
  const agora = Date.now();
  const ttlMs = usuario?.ttl_segundos ? usuario.ttl_segundos * 1000 : DURACAO_MAXIMA_VISITANTE_MS;
  const criadoEm = usuario?.criado_em
    ? (usuario.criado_em > 1000000000000 ? usuario.criado_em : usuario.criado_em * 1000)
    : agora;

  const dados = {
    usuario: {
      ...usuario,
      e_visitante: true,
      criado_em: criadoEm,
    },
    criado_em: criadoEm,
    expira_em: agora + ttlMs,
  };

  try {
    sessionStorage.setItem(CHAVE_SESSAO_VISITANTE, JSON.stringify(dados));
  } catch (e) {
    console.warn('Falha ao gravar no sessionStorage:', e);
  }

  return dados;
}

/**
 * Cria uma nova sessão padrão de visitante com identificador efêmero e TTL de 2 horas.
 * @param {object} [usuarioBase]
 * @returns {object}
 */
export function criarNovaSessaoVisitante(usuarioBase = null) {
  const agora = Date.now();
  const randId = Math.random().toString(36).substring(2, 8);
  const usuario = {
    id: usuarioBase?.id || `visitante-${randId}`,
    nome: usuarioBase?.nome || 'Viajante Convidado',
    email: usuarioBase?.email || 'visitante@demo.local',
    foto: usuarioBase?.foto || 'https://ui-avatars.com/api/?name=Visitante&background=0284c7&color=fff',
    e_visitante: true,
    criado_em: agora,
    ttl_segundos: 7200,
  };

  salvarSessaoVisitante(usuario);
  return usuario;
}

/**
 * Limpa completamente a sessão do visitante e seus rastros em cache volátil.
 */
export function limparSessaoVisitante() {
  try {
    sessionStorage.removeItem(CHAVE_SESSAO_VISITANTE);
  } catch {
    /* ignore */
  }
}

/**
 * Retorna os segundos restantes antes da expiração de 2 horas da sessão do visitante.
 * @returns {number} Segundos restantes (0 se expirado ou não existente)
 */
export function obterTempoRestanteVisitante() {
  const { sessao, expirou } = obterSessaoVisitante();
  if (expirou || !sessao || !sessao.expira_em) return 0;
  const restanteMs = sessao.expira_em - Date.now();
  return Math.max(0, Math.floor(restanteMs / 1000));
}
