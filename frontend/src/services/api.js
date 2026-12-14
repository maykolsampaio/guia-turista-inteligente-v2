/**
 * Camada de Integração HTTP com a API FastAPI
 * Suporta detecção concorrente de portas, autenticação, cancelamento defensivo e telemetria.
 */

const DEFAULT_TIMEOUT_MS = 10000;
const TIMEOUT_PLANEJAMENTO_MS = 60000;

const ENV_API_URL =
  (typeof import.meta !== 'undefined' && (import.meta.env?.VITE_API_BASE_URL || import.meta.env?.VITE_API_URL)) ||
  '';

const POSSIBLE_URLS = [
  ...(ENV_API_URL ? [ENV_API_URL] : []),
  'http://localhost:8001',
  'http://127.0.0.1:8001',
  'http://localhost:8000',
  'http://127.0.0.1:8000',
];

let activeBaseUrl = ENV_API_URL || 'http://localhost:8001';

export function getBaseUrl() {
  return activeBaseUrl;
}

export function setBaseUrl(url) {
  activeBaseUrl = url;
}

function createTimeoutSignal(timeoutMs = DEFAULT_TIMEOUT_MS, userSignal = null) {
  const timeoutSignal = AbortSignal.timeout(timeoutMs);
  if (!userSignal) return timeoutSignal;
  if (typeof AbortSignal.any === 'function') {
    return AbortSignal.any([userSignal, timeoutSignal]);
  }
  return userSignal;
}

/**
 * Cache em memória resiliente com TTL, limite LRU e deduplicação de requisições idênticas em voo.
 */
class MemoryCache {
  constructor(maxSize = 50, defaultTtlMs = 10 * 60 * 1000) {
    this.cache = new Map();
    this.inFlight = new Map();
    this.maxSize = maxSize;
    this.defaultTtlMs = defaultTtlMs;
  }

  get(key) {
    const item = this.cache.get(key);
    if (!item) return null;
    if (Date.now() > item.expiresAt) {
      this.cache.delete(key);
      return null;
    }
    this.cache.delete(key);
    this.cache.set(key, item);
    return item.value;
  }

  set(key, value, ttlMs = this.defaultTtlMs) {
    if (this.cache.size >= this.maxSize) {
      const oldestKey = this.cache.keys().next().value;
      if (oldestKey) this.cache.delete(oldestKey);
    }
    this.cache.set(key, {
      value,
      expiresAt: Date.now() + ttlMs,
    });
  }

  delete(key) {
    this.cache.delete(key);
    this.inFlight.delete(key);
  }

  clear() {
    this.cache.clear();
    this.inFlight.clear();
  }

  async fetchWithCache(key, fetcher, options = {}) {
    const { ttlMs = this.defaultTtlMs, bypassCache = false } = options;

    if (!bypassCache) {
      const cached = this.get(key);
      if (cached) {
        return cached;
      }
    }

    if (this.inFlight.has(key)) {
      return await this.inFlight.get(key);
    }

    const promise = (async () => {
      try {
        const result = await fetcher();
        this.set(key, result, ttlMs);
        return result;
      } finally {
        this.inFlight.delete(key);
      }
    })();

    this.inFlight.set(key, promise);
    return await promise;
  }
}

export const rotasCache = new MemoryCache(50, 10 * 60 * 1000);

export function limparCacheRotas() {
  rotasCache.clear();
}

export async function detectarServidorAtivo() {
  const urlsUnicas = Array.from(new Set(POSSIBLE_URLS));

  const testes = urlsUnicas.map(async (url) => {
    const res = await fetch(`${url}/`, {
      method: 'GET',
      signal: AbortSignal.timeout(1500),
    });
    if (res.ok) {
      const data = await res.json();
      if (data.status === 'online' || data.api) {
        return { online: true, url, data };
      }
    }
    throw new Error(`Servidor não responsivo em ${url}`);
  });

  try {
    const server = await Promise.any(testes);
    activeBaseUrl = server.url;
    return server;
  } catch {
    return { online: false, url: activeBaseUrl, data: null };
  }
}

export async function loginVisitante() {
  const res = await fetch(`${activeBaseUrl}/api/v1/auth/visitante`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) throw new Error('Falha ao autenticar sessão de visitante');
  return await res.json();
}

