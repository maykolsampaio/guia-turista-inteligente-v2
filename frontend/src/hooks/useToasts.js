import { useState, useCallback } from 'react';

/**
 * Hook customizado para gerenciamento centralizado de notificações Toast.
 * 
 * Fornece interface reativa para adicionar e remover alertas efêmeros
 * com auto-dispensa em 4,5 segundos.
 */
export function useToasts() {
  const [toasts, setToasts] = useState([]);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback((mensagem, tipo = 'info') => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, mensagem, tipo }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  return {
    toasts,
    addToast,
    removeToast,
  };
}

export default useToasts;
