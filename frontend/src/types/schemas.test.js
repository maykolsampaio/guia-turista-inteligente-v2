import { describe, it, expect } from 'vitest';
import { isRoteiroValido, isUsuarioValido, isCustosValido } from './schemas';

describe('Validação de Schemas e Contratos de Dados', () => {
  describe('isRoteiroValido', () => {
    it('deve validar com sucesso um roteiro completo', () => {
      const roteiro = {
        id: 'viagem-123',
        origem: 'Piripiri, PI',
        destino: 'Fortaleza, CE',
      };
      expect(isRoteiroValido(roteiro)).toBe(true);
    });

    it('deve rejeitar valores nulos, indefinidos ou tipos primitivos', () => {
      expect(isRoteiroValido(null)).toBe(false);
      expect(isRoteiroValido(undefined)).toBe(false);
      expect(isRoteiroValido('string-invalida')).toBe(false);
      expect(isRoteiroValido(12345)).toBe(false);
    });

    it('deve rejeitar objetos sem id, origem ou destino', () => {
      expect(isRoteiroValido({ origem: 'A', destino: 'B' })).toBe(false);
      expect(isRoteiroValido({ id: '1', destino: 'B' })).toBe(false);
      expect(isRoteiroValido({ id: '1', origem: 'A' })).toBe(false);
    });
  });

  describe('isUsuarioValido', () => {
    it('deve validar usuário com id válido', () => {
      expect(isUsuarioValido({ id: 'visitante-abc' })).toBe(true);
      expect(isUsuarioValido({ id: 'google-109238', nome: 'João' })).toBe(true);
    });

    it('deve rejeitar usuário sem id ou com id vazio', () => {
      expect(isUsuarioValido({})).toBe(false);
      expect(isUsuarioValido({ id: '' })).toBe(false);
      expect(isUsuarioValido({ id: '   ' })).toBe(false);
      expect(isUsuarioValido(null)).toBe(false);
    });
  });

  describe('isCustosValido', () => {
    it('deve validar objeto de custos com custo_total_rs numérico', () => {
      expect(isCustosValido({ custo_total_rs: 250.75 })).toBe(true);
      expect(isCustosValido({ combustivel_total_rs: 180.0 })).toBe(true);
      expect(isCustosValido({ energia_total_rs: 90.0 })).toBe(true);
    });

    it('deve rejeitar custos vazios ou inválidos', () => {
      expect(isCustosValido(null)).toBe(false);
      expect(isCustosValido({})).toBe(false);
      expect(isCustosValido({ custo_total_rs: '250' })).toBe(false);
    });
  });
});
