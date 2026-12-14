import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import HistoricoViagens from './HistoricoViagens';

describe('Componente Acessível HistoricoViagens (WCAG 2.1 AA)', () => {
  const mockViagens = [
    {
      id: 'viagem-1',
      origem: 'São Paulo, SP',
      destino: 'Rio de Janeiro, RJ',
      criado_em: '2026-10-19T10:00:00Z',
      percurso: { distancia: '430 km' },
      clima: { temperatura: '25°C', condicao: 'Ensolarado' },
    },
    {
      id: 'viagem-2',
      origem: 'Curitiba, PR',
      destino: 'Florianópolis, SC',
      criado_em: '2026-10-18T14:30:00Z',
      percurso: { distancia: '300 km' },
      clima: { temperatura: '22°C', condicao: 'Nublado' },
    },
  ];

  it('não deve exibir botão de atualizar no cabeçalho do histórico', () => {
    render(
      <HistoricoViagens
        viagens={mockViagens}
        onSelectViagem={vi.fn()}
        onExcluirViagem={vi.fn()}
      />
    );

    // O título deve estar presente
    expect(screen.getByRole('heading', { name: /Viagens Salvas/i })).toBeInTheDocument();
    expect(screen.getByText('Histórico de viagens salvas')).toBeInTheDocument();

    // O botão Atualizar NÃO deve existir
    const botaoAtualizar = screen.queryByRole('button', { name: /recarregar histórico/i });
    expect(botaoAtualizar).toBeNull();
    expect(screen.queryByText(/Atualizar/i)).toBeNull();
  });

  it('deve exibir mensagem amigável quando a lista de viagens estiver vazia', () => {
    render(
      <HistoricoViagens
        viagens={[]}
        onSelectViagem={vi.fn()}
      />
    );

    expect(screen.getByText(/Nenhuma viagem registrada ainda/i)).toBeInTheDocument();
  });

  it('deve acionar onSelectViagem ao clicar no card de uma viagem salva', () => {
    const handleSelect = vi.fn();
    render(
      <HistoricoViagens
        viagens={mockViagens}
        onSelectViagem={handleSelect}
      />
    );

    const cardViagem = screen.getByRole('button', {
      name: /Carregar roteiro de São Paulo, SP para Rio de Janeiro, RJ/i,
    });
    fireEvent.click(cardViagem);

    expect(handleSelect).toHaveBeenCalledTimes(1);
    expect(handleSelect).toHaveBeenCalledWith(mockViagens[0]);
  });

  it('deve acionar onExcluirViagem ao clicar no botão de excluir item do histórico', () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    const handleExcluir = vi.fn();
    render(
      <HistoricoViagens
        viagens={mockViagens}
        onSelectViagem={vi.fn()}
        onExcluirViagem={handleExcluir}
      />
    );

    const btnExcluir = screen.getByRole('button', {
      name: /Excluir viagem de São Paulo, SP para Rio de Janeiro, RJ/i,
    });
    fireEvent.click(btnExcluir);

    expect(handleExcluir).toHaveBeenCalledTimes(1);
    expect(handleExcluir).toHaveBeenCalledWith(mockViagens[0]);
  });
});
