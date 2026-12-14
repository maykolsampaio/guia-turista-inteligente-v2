/**
 * Configurações Globais do Front-End React
 * 
 * Todas as variáveis públicas são carregadas de forma segura através do `import.meta.env`
 * com fallbacks defensivos para desenvolvimento local.
 * Chaves de API sensíveis (como Gemini) permanecem exclusivamente no backend (FastAPI).
 */

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001';

export const GOOGLE_CLIENT_ID =
  import.meta.env.VITE_GOOGLE_CLIENT_ID || '';
