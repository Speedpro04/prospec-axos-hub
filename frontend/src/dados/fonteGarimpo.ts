/** Garimpo lido direto do Supabase (RLS: só operadores). As mudanças passam pelo backend (/api/garimpo). */
import { supabase } from "../lib/supabase";
import type { ConfigGarimpo, RodadaGarimpo } from "./garimpo";

export async function carregarConfigGarimpoSupabase(): Promise<ConfigGarimpo[]> {
  const { data, error } = await supabase.from("garimpo").select("produto, ativo, campanha_id, estados, termos, buscas_por_dia, atualizado_em").order("produto");
  if (error) throw new Error(error.message);
  return (data ?? []).map((c) => ({ ...c, estados: (c.estados ?? []).map((e: string) => e.trim()), termos: c.termos ?? [] })) as ConfigGarimpo[];
}

/** As rodadas mais recentes (o histórico da tela). */
export async function carregarRodadasSupabase(limite = 40): Promise<RodadaGarimpo[]> {
  const { data, error } = await supabase.from("garimpo_rodadas").select("*").order("iniciada_em", { ascending: false }).limit(limite);
  if (error) throw new Error(error.message);
  return (data ?? []).map((r) => ({ ...r, uf: String(r.uf).trim(), custo_ia_usd: Number(r.custo_ia_usd || 0) })) as RodadaGarimpo[];
}
