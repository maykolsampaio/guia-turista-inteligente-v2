import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import Toast from './Toast';

describe('Componente Acessível Toast (WCAG 2.1 AA)', () => {
  it('não deve renderizar nada se a lista de toasts for vazia', () => {
    const { container } = render(<Toast toasts={[]} onRemove={() => {}} />);
    expect(container.firstChild).toBeNull();
  });

  it('deve renderizar toast de erro com role="alert" e aria-live="assertive"', () => {
    const toasts = [
      { id: '1', mensagem: 'Erro ao carregar mapa rodoviário', tipo: 'error' },
    ];
    render(<Toast toasts={toasts} onRemove={() => {}} />);

    const alertElement = screen.getByRole('alert');
    expect(alertElement).toBeInTheDocument();
    expect(alertElement).toHaveAttribute('aria-live', 'assertive');
    expect(screen.getByText('Erro ao carregar mapa rodoviário')).toBeInTheDocument();
  });

  it('deve renderizar toast informativo com role="status" e aria-live="polite"', () => {
    const toasts = [
      { id: '2', mensagem: 'Roteiro gerado com sucesso!', tipo: 'success' },
    ];
    render(<Toast toasts={toasts} onRemove={() => {}} />);

    const statusElement = screen.getByRole('status');
    expect(statusElement).toBeInTheDocument();
    expect(statusElement).toHaveAttribute('aria-live', 'polite');
    expect(screen.getByText('Roteiro gerado com sucesso!')).toBeInTheDocument();
  });

  it('deve acionar o callback onRemove ao clicar no botão de fechar acessível', () => {
    const handleRemove = vi.fn();
    const toasts = [
      { id: 'toast-42', mensagem: 'Notificação teste', tipo: 'info' },
    ];
    render(<Toast toasts={toasts} onRemove={handleRemove} />);

    const closeBtn = screen.getByRole('button', { name: /fechar notificação/i });
    expect(closeBtn).toBeInTheDocument();

    fireEvent.click(closeBtn);
    expect(handleRemove).toHaveBeenCalledTimes(1);
    expect(handleRemove).toHaveBeenCalledWith('toast-42');
  });
});
