import { useCallback, useEffect, useRef, useState } from "react";

export type Carga<T> =
  | { estado: "carregando"; dados?: T }
  | { estado: "ok"; dados: T }
  | { estado: "erro"; erro: string; dados?: T };

/** Carrega dados assíncronos com estados de carregando, erro e "tentar de novo". */
export function useCarga<T>(carregar: () => Promise<T>, deps: unknown[]): Carga<T> & { recarregar: () => void } {
  const [carga, setCarga] = useState<Carga<T>>({ estado: "carregando" });
  const [rodada, setRodada] = useState(0);
  const atual = useRef(0);

  useEffect(() => {
    const id = ++atual.current;
    setCarga((c) => ({ estado: "carregando", dados: c.dados }));
    carregar().then(
      (dados) => id === atual.current && setCarga({ estado: "ok", dados }),
      (e: unknown) => id === atual.current && setCarga({ estado: "erro", erro: e instanceof Error ? e.message : String(e) }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, rodada]);

  const recarregar = useCallback(() => setRodada((r) => r + 1), []);
  return { ...carga, recarregar };
}
