import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import RoteiroForm from './RoteiroForm';

// Mock de geolocalização para testes limpos e determinísticos
vi.mock('../services/geolocation', () => ({
  detectarLocalizacaoNavegador: vi.fn().mockResolvedValue({
    cidade: 'Teresina',
    uf: 'PI',
    latitude: -5.09,
    longitude: -42.8,
  }),
  getSugestoesPorRaio: vi.fn().mockReturnValue([]),
  CATALOGO_DESTINOS_BRASIL: [],
  obterCoordenadasAproximadas: vi.fn().mockReturnValue({ lat: -5.09, lon: -42.8 }),
}));

describe('Componente Acessível RoteiroForm - Perfil do Viajante (WCAG 2.1 AA)', () => {
  it('deve renderizar os perfis com role="checkbox" e Cultural e Gastronômico selecionados por padrão', async () => {
    await act(async () => {
      render(<RoteiroForm onSubmit={vi.fn()} />);
    });

    const btnCultural = screen.getByRole('checkbox', { name: /perfil de viagem cultural/i });
    const btnGastronomico = screen.getByRole('checkbox', { name: /perfil de viagem gastronômico/i });
    const btnEcoturismo = screen.getByRole('checkbox', { name: /perfil de viagem ecoturismo/i });
    const btnFamilia = screen.getByRole('checkbox', { name: /perfil de viagem família/i });
    const btnEconomico = screen.getByRole('checkbox', { name: /perfil de viagem econômico/i });

    expect(btnCultural).toBeInTheDocument();
    expect(btnGastronomico).toBeInTheDocument();
    expect(btnEcoturismo).toBeInTheDocument();
    expect(btnFamilia).toBeInTheDocument();
    expect(btnEconomico).toBeInTheDocument();

    // Por padrão, Cultural e Gastronômico estão ativos
    expect(btnCultural).toHaveAttribute('aria-checked', 'true');
    expect(btnCultural).toHaveClass('active');
    expect(btnGastronomico).toHaveAttribute('aria-checked', 'true');
    expect(btnGastronomico).toHaveClass('active');
    expect(btnEcoturismo).toHaveAttribute('aria-checked', 'false');
    expect(btnFamilia).toHaveAttribute('aria-checked', 'false');
    expect(btnEconomico).toHaveAttribute('aria-checked', 'false');
  });

  it('deve permitir selecionar múltiplos perfis de viagem simultaneamente', async () => {
    await act(async () => {
      render(<RoteiroForm onSubmit={vi.fn()} />);
    });

    const btnCultural = screen.getByRole('checkbox', { name: /perfil de viagem cultural/i });
    const btnGastronomico = screen.getByRole('checkbox', { name: /perfil de viagem gastronômico/i });
    const btnEcoturismo = screen.getByRole('checkbox', { name: /perfil de viagem ecoturismo/i });

    // Ambos já iniciam ativos
    expect(btnCultural).toHaveAttribute('aria-checked', 'true');
    expect(btnGastronomico).toHaveAttribute('aria-checked', 'true');

    // Clica em Ecoturismo para adicionar o terceiro
    await act(async () => {
      fireEvent.click(btnEcoturismo);
    });
    expect(btnCultural).toHaveAttribute('aria-checked', 'true');
    expect(btnGastronomico).toHaveAttribute('aria-checked', 'true');
    expect(btnEcoturismo).toHaveAttribute('aria-checked', 'true');
  });

  it('não deve permitir desmarcar o único perfil restante garantindo de 1 a todos selecionados', async () => {
    const handleToast = vi.fn();
    await act(async () => {
      render(<RoteiroForm onSubmit={vi.fn()} onToast={handleToast} />);
    });

    const btnCultural = screen.getByRole('checkbox', { name: /perfil de viagem cultural/i });
    const btnGastronomico = screen.getByRole('checkbox', { name: /perfil de viagem gastronômico/i });

    // Desmarca Gastronômico primeiro, deixando apenas Cultural ativo
    await act(async () => {
      fireEvent.click(btnGastronomico);
    });
    expect(btnGastronomico).toHaveAttribute('aria-checked', 'false');
    expect(btnCultural).toHaveAttribute('aria-checked', 'true');

    // Tenta desmarcar o único perfil ativo restante (Cultural)
    await act(async () => {
      fireEvent.click(btnCultural);
    });

    // Deve permanecer selecionado
    expect(btnCultural).toHaveAttribute('aria-checked', 'true');
    expect(handleToast).toHaveBeenCalledWith(
      expect.stringContaining('Ao menos um perfil de viajante deve permanecer selecionado'),
      'info'
    );
  });

  it('deve permitir selecionar todos os 5 perfis de viajante', async () => {
    await act(async () => {
      render(<RoteiroForm onSubmit={vi.fn()} />);
    });

    const opcoes = ['Ecoturismo', 'Família', 'Econômico'];
    for (const label of opcoes) {
      const btn = screen.getByRole('checkbox', { name: new RegExp(`perfil de viagem ${label}`, 'i') });
      await act(async () => {
        fireEvent.click(btn);
      });
    }

    const checkboxes = screen.getAllByRole('checkbox');
    expect(checkboxes.length).toBe(5);
    checkboxes.forEach((cb) => {
      expect(cb).toHaveAttribute('aria-checked', 'true');
      expect(cb).toHaveClass('active');
    });
  });

  it('deve enviar múltiplos perfis no payload ao submeter o formulário', async () => {
    const handleSubmit = vi.fn();
    await act(async () => {
      render(<RoteiroForm onSubmit={handleSubmit} />);
    });

    // Cultural e Gastronômico já estão selecionados por padrão
    // Submete o formulário diretamente
    const submitBtn = screen.getByRole('button', { name: /planejar viagem/i });
    await act(async () => {
      fireEvent.click(submitBtn);
    });

    expect(handleSubmit).toHaveBeenCalledTimes(1);
    const payload = handleSubmit.mock.calls[0][0];
    expect(payload.estilo_viagem).toBe('cultural,gastronomico');
    expect(payload.estilos_viagem).toEqual(['cultural', 'gastronomico']);
    expect(payload.preferencia_rota).toBe('custo_beneficio');
  });

  it('não deve exibir opções manuais de critério de rota no formulário e envia preferencia_rota padrão', async () => {
    const handleSubmit = vi.fn();
    await act(async () => {
      render(<RoteiroForm onSubmit={handleSubmit} />);
    });

    // Garante ausência do seletor de rotas federais no formulário
    expect(screen.queryByRole('radio', { name: /mais rodovias federais/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('radio', { name: /melhor custo-benefício/i })).not.toBeInTheDocument();

    const submitBtn = screen.getByRole('button', { name: /planejar viagem/i });
    await act(async () => {
      fireEvent.click(submitBtn);
    });

    expect(handleSubmit).toHaveBeenCalledTimes(1);
    const payload = handleSubmit.mock.calls[0][0];
    expect(payload.preferencia_rota).toBe('custo_beneficio');
  });

  it('deve renderizar o bloco de sugestões acima de 400 km e permitir selecionar um destino sugerido', async () => {
    const { getSugestoesPorRaio } = await import('../services/geolocation');
    getSugestoesPorRaio.mockReturnValueOnce([
      { destino: 'Juazeiro do Norte', destinoUf: 'CE', distanciaKm: 425, distanciaAprox: '425 km', tag: 'Cultura' },
      { destino: 'Canoa Quebrada', destinoUf: 'CE', distanciaKm: 453, distanciaAprox: '453 km', tag: 'Praias' },
    ]);

    await act(async () => {
      render(<RoteiroForm onSubmit={vi.fn()} />);
    });

    expect(screen.getByText(/sugestões \(acima de 400 km\):/i)).toBeInTheDocument();
    const btnCanoa = screen.getByRole('button', { name: /canoa quebrada/i });
    expect(btnCanoa).toBeInTheDocument();

    await act(async () => {
      fireEvent.click(btnCanoa);
    });

    const inputDestino = screen.getByLabelText(/cidade de destino/i);
    expect(inputDestino.value).toBe('Canoa Quebrada');
  });
});

