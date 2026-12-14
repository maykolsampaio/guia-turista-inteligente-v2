/**
 * Definições e Contratos de Dados do Domínio (TypeScript JSDoc & Runtime Validators)
 * Sincronizados com os Schemas Pydantic do Backend FastAPI.
 */

/**
 * @typedef {Object} Usuario
 * @property {string} id - Identificador único do usuário ou visitante
 * @property {string} [nome] - Nome legível do usuário
 * @property {string} [email] - E-mail vinculado (em caso de login Google)
 * @property {string} [picture] - URL do avatar/foto de perfil
 * @property {'visitante' | 'google'} [tipo] - Categoria da sessão de autenticação
 */

/**
 * @typedef {Object} Coordenadas
 * @property {number} latitude - Latitude decimal
 * @property {number} longitude - Longitude decimal
 * @property {string} [nome_formatado] - Descrição amigável do local
 */

/**
 * @typedef {Object} ClimaInfo
 * @property {string} temperatura - Temperatura formatada (ex: '28.5°C')
 * @property {string} condicao - Condição atmosférica descritiva (ex: 'Céu Limpo')
 * @property {string} icone - Emoji ou código do ícone climático
 * @property {string} [vento] - Velocidade do vento
 * @property {string} [sensacao] - Sensação térmica
 * @property {'sucesso' | 'erro_timeout' | 'fallback'} status - Estado da coleta meteorológica
 */

/**
 * @typedef {Object} PercursoInfo
 * @property {string} distancia - Distância formatada (ex: '430.5 km')
 * @property {number} distancia_km - Distância numérica em quilômetros
 * @property {string} duracao - Tempo estimado formatado (ex: '5h 45min')
 * @property {number} duracao_segundos - Tempo estimado em segundos
 * @property {string[]} [passos] - Instruções passo a passo da rota
 * @property {Array<[number, number]>} [geometria] - Lista de coordenadas [lat, lon] do traçado rodoviário
 * @property {string} [status] - Status da rota OSRM
 */

/**
 * @typedef {Object} RoteiroViagem
 * @property {string} id - Identificador único da viagem
 * @property {string} origem - Cidade e UF de partida (ex: 'Piripiri, PI')
 * @property {string} destino - Cidade e UF de chegada (ex: 'Fortaleza, CE')
 * @property {Coordenadas} [origem_coords] - Geometria de partida
 * @property {Coordenadas} [destino_coords] - Geometria de chegada
 * @property {ClimaInfo} [clima] - Dados climáticos do destino
 * @property {PercursoInfo} [percurso] - Informações rodoviárias
 * @property {string} [guia_turistico] - Guia detalhado gerado com IA
 * @property {string[]} [atrativos_recomendados] - Lista de pontos turísticos sugeridos
 * @property {string[]} [atrativos_visitados] - Lista de pontos marcados como visitados
 * @property {string[]} [gastronomia_recomendada] - Restaurantes e culinária sugerida
 * @property {string[]} [gastronomia_visitada] - Restaurantes marcados como visitados
 * @property {number} [dias_estadia] - Quantidade de dias da viagem planejada
 * @property {string} [estilo_viagem] - Perfil do viajante (cultural, gastronomico, ecoturismo, etc.)
 */

/**
 * Validador defensivo de Roteiro em tempo de execução.
 * @param {unknown} data
 * @returns {boolean}
 */
export function isRoteiroValido(data) {
  if (!data || typeof data !== 'object') return false;
  const r = /** @type {Record<string, unknown>} */ (data);
  return (
    typeof r.id === 'string' &&
    typeof r.origem === 'string' &&
    typeof r.destino === 'string'
  );
}

/**
 * Validador defensivo de Usuário em tempo de execução.
 * @param {unknown} data
 * @returns {boolean}
 */
export function isUsuarioValido(data) {
  if (!data || typeof data !== 'object') return false;
  const u = /** @type {Record<string, unknown>} */ (data);
  return typeof u.id === 'string' && u.id.trim().length > 0;
}

/**
 * Validador defensivo de Custos de Viagem.
 * @param {unknown} data
 * @returns {boolean}
 */
export function isCustosValido(data) {
  if (!data || typeof data !== 'object') return false;
  const c = /** @type {Record<string, unknown>} */ (data);
  return (
    typeof c.custo_total_rs === 'number' ||
    typeof c.combustivel_total_rs === 'number' ||
    typeof c.energia_total_rs === 'number'
  );
}
