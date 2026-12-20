import { createClient } from "@supabase/supabase-js";

/**
 * Com VITE_MODO_DEMO=1 o painel mostra dados fictícios, sem login (só para conferir o visual).
 * Vale só no `npm run dev`: um build de produção sempre exige login, mesmo que a variável vá ligada por engano.
 */
export const MODO_DEMO = import.meta.env.DEV && import.meta.env.VITE_MODO_DEMO === "1";

const url = import.meta.env.VITE_SUPABASE_URL;
const chavePublica = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;

if (!MODO_DEMO && (!url || !chavePublica)) {
  throw new Error("Preencha VITE_SUPABASE_URL e VITE_SUPABASE_PUBLISHABLE_KEY no frontend/.env.local.");
}

// Só a publishable key: o que cada usuário enxerga é decidido pelo RLS do banco.
export const supabase = createClient(url || "http://localhost", chavePublica || "demo");
