/**
 * Serviço de Geolocalização e Sugestões Inteligentes de Viagens
 * Filtro geodésico para destinos acima de 400 km via fórmula de Haversine (Máximo 4 recomendações).
 */

export const CATALOGO_DESTINOS_BRASIL = [
  // Piauí, Ceará, Maranhão e Nordeste Setentrional (Próximos a Piripiri / Teresina / Fortaleza)
  { destino: 'Piripiri', destinoUf: 'PI', lat: -4.2733, lon: -41.7769, tag: 'Sete Cidades & Açude Caldeirão' },
  { destino: 'Pedro II', destinoUf: 'PI', lat: -4.4258, lon: -41.4586, tag: 'Capital da Opala & Mirante' },
  { destino: 'Ubajara', destinoUf: 'CE', lat: -3.8569, lon: -40.9236, tag: 'Parque Nacional & Bondinho' },
  { destino: 'Parnaíba', destinoUf: 'PI', lat: -2.9039, lon: -41.7767, tag: 'Delta do Parnaíba & Dunas' },
  { destino: 'Barra Grande', destinoUf: 'PI', lat: -2.9133, lon: -41.3533, tag: 'Praias de Charme & Kitesurf' },
  { destino: 'Teresina', destinoUf: 'PI', lat: -5.0919, lon: -42.8034, tag: 'Encontro dos Rios & Gastronomia' },
  { destino: 'Jericoacoara', destinoUf: 'CE', lat: -2.7958, lon: -40.5139, tag: 'Lagoa do Paraíso & Pôr do Sol' },
  { destino: 'Barreirinhas', destinoUf: 'MA', lat: -2.7486, lon: -42.8272, tag: 'Lençóis Maranhenses & Rios' },
  { destino: 'São Luís', destinoUf: 'MA', lat: -2.5307, lon: -44.3068, tag: 'Centro Histórico & Reggae' },
  { destino: 'Fortaleza', destinoUf: 'CE', lat: -3.7172, lon: -38.5434, tag: 'Praia do Futuro & Humor' },
  { destino: 'Guaramiranga', destinoUf: 'CE', lat: -4.2636, lon: -38.9325, tag: 'Suíça Cearense & Clima Frio' },
  { destino: 'Canoa Quebrada', destinoUf: 'CE', lat: -4.5278, lon: -37.7033, tag: 'Falésias Vermelhas & Jangadas' },
  { destino: 'São Raimundo Nonato', destinoUf: 'PI', lat: -9.0150, lon: -42.6992, tag: 'Serra da Capivara & Pinturas Rupestres' },
  { destino: 'Juazeiro do Norte', destinoUf: 'CE', lat: -7.2133, lon: -39.3150, tag: 'Cultura Popular & Padre Cícero' },

  // Demais Estados do Nordeste
  { destino: 'Natal', destinoUf: 'RN', lat: -5.7945, lon: -35.2110, tag: 'Dunas de Genipabu & Sol' },
  { destino: 'Pipa', destinoUf: 'RN', lat: -6.2300, lon: -35.0500, tag: 'Golfinhos & Falésias' },
  { destino: 'João Pessoa', destinoUf: 'PB', lat: -7.1195, lon: -34.8450, tag: 'Ponta do Seixas & Pôr do Sol' },
  { destino: 'Recife', destinoUf: 'PE', lat: -8.0476, lon: -34.8770, tag: 'Frevo & Marco Zero' },

  { destino: 'Olinda', destinoUf: 'PE', lat: -8.0089, lon: -34.8553, tag: 'Ladeiras Históricas & Carnaval' },
  { destino: 'Porto de Galinhas', destinoUf: 'PE', lat: -8.5066, lon: -35.0028, tag: 'Piscinas Naturais de Jangada' },
  { destino: 'Maceió', destinoUf: 'AL', lat: -9.6658, lon: -35.7353, tag: 'Orla Marítima & Águas Verdes' },
  { destino: 'Maragogi', destinoUf: 'AL', lat: -9.0122, lon: -35.2217, tag: 'Galés de Maragogi' },
  { destino: 'Aracaju', destinoUf: 'SE', lat: -10.9472, lon: -37.0731, tag: 'Orla de Atalaia & Culinária' },
  { destino: 'Salvador', destinoUf: 'BA', lat: -12.9714, lon: -38.5014, tag: 'Pelourinho & Axé' },
  { destino: 'Morro de São Paulo', destinoUf: 'BA', lat: -13.3822, lon: -38.9142, tag: 'Ilha Sem Carros & Piscinas' },
  { destino: 'Lençóis', destinoUf: 'BA', lat: -12.5636, lon: -41.3897, tag: 'Chapada Diamantina' },
  { destino: 'Porto Seguro', destinoUf: 'BA', lat: -16.4498, lon: -39.0647, tag: 'História do Brasil & Praias' },

  // Sudeste
  { destino: 'São Paulo', destinoUf: 'SP', lat: -23.5505, lon: -46.6333, tag: 'Metrópole & Gastronomia' },
  { destino: 'Campos do Jordão', destinoUf: 'SP', lat: -22.7394, lon: -45.5913, tag: 'Serra & Vinícolas' },
  { destino: 'Ubatuba', destinoUf: 'SP', lat: -23.4332, lon: -45.0834, tag: 'Praias & Natureza' },
  { destino: 'Rio de Janeiro', destinoUf: 'RJ', lat: -22.9068, lon: -43.1729, tag: 'Cristo & Praias Famosas' },
  { destino: 'Paraty', destinoUf: 'RJ', lat: -23.2178, lon: -44.7131, tag: 'Centro Histórico & Ilhas' },
  { destino: 'Petrópolis', destinoUf: 'RJ', lat: -22.5049, lon: -43.1798, tag: 'Cidade Imperial & Clima Frio' },
  { destino: 'Arraial do Cabo', destinoUf: 'RJ', lat: -22.9661, lon: -42.0278, tag: 'Caribe Brasileiro' },
  { destino: 'Búzios', destinoUf: 'RJ', lat: -22.7562, lon: -41.8885, tag: 'Charme & Vida Noturna' },
  { destino: 'Ouro Preto', destinoUf: 'MG', lat: -20.3856, lon: -43.5035, tag: 'Patrimônio Colonial' },
  { destino: 'Tiradentes', destinoUf: 'MG', lat: -21.1106, lon: -44.1786, tag: 'Gastronomia Mineira' },
  { destino: 'Belo Horizonte', destinoUf: 'MG', lat: -19.9167, lon: -43.9345, tag: 'Capital dos Botecos & Pampulha' },
  { destino: 'Capitólio', destinoUf: 'MG', lat: -20.6147, lon: -46.0503, tag: 'Cânions & Lago de Furnas' },

  // Sul
  { destino: 'Curitiba', destinoUf: 'PR', lat: -25.4290, lon: -49.2671, tag: 'Jardim Botânico & Parques' },
  { destino: 'Foz do Iguaçu', destinoUf: 'PR', lat: -25.5469, lon: -54.5882, tag: 'Cataratas do Iguaçu' },
  { destino: 'Florianópolis', destinoUf: 'SC', lat: -27.5954, lon: -48.5480, tag: 'Ilha da Magia & Surf' },
  { destino: 'Balneário Camboriú', destinoUf: 'SC', lat: -26.9926, lon: -48.6353, tag: 'Arranha-céus & Litoral' },
  { destino: 'Gramado', destinoUf: 'RS', lat: -29.3746, lon: -50.8764, tag: 'Serra Gaúcha & Chocolates' },

  // Centro-Oeste e Norte
  { destino: 'Brasília', destinoUf: 'DF', lat: -15.7975, lon: -47.8919, tag: 'Arquitetura Monumental' },
  { destino: 'Pirenópolis', destinoUf: 'GO', lat: -15.8525, lon: -48.9592, tag: 'Cachoeiras & Gastronomia' },
  { destino: 'Caldas Novas', destinoUf: 'GO', lat: -17.7444, lon: -48.6253, tag: 'Águas Termais' },
  { destino: 'Alto Paraíso de Goiás', destinoUf: 'GO', lat: -14.1331, lon: -47.5147, tag: 'Chapada dos Veadeiros' },
  { destino: 'Bonito', destinoUf: 'MS', lat: -21.1256, lon: -56.4822, tag: 'Flutuação em Rios Cristalinos' },
  { destino: 'Jalapão', destinoUf: 'TO', lat: -10.5408, lon: -46.4217, tag: 'Fervedouros & Dunas' },
  { destino: 'Belém', destinoUf: 'PA', lat: -1.4558, lon: -48.4902, tag: 'Ver-o-Peso & Gastronomia' },
];

