import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ErrorBoundary from './ErrorBoundary';

function ComponenteComFalha({ deveFalhar }) {
  if (deveFalhar) {
    throw new Error('Falha simulada na renderização de componente');
  }
  return <div>Conteúdo renderizado com sucesso</div>;
}

describe('Componente ErrorBoundary', () => {
  it('deve renderizar os componentes filhos normalmente quando não houver falhas', () => {
    render(
      <ErrorBoundary>
        <ComponenteComFalha deveFalhar={false} />
      </ErrorBoundary>
    );

    expect(screen.getByText('Conteúdo renderizado com sucesso')).toBeInTheDocument();
  });

  it('deve capturar erro em componente filho e renderizar card de alerta acessível', () => {
    // Suprime o console.error esperado do React durante o erro simulado
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {});

    render(
      <ErrorBoundary title="Erro no Mapa Interativo">
        <ComponenteComFalha deveFalhar={true} />
      </ErrorBoundary>
    );

    expect(screen.getByRole('alert')).toBeInTheDocument();
    expect(screen.getByText('Erro no Mapa Interativo')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /tentar recarregar/i })).toBeInTheDocument();

    consoleSpy.mockRestore();
  });

  it('deve disparar onReset ao clicar no botão de tentar novamente', () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    const handleReset = vi.fn();

    render(
      <ErrorBoundary onReset={handleReset}>
        <ComponenteComFalha deveFalhar={true} />
      </ErrorBoundary>
    );

    const retryBtn = screen.getByRole('button', { name: /tentar recarregar/i });
    fireEvent.click(retryBtn);

    expect(handleReset).toHaveBeenCalledTimes(1);

    consoleSpy.mockRestore();
  });
});
