import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import BotoesControleViagem from './BotoesControleViagem';

describe('Componente Acessível BotoesControleViagem (WCAG 2.1 AA)', () => {
  const mockRoteiro = {
    id: 'viagem-123',
    origem: 'Teresina, PI',
    destino: 'Fortaleza, CE',
    percurso: {
      distancia: '600 km',
      duracao: '8h 30min',
      geometria: [
        [-5.09, -42.8],
        [-3.73, -38.5],
      ],
    },
    clima: {
      temperatura: '29°C',
      condicao: 'Ensolarado',
    },
  };

  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('não deve renderizar nada se não houver origem e destino', () => {
    const { container } = render(<BotoesControleViagem roteiro={null} dadosMapa={null} />);
    expect(container.firstChild).toBeNull();
  });

  it('deve renderizar os botões principais de controle no toolbar', () => {
    render(
      <BotoesControleViagem
        roteiro={mockRoteiro}
        dadosMapa={null}
        onExcluirViagem={vi.fn()}
      />
    );

    const toolbar = screen.getByRole('toolbar', { name: /ações de controle do roteiro/i });
    expect(toolbar).toBeInTheDocument();

    // Link para Google Maps
    const mapsLink = screen.getByRole('link', { name: /abrir rota no google maps/i });
    expect(mapsLink).toBeInTheDocument();
    expect(mapsLink).toHaveAttribute('target', '_blank');
    expect(mapsLink.getAttribute('href')).toContain('maps/dir');

    // Link para WhatsApp
    const whatsappLink = screen.getByRole('link', { name: /compartilhar resumo da viagem no whatsapp/i });
    expect(whatsappLink).toBeInTheDocument();
    expect(whatsappLink).toHaveAttribute('target', '_blank');
    expect(whatsappLink.getAttribute('href')).toContain('whatsapp.com');

    // Botão de Imprimir
    const printBtn = screen.getByRole('button', { name: /imprimir relatório da viagem/i });
    expect(printBtn).toBeInTheDocument();

    // Botão de Excluir
    const deleteBtn = screen.getByRole('button', { name: /excluir roteiro de teresina, pi para fortaleza, ce/i });
    expect(deleteBtn).toBeInTheDocument();
  });

  it('deve chamar window.print ao clicar em Imprimir', () => {
    const printSpy = vi.spyOn(window, 'print').mockImplementation(() => {});

    render(
      <BotoesControleViagem
        roteiro={mockRoteiro}
        dadosMapa={null}
        onExcluirViagem={vi.fn()}
      />
    );

    const printBtn = screen.getByRole('button', { name: /imprimir relatório da viagem/i });
    fireEvent.click(printBtn);

    expect(printSpy).toHaveBeenCalledTimes(1);
  });

  it('deve solicitar confirmação e disparar onExcluirViagem ao confirmar', () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true);
    const handleExcluir = vi.fn();

    render(
      <BotoesControleViagem
        roteiro={mockRoteiro}
        dadosMapa={null}
        onExcluirViagem={handleExcluir}
      />
    );

    const deleteBtn = screen.getByRole('button', { name: /excluir roteiro de teresina, pi para fortaleza, ce/i });
    fireEvent.click(deleteBtn);

    expect(confirmSpy).toHaveBeenCalledTimes(1);
    expect(handleExcluir).toHaveBeenCalledWith(mockRoteiro);
  });

  it('não deve disparar onExcluirViagem se o usuário cancelar a confirmação', () => {
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    const handleExcluir = vi.fn();

    render(
      <BotoesControleViagem
        roteiro={mockRoteiro}
        dadosMapa={null}
        onExcluirViagem={handleExcluir}
      />
    );

    const deleteBtn = screen.getByRole('button', { name: /excluir roteiro/i });
    fireEvent.click(deleteBtn);

    expect(handleExcluir).not.toHaveBeenCalled();
  });
});
