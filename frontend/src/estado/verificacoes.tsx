/** Guarda a última checagem: o rodapé do menu, a faixa de alerta e as telas usam a mesma. */
import { createContext, useContext, type ReactNode } from "react";
import { carregarVerificacoes } from "../dados/fonte";
import type { Verificacoes } from "../dados/verificacoes";
import { useCarga, type Carga } from "../lib/useCarga";

type EstadoVerificacoes = Carga<Verificacoes> & { recarregar: () => void };

const Contexto = createContext<EstadoVerificacoes | null>(null);

export function ProvedorVerificacoes({ children }: { children: ReactNode }) {
  const carga = useCarga(carregarVerificacoes, []);
  return <Contexto.Provider value={carga}>{children}</Contexto.Provider>;
}

export function useVerificacoes(): EstadoVerificacoes {
  const c = useContext(Contexto);
  if (!c) throw new Error("useVerificacoes fora do ProvedorVerificacoes");
  return c;
}