const ESTADOS_MAP = {
  Acre: 'AC',
  Alagoas: 'AL',
  Amapá: 'AP',
  Amazonas: 'AM',
  Bahia: 'BA',
  Ceará: 'CE',
  'Distrito Federal': 'DF',
  'Espírito Santo': 'ES',
  Goiás: 'GO',
  Maranhão: 'MA',
  'Mato Grosso': 'MT',
  'Mato Grosso do Sul': 'MS',
  'Minas Gerais': 'MG',
  Pará: 'PA',
  Paraíba: 'PB',
  Paraná: 'PR',
  Pernambuco: 'PE',
  Piauí: 'PI',
  'Rio de Janeiro': 'RJ',
  'Rio Grande do Norte': 'RN',
  'Rio Grande do Sul': 'RS',
  Rondônia: 'RO',
  Roraima: 'RR',
  'Santa Catarina': 'SC',
  'São Paulo': 'SP',
  Sergipe: 'SE',
  Tocantins: 'TO',
};

/**
 * Calcula a distância geodésica em quilômetros entre duas coordenadas (Fórmula de Haversine).
 */
export function calcularDistanciaKm(lat1, lon1, lat2, lon2) {
  const R = 6371; // Raio da Terra em km
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) *
      Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return Math.round(R * c);
}

