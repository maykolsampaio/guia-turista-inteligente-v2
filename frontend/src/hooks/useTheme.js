import { useState, useEffect, useCallback } from 'react';

/**
 * Hook customizado para controle de tema (Claro / Escuro).
 * 
 * Detecta preferências do sistema operacional, sincroniza com localStorage
 * e reflete o token no atributo 'data-theme' do elemento raiz HTML.
 */
export function useTheme() {
  const [theme, setTheme] = useState(() => {
    try {
      const salvo = localStorage.getItem('guia_turista_theme');
      if (salvo === 'light' || salvo === 'dark') return salvo;
      return window.matchMedia?.('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    } catch {
      return 'dark';
    }
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('guia_turista_theme', theme);
    } catch {
      /* ignore */
    }
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  return {
    theme,
    toggleTheme,
    setTheme,
  };
}

export default useTheme;