export async function loginGoogle(credential) {
  const res = await fetch(`${activeBaseUrl}/api/v1/auth/google`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ credential }),
    signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) {
    let msg = 'Falha na autenticação Google';
    try {
      const data = await res.json();
      if (data.detail) msg = data.detail;
    } catch {
      // Ignora erro de parse
    }
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return await res.json();
}

export async function buscarMinhasViagens(userId = 'visitante-demo') {
  const res = await fetch(`${activeBaseUrl}/api/v1/roteiros/minhas-viagens`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
      'X-User-Id': userId,
    },
    signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) throw new Error('Falha ao buscar histórico de viagens');
  return await res.json();
}

export async function planejarRoteiro(payload, userId = 'visitante-demo', options = {}) {
  const inicio = performance.now();
  const signal = createTimeoutSignal(TIMEOUT_PLANEJAMENTO_MS, options?.signal);

  const res = await fetch(`${activeBaseUrl}/api/v1/roteiros/planejar`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-User-Id': userId,
    },
    body: JSON.stringify(payload),
    signal,
  });

  const tempoCliente = (performance.now() - inicio).toFixed(2);
  const processTimeHeader = res.headers.get('X-Process-Time') || `${tempoCliente}ms (cliente)`;

  if (!res.ok) {
    if (res.status === 499) {
      const err = new Error('Requisição cancelada pelo cliente.');
      err.name = 'AbortError';
      err.status = 499;
      throw err;
    }
    let errorDetail = 'Erro ao gerar roteiro.';
    try {
      const errJson = await res.json();
      if (errJson.detail) {
        if (Array.isArray(errJson.detail)) {
          errorDetail = errJson.detail.map((e) => `${e.loc?.join(' -> ')}: ${e.msg}`).join(' | ');
        } else {
          errorDetail = errJson.detail;
        }
      }
    } catch {
      // Ignora erro de parse
    }
    const error = new Error(errorDetail);
    error.status = res.status;
    throw error;
  }

  const data = await res.json();
  return {
    ...data,
    processTime: processTimeHeader,
    clientTimeMs: tempoCliente,
  };
}

export async function buscarTelemetria(userId = 'visitante-demo') {
  const res = await fetch(`${activeBaseUrl}/api/v1/telemetria/metricas`, {
    method: 'GET',
    headers: {
      'X-User-Id': userId,
    },
    signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) throw new Error('Falha ao obter telemetria do backend');
  return await res.json();
}

export async function sincronizarTelemetriaSessao(dadosSessao) {
  try {
    const res = await fetch(`${activeBaseUrl}/api/v1/telemetria/sessao`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dadosSessao),
      signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
    });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export function obterDiagnosticoRede() {
  const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
  if (conn) {
    const rtt = conn.rtt || 45;
    let qualidade = 'Excelente';
    if (rtt > 300 || conn.effectiveType === '2g' || conn.effectiveType === 'slow-2g') {
      qualidade = 'Lenta';
    } else if (rtt > 150 || conn.effectiveType === '3g') {
      qualidade = 'Moderada';
    }
    return {
      tipo: (conn.effectiveType || '4g').toUpperCase(),
      rtt_ms: rtt,
      downlink_mbps: conn.downlink || 10,
      status_rede: qualidade,
    };
  }
  return {
    tipo: navigator.onLine ? 'BANDA LARGA' : 'OFFLINE',
    rtt_ms: 35,
    downlink_mbps: 20,
    status_rede: navigator.onLine ? 'Estável' : 'Offline',
  };
}

export async function calcularCustosAPI(paramsOrDistancia, ...args) {
  let payload = {};
  if (typeof paramsOrDistancia === 'object' && paramsOrDistancia !== null) {
    payload = paramsOrDistancia;
  } else {
    payload = {
      distancia_km: parseFloat(paramsOrDistancia),
      tipo_veiculo: 'combustao',
      tipo_combustivel: args[0] || 'gasolina',
      consumo_km_l: parseFloat(args[1]) || 12.0,
      preco_litro: parseFloat(args[2]) || 5.90,
    };
  }

  const cacheKey = `custos:${payload.distancia_km}:${payload.tipo_veiculo}:${payload.tipo_combustivel || ''}:${payload.consumo_km_l || ''}:${payload.preco_litro || ''}:${payload.consumo_km_kwh || ''}:${payload.preco_kwh || ''}:${payload.origem_uf || ''}:${payload.destino_uf || ''}`;

  return await rotasCache.fetchWithCache(cacheKey, async () => {
    const res = await fetch(`${activeBaseUrl}/api/v1/roteiros/custos`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
    });
    if (!res.ok) throw new Error('Falha ao calcular custos de viagem');
    return await res.json();
  });
}