/**
 * Obtém as coordenadas atuais do navegador e descobre Cidade e UF via Reverse Geocoding.
 */
export async function detectarLocalizacaoNavegador() {
  if (!navigator.geolocation) {
    throw new Error('Geolocalização não é suportada por este navegador.');
  }

  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const { latitude, longitude } = position.coords;
        try {
          const res = await fetch(
            `https://nominatim.openstreetmap.org/reverse?format=json&lat=${latitude}&lon=${longitude}&addressdetails=1`,
            {
              headers: {
                'Accept-Language': 'pt-BR,pt;q=0.9',
              },
              signal: AbortSignal.timeout(6000),
            }
          );

          if (res.ok) {
            const data = await res.json();
            const addr = data.address || {};
            const cidade =
              addr.city ||
              addr.town ||
              addr.municipality ||
              addr.village ||
              addr.county;
            const estado = addr.state || '';
            const uf = ESTADOS_MAP[estado];

            if (cidade && uf) {
              resolve({
                cidade,
                uf,
                latitude,
                longitude,
                descricaoFormatada: `${cidade}, ${uf}`,
              });
              return;
            }
          }
        } catch {
          // Continua para estimativa geodésica baseada nas coordenadas reais do GPS
        }

        // Fallback Inteligente: Encontra o destino mais próximo no catálogo pelas coordenadas GPS
        let destinoMaisProximo = CATALOGO_DESTINOS_BRASIL[0];
        let menorDistancia = Infinity;

        for (const dest of CATALOGO_DESTINOS_BRASIL) {
          const dist = calcularDistanciaKm(latitude, longitude, dest.lat, dest.lon);
          if (dist < menorDistancia) {
            menorDistancia = dist;
            destinoMaisProximo = dest;
          }
        }

        resolve({
          cidade: destinoMaisProximo.destino,
          uf: destinoMaisProximo.destinoUf,
          latitude,
          longitude,
          descricaoFormatada: `${destinoMaisProximo.destino}, ${destinoMaisProximo.destinoUf}`,
          geocodificacaoEstimada: true,
        });
      },
      (error) => {
        let msg = 'Não foi possível obter sua localização.';
        if (error.code === error.PERMISSION_DENIED) {
          msg = 'Permissão de localização negada no navegador.';
        } else if (error.code === error.POSITION_UNAVAILABLE) {
          msg = 'Sinal de GPS/Localização indisponível.';
        }
        reject(new Error(msg));
      },
      { timeout: 10000, enableHighAccuracy: true }
    );
  });
}

/**
 * Retorna EXATAMENTE ATÉ 4 SUGESTÕES de destinos recomendados com DISTÂNCIA ACIMA DE 400 KM.
 */
export function getSugestoesPorRaio(latitude, longitude, cidadeOrigem = '', distanciaMinimaKm = 400) {
  if (!latitude || !longitude) {
    return CATALOGO_DESTINOS_BRASIL.slice(0, 4).map((d) => ({
      ...d,
      distanciaKm: null,
      distanciaAprox: 'Rota Turística',
    }));
  }

  const cidadeNormalizada = cidadeOrigem.toLowerCase().trim();

  // 1. Calcula a distância geodésica real de todos os destinos do catálogo
  const destinosComDistancia = CATALOGO_DESTINOS_BRASIL.map((d) => {
    const dist = calcularDistanciaKm(latitude, longitude, d.lat, d.lon);
    return {
      ...d,
      distanciaKm: dist,
      distanciaAprox: `${dist} km`,
    };
  });

  // 2. Filtra por destinos com distância acima de 400 km e remove o próprio município de origem
  const destinosAcima400 = destinosComDistancia
    .filter((d) => d.distanciaKm >= distanciaMinimaKm)
    .filter((d) => d.destino.toLowerCase() !== cidadeNormalizada)
    .sort((a, b) => a.distanciaKm - b.distanciaKm);

  if (destinosAcima400.length > 0) {
    // Retorna exatamente as 4 primeiras recomendações mais próximas acima de 400 km
    return destinosAcima400.slice(0, 4);
  }

  // Fallback para os 4 destinos mais distantes
  return destinosComDistancia
    .filter((d) => d.destino.toLowerCase() !== cidadeNormalizada)
    .sort((a, b) => b.distanciaKm - a.distanciaKm)
    .slice(0, 4);
}

/**
 * Retorna coordenadas aproximadas de uma cidade/UF para posicionamento inicial do mapa.
 */
export function obterCoordenadasAproximadas(cidade, uf) {
  const normalizada = cidade?.toLowerCase().trim();
  const encontrada = CATALOGO_DESTINOS_BRASIL.find(
    (d) => d.destino.toLowerCase() === normalizada
  );
  if (encontrada) {
    return { lat: encontrada.lat, lon: encontrada.lon, cidade: encontrada.destino, uf: encontrada.destinoUf };
  }
  if (normalizada === 'piripiri' || (uf === 'PI' && !normalizada)) {
    return { lat: -4.2733, lon: -41.7769, cidade: 'Piripiri', uf: 'PI' };
  }
  return null;
}

