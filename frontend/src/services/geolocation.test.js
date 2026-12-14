import { describe, it, expect } from 'vitest';
import {
  calcularDistanciaKm,
  getSugestoesPorRaio,
  obterCoordenadasAproximadas,
  CATALOGO_DESTINOS_BRASIL,
} from './geolocation';

describe('Serviço de Geolocalização e Sugestões Inteligentes de Destinos', () => {
  describe('calcularDistanciaKm (Fórmula de Haversine)', () => {
    it('deve calcular a distância com precisão entre duas coordenadas', () => {
      // Piripiri (PI) -> Pedro II (PI) ~ 38 km
      const dist = calcularDistanciaKm(-4.2733, -41.7769, -4.4258, -41.4586);
      expect(dist).toBeGreaterThanOrEqual(35);
      expect(dist).toBeLessThanOrEqual(42);
    });

    it('deve retornar 0 para o mesmo ponto', () => {
      const dist = calcularDistanciaKm(-4.2733, -41.7769, -4.2733, -41.7769);
      expect(dist).toBe(0);
    });
  });

  describe('getSugestoesPorRaio (Destinos acima de 400 km)', () => {
    it('deve sugerir até 4 destinos com distância mínima de 400 km a partir de Piripiri', () => {
      const sugestoes = getSugestoesPorRaio(-4.2733, -41.7769, 'Piripiri', 400);

      expect(sugestoes.length).toBeGreaterThan(0);
      expect(sugestoes.length).toBeLessThanOrEqual(4);

      // Todos os destinos recomendados devem ter distância >= 400 km
      sugestoes.forEach((dest) => {
        expect(dest.distanciaKm).toBeGreaterThanOrEqual(400);
        expect(dest.destino.toLowerCase()).not.toBe('piripiri');
      });

      // Devem estar ordenados de forma crescente por proximidade a partir de 400 km
      for (let i = 0; i < sugestoes.length - 1; i++) {
        expect(sugestoes[i].distanciaKm).toBeLessThanOrEqual(sugestoes[i + 1].distanciaKm);
      }

      // O primeiro destino deve ser Juazeiro do Norte (~425 km)
      expect(sugestoes[0].destino).toBe('Juazeiro do Norte');
    });

    it('deve sugerir destinos acima de 400 km a partir de Teresina', () => {
      const sugestoes = getSugestoesPorRaio(-5.0919, -42.8034, 'Teresina', 400);

      expect(sugestoes.length).toBe(4);
      sugestoes.forEach((dest) => {
        expect(dest.distanciaKm).toBeGreaterThanOrEqual(400);
        expect(dest.destino.toLowerCase()).not.toBe('teresina');
      });
    });

    it('deve retornar fallback gracioso quando coordenadas forem nulas', () => {
      const sugestoes = getSugestoesPorRaio(null, null, 'Piripiri');
      expect(sugestoes.length).toBe(4);
      expect(sugestoes[0].distanciaAprox).toBe('Rota Turística');
    });
  });

  describe('obterCoordenadasAproximadas', () => {
    it('deve encontrar coordenadas de cidades cadastradas no catálogo', () => {
      const coords = obterCoordenadasAproximadas('Juazeiro do Norte', 'CE');
      expect(coords).not.toBeNull();
      expect(coords.cidade).toBe('Juazeiro do Norte');
      expect(coords.uf).toBe('CE');
      expect(coords.lat).toBeCloseTo(-7.2133, 2);
    });

    it('deve retornar null para cidades desconhecidas fora do fallback', () => {
      const coords = obterCoordenadasAproximadas('CidadeInexistenteXYZ', 'ZZ');
      expect(coords).toBeNull();
    });
  });
});
