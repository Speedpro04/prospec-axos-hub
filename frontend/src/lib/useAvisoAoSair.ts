import { useEffect, useState } from "react";

/**
 * Segura a saída da tela com mudanças sem salvar: fechar a aba (aviso do navegador) e os links
 * do próprio painel (devolve o destino para a tela perguntar). O BrowserRouter não tem useBlocker,
 * então o botão Voltar do navegador não passa por aqui.
 */
export function useAvisoAoSair(sujo: boolean) {
  const [destino, setDestino] = useState<string | null>(null);

  useEffect(() => {
    if (!sujo) return;
    const antesDeFechar = (e: BeforeUnloadEvent) => e.preventDefault();
    const clique = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as Element | null)?.closest?.("a[href]");
      if (!(a instanceof HTMLAnchorElement) || a.target === "_blank" || a.origin !== window.location.origin) return;
      if (a.pathname + a.search === window.location.pathname + window.location.search) return;
      // fase de captura no document: chega antes do onClick do Link (que fica na raiz do React)
      e.preventDefault();
      e.stopPropagation();
      setDestino(a.pathname + a.search);
    };
    window.addEventListener("beforeunload", antesDeFechar);
    document.addEventListener("click", clique, true);
    return () => {
      window.removeEventListener("beforeunload", antesDeFechar);
      document.removeEventListener("click", clique, true);
    };
  }, [sujo]);

  return { destino, cancelar: () => setDestino(null) };
}
