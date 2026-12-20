/** Configurações, opt-out e custo do mês lidos direto do Supabase (RLS: só operadores). */
import { diaDe } from "../lib/formato";
import { supabase } from "../lib/supabase";
import { CONFIG_PADRAO, type Configuracoes, type Optout } from "./configuracoes";
import { todas } from "./fonteSupabase";

const numero = (v: unknown) => (v === null || v === undefined ? null : Number(v));

export async function carregarConfiguracoesSupabase(): Promise<Configuracoes> {
  const { data, error } = await supabase.from("configuracoes").select("*").eq("id", 1).maybeSingle();
  if (error) throw new Error(error.message);
  if (!data) return { ...CONFIG_PADRAO };
  return { ...CONFIG_PADRAO, ...data, alerta_gasto_reais: numero(data.alerta_gasto_reais), alerta_cotacao: numero(data.alerta_cotacao) };
}

export function carregarOptoutSupabase(): Promise<Optout[]> {
  return todas<Optout>((de, ate) => supabase.from("optout").select("telefone, motivo, criado_em").order("criado_em", { ascending: false }).range(de, ate));
}

/** Custo de IA (em dólar) desde o dia 1º do mês, no horário de São Paulo. */
export async function carregarCustoMesSupabase(agora = new Date()): Promise<number> {
  const inicio = new Date(`${diaDe(agora).slice(0, 7)}-01T00:00:00-03:00`).toISOString();
  const usos = await todas<{ custo_usd: number | string }>((de, ate) => supabase.from("uso_ia").select("custo_usd").gte("criado_em", inicio).range(de, ate));
  return usos.reduce((s, u) => s + Number(u.custo_usd || 0), 0);
}