export async function compartilharRoteiroAPI(roteiroId, canal = 'email', destinatario = '') {
  const res = await fetch(`${activeBaseUrl}/api/v1/roteiros/${roteiroId}/compartilhar`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ canal, destinatario }),
    signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) throw new Error('Falha ao agendar compartilhamento');
  return await res.json();
}

export async function atualizarVisitasAPI(
  roteiroId,
  atrativosVisitados = [],
  gastronomiaVisitada = [],
  userId = 'visitante-demo'
) {
  const res = await fetch(`${activeBaseUrl}/api/v1/roteiros/${roteiroId}/visitas`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      'X-User-Id': userId,
    },
    body: JSON.stringify({
      atrativos_visitados: atrativosVisitados,
      gastronomia_visitada: gastronomiaVisitada,
    }),
    signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) throw new Error('Falha ao atualizar locais visitados');
  return await res.json();
}

/**
 * Consulta o endpoint /mapa-rota do backend.
 * Retorna geometria completa da rota (polyline decodificada) e
 * postos de combustível ou carregadores elétricos via Overpass API.
 * Utiliza cache em memória e deduplicação de requisições idênticas em voo.
 *
 * @param {object} payload - { origem_cidade, origem_uf, destino_cidade, destino_uf, tipo_veiculo }
 * @param {object} [options] - Opções de envio (ex: { signal, bypassCache })
 * @returns {Promise<object>} MapaRotaResponse com geometria, postos e metadados da rota
 */
export async function buscarMapaRota(payload, options = {}) {
  const signal = createTimeoutSignal(TIMEOUT_PLANEJAMENTO_MS, options?.signal);
  const cacheKey = `mapa:${payload.origem_cidade}:${payload.origem_uf}:${payload.destino_cidade}:${payload.destino_uf}:${payload.tipo_veiculo || 'combustao'}:${payload.preferencia_rota || 'mais_rapida'}:${payload.consumo_km_l || ''}:${payload.consumo_km_kwh || ''}:${payload.preco_unitario || ''}`;

  return await rotasCache.fetchWithCache(
    cacheKey,
    async () => {
      const res = await fetch(`${activeBaseUrl}/api/v1/roteiros/mapa-rota`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal,
      });
      if (!res.ok) {
        if (res.status === 499) {
          const err = new Error('Requisição de mapa cancelada.');
          err.name = 'AbortError';
          err.status = 499;
          throw err;
        }
        let msg = 'Falha ao obter mapa da rota';
        try {
          const err = await res.json();
          if (err.detail) msg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
        } catch {
          /* ignora erro de parse */
        }
        const error = new Error(msg);
        error.status = res.status;
        throw error;
      }
      return await res.json();
    },
    { bypassCache: Boolean(options?.bypassCache) }
  );
}

/**
 * Exclui uma viagem específica do histórico do usuário.
 *
 * @param {string} roteiroId - ID do roteiro a ser removido
 * @param {string} userId - ID do usuário (ou visitante-demo)
 * @returns {Promise<object>} Resposta de confirmação
 */
