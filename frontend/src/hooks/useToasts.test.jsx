import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useToasts } from './useToasts';

describe('Hook useToasts', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('deve inicializar com lista de toasts vazia', () => {
    const { result } = renderHook(() => useToasts());
    expect(result.current.toasts).toEqual([]);
  });

  it('deve adicionar um toast com tipo padrão info', () => {
    const { result } = renderHook(() => useToasts());

    act(() => {
      result.current.addToast('Operação realizada com sucesso!');
    });

    expect(result.current.toasts).toHaveLength(1);
    expect(result.current.toasts[0].mensagem).toBe('Operação realizada com sucesso!');
    expect(result.current.toasts[0].tipo).toBe('info');
  });

  it('deve adicionar um toast com tipo personalizado', () => {
    const { result } = renderHook(() => useToasts());

    act(() => {
      result.current.addToast('Falha na conexão', 'error');
    });

    expect(result.current.toasts).toHaveLength(1);
    expect(result.current.toasts[0].mensagem).toBe('Falha na conexão');
    expect(result.current.toasts[0].tipo).toBe('error');
  });

  it('deve remover toast manualmente pelo id', () => {
    const { result } = renderHook(() => useToasts());

    act(() => {
      result.current.addToast('Mensagem 1');
    });

    const toastId = result.current.toasts[0].id;

    act(() => {
      result.current.removeToast(toastId);
    });

    expect(result.current.toasts).toHaveLength(0);
  });

  it('deve dispensar automaticamente o toast após 4.5 segundos', () => {
    const { result } = renderHook(() => useToasts());

    act(() => {
      result.current.addToast('Mensagem temporária');
    });

    expect(result.current.toasts).toHaveLength(1);

    // Avança 4.5 segundos
    act(() => {
      vi.advanceTimersByTime(4500);
    });

    expect(result.current.toasts).toHaveLength(0);
  });
});
