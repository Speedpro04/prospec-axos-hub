import type { Session } from "@supabase/supabase-js";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { nomeDoOperador } from "../dados/fonteSupabase";
import { MODO_DEMO, supabase } from "../lib/supabase";

interface EstadoSessao {
  carregando: boolean;
  sessao: Session | null;
  /** Nome em public.operadores; null quando o usuário entrou mas não é operador. */
  operador: string | null;
  erro: string | null;
  sair: () => Promise<void>;
}

const Contexto = createContext<EstadoSessao | null>(null);

export function ProvedorSessao({ children }: { children: ReactNode }) {
  const [sessao, setSessao] = useState<Session | null>(null);
  const [pronto, setPronto] = useState(MODO_DEMO); // já sabe se há sessão salva
  const [operador, setOperador] = useState<string | null>(MODO_DEMO ? "Marcos" : null);
  const [buscando, setBuscando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (MODO_DEMO) return;
    supabase.auth.getSession().then(({ data }) => {
      setSessao(data.session);
      setPronto(true);
    });
    const { data } = supabase.auth.onAuthStateChange((_evento, nova) => setSessao(nova));
    return () => data.subscription.unsubscribe();
  }, []);

  const userId = sessao?.user.id;
  useEffect(() => {
    if (MODO_DEMO) return;
    if (!userId) {
      setOperador(null);
      return;
    }
    setBuscando(true);
    nomeDoOperador(userId)
      .then((nome) => {
        setOperador(nome);
        setErro(null);
      })
      .catch((e: Error) => setErro(e.message))
      .finally(() => setBuscando(false));
  }, [userId]);

  const carregando = !pronto || buscando;
  const sair = async () => {
    if (!MODO_DEMO) await supabase.auth.signOut();
  };

  return (
    <Contexto.Provider value={{ carregando, sessao, operador, erro, sair }}>{children}</Contexto.Provider>
  );
}

export function useSessao(): EstadoSessao {
  const c = useContext(Contexto);
  if (!c) throw new Error("useSessao fora do ProvedorSessao");
  return c;
}