export async function excluirViagemAPI(roteiroId, userId = 'visitante-demo') {
  const res = await fetch(`${activeBaseUrl}/api/v1/roteiros/${roteiroId}`, {
    method: 'DELETE',
    headers: {
      'Content-Type': 'application/json',
      'X-User-Id': userId,
    },
    signal: createTimeoutSignal(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) {
    let msg = 'Falha ao excluir viagem';
    try {
      const err = await res.json();
      if (err.detail) msg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
    } catch {
      /* ignora erro de parse */
    }
    const error = new Error(msg);
    error.status = res.status;
    throw error;
  }
  return await res.json();
}

/**
 * Solicita ao servidor a exclusão imediata dos dados temporários do visitante (expiração de 2h ou encerramento).
 *
 * @param {string} userId - ID do visitante (ex: visitante-30ab75)
 * @param {object} [options] - Opções de envio ({ keepalive: boolean, useBeacon: boolean })
 * @returns {Promise<object>|boolean|null}
 */
export async function limparDadosVisitanteAPI(userId, options = {}) {
  if (!userId || !userId.startsWith('visitante')) return null;

  const urlBeacon = `${activeBaseUrl}/api/v1/auth/visitante/${userId}/encerrar`;
  const urlDelete = `${activeBaseUrl}/api/v1/auth/visitante/${userId}`;

  // Se solicitado fechamento de aba/navegador via Beacon
  if (options.useBeacon && typeof navigator !== 'undefined' && navigator.sendBeacon) {
    try {
      return navigator.sendBeacon(urlBeacon);
    } catch {
      /* fallback para fetch com keepalive */
    }
  }

  try {
    const res = await fetch(urlDelete, {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json',
      },
      keepalive: Boolean(options.keepalive),
      signal: createTimeoutSignal(5000),
    });
    if (res.ok) {
      return await res.json();
    }
  } catch (err) {
    console.warn('Falha ao comunicar encerramento de sessão de visitante ao servidor:', err);
  }
  return null;
}

/**
 * Conecta-se ao endpoint de Server-Sent Events (SSE) para transmissão em tempo real do guia gerado por IA.
 *
 * @param {object} payload - Dados do destino, dias_estadia, estilo_viagem, clima e atrativos
 * @param {function} onChunk - Callback executado a cada novo fragmento de texto recebido: (textoAcumulado, novoChunk) => void
 * @param {function} onComplete - Callback de conclusão: (textoFinal) => void
 * @param {function} [onError] - Callback em caso de erro na transmissão
 * @param {AbortSignal} [signal] - Sinal de cancelamento do leitor
 */
export async function streamGuiaIA(
  payload,
  onChunk,
  onComplete,
  onError,
  signal = null
) {
  let textoAcumulado = '';
  try {
    const res = await fetch(`${activeBaseUrl}/api/v1/roteiros/stream-guia`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
      signal,
    });

    if (!res.ok) {
      throw new Error(`Falha no streaming do guia (HTTP ${res.status})`);
    }

    if (!res.body) {
      throw new Error('ReadableStream não suportado neste ambiente.');
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const linhas = buffer.split('\n');
      buffer = linhas.pop() || '';

      for (const linha of linhas) {
        const linhaTrim = linha.trim();
        if (linhaTrim.startsWith('data:')) {
          const jsonStr = linhaTrim.slice(5).trim();
          if (!jsonStr) continue;
          try {
            const parsed = JSON.parse(jsonStr);
            if (parsed.chunk) {
              textoAcumulado += parsed.chunk;
              onChunk?.(textoAcumulado, parsed.chunk);
            }
            if (parsed.done) {
              onComplete?.(textoAcumulado);
              return textoAcumulado;
            }
          } catch {
            textoAcumulado += jsonStr;
            onChunk?.(textoAcumulado, jsonStr);
          }
        }
      }
    }

    onComplete?.(textoAcumulado);
    return textoAcumulado;
  } catch (err) {
    if (err.name === 'AbortError') {
      return textoAcumulado;
    }
    onError?.(err);
    throw err;
  }
}

/**
 * Exporta a rota rodoviária no formato GPX 1.1 para dispositivos GPS (Garmin, Strava, OsmAnd).
 * Dispara automaticamente o download do arquivo .gpx no navegador.
 */
export async function exportarGPXAPI(payload) {
  const url = `${activeBaseUrl}/api/v1/roteiros/exportar/gpx`;
  const res = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Client-Version': '2.0.0',
    },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Erro ao exportar GPX (HTTP ${res.status})`);
  }

  const blob = await res.blob();
  const blobUrl = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = blobUrl;

  const disposition = res.headers.get('Content-Disposition');
  let filename = 'roteiro_gps.gpx';
  if (disposition && disposition.includes('filename=')) {
    const match = disposition.match(/filename="?([^"]+)"?/);
    if (match && match[1]) filename = match[1];
  } else if (payload.origem && payload.destino) {
    const limpo = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '_');
    filename = `roteiro_${limpo(payload.origem)}_para_${limpo(payload.destino)}.gpx`;
  }

  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.URL.revokeObjectURL(blobUrl);
  return filename;
}
