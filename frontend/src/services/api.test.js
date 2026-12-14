import { describe, it, expect, vi, beforeEach } from 'vitest';
import { rotasCache, limparCacheRotas } from './api';

describe('Camada de Cache em Memória e Deduplicação da API', () => {
  beforeEach(() => {
    limparCacheRotas();
  });

  it('deve armazenar e recuperar dados do cache', () => {
    rotasCache.set('rota:teste:1', { dados: 'ok' });
    const cached = rotasCache.get('rota:teste:1');
    expect(cached).toEqual({ dados: 'ok' });
  });

  it('deve retornar null para chaves não cadastradas ou após limparCacheRotas', () => {
    rotasCache.set('rota:teste:2', { dados: 'ok' });
    limparCacheRotas();
    expect(rotasCache.get('rota:teste:2')).toBeNull();
  });

  it('deve respeitar a expiração por TTL', () => {
    vi.useFakeTimers();
    try {
      rotasCache.set('rota:temporaria', { dados: 'temp' }, 1000); // 1s
      expect(rotasCache.get('rota:temporaria')).toEqual({ dados: 'temp' });

      // Avança 1.5s no tempo
      vi.advanceTimersByTime(1500);
      expect(rotasCache.get('rota:temporaria')).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('deve deduplicar requisições em voo com a mesma chave', async () => {
    let chamadasAoServidor = 0;
    const fetcher = async () => {
      chamadasAoServidor += 1;
      await new Promise((resolve) => setTimeout(resolve, 50));
      return { id: 100, rota: 'Piripiri-Fortaleza' };
    };

    // Dispara 3 requisições simultâneas com a mesma chave
    const [res1, res2, res3] = await Promise.all([
      rotasCache.fetchWithCache('chave-concorrente', fetcher),
      rotasCache.fetchWithCache('chave-concorrente', fetcher),
      rotasCache.fetchWithCache('chave-concorrente', fetcher),
    ]);

    expect(chamadasAoServidor).toBe(1);
    expect(res1).toEqual({ id: 100, rota: 'Piripiri-Fortaleza' });
    expect(res2).toEqual({ id: 100, rota: 'Piripiri-Fortaleza' });
    expect(res3).toEqual({ id: 100, rota: 'Piripiri-Fortaleza' });
  });

  it('deve permitir bypass de cache quando bypassCache for true', async () => {
    let chamadas = 0;
    const fetcher = async () => {
      chamadas += 1;
      return { contador: chamadas };
    };

    const res1 = await rotasCache.fetchWithCache('chave-bypass', fetcher);
    expect(res1.contador).toBe(1);

    // Segunda chamada sem bypass deve vir do cache
    const res2 = await rotasCache.fetchWithCache('chave-bypass', fetcher);
    expect(res2.contador).toBe(1);
    expect(chamadas).toBe(1);

    // Terceira chamada com bypassCache: true deve buscar novamente
    const res3 = await rotasCache.fetchWithCache('chave-bypass', fetcher, { bypassCache: true });
    expect(res3.contador).toBe(2);
    expect(chamadas).toBe(2);
  });
});
