/** Garimpo lido direto do Supabase (RLS: só operadores). As mudanças passam pelo backend (/api/garimpo). */
import { supabase } from "../lib/supabase";
import type { Atividade, ConfigGarimpo, RodadaGarimpo } from "./garimpo";

const COLUNAS = "produto, ativo, campanha_id, fonte, estados, termos, buscas_por_dia, cnaes, cnae_secundaria, palavras, empresas_por_dia, atualizado_em";

export async function carregarConfigGarimpoSupabase(): Promise<ConfigGarimpo[]> {
  const { data, error } = await supabase.from("garimpo").select(COLUNAS).order("produto");
  if (error) throw new Error(error.message);
  return (data ?? []).map((c) => ({
    ...c,
    estados: (c.estados ?? []).map((e: string) => e.trim()),
    termos: c.termos ?? [],
    cnaes: (c.cnaes ?? []).map((e: string) => e.trim()),
    palavras: c.palavras ?? [],
  })) as ConfigGarimpo[];
}

/** A tabela de atividades (cerca de 1.400 linhas; o Supabase entrega até 1.000 por vez). */
export async function carregarCnaesSupabase(): Promise<Atividade[]> {
  const saida: Atividade[] = [];
  for (let de = 0; ; de += 1000) {
    const { data, error } = await supabase.from("cnaes").select("codigo, descricao").order("codigo").range(de, de + 999);
    if (error) throw new Error(error.message);
    saida.push(...(data ?? []).map((a) => ({ codigo: String(a.codigo).trim(), descricao: a.descricao })));
    if (!data || data.length < 1000) return saida;
  }
}

/** As rodadas mais recentes (o histórico da tela). */
export async function carregarRodadasSupabase(limite = 40): Promise<RodadaGarimpo[]> {
  const { data, error } = await supabase.from("garimpo_rodadas").select("*").order("iniciada_em", { ascending: false }).limit(limite);
  if (error) throw new Error(error.message);
  return (data ?? []).map((r) => ({ ...r, uf: String(r.uf).trim(), custo_ia_usd: Number(r.custo_ia_usd || 0) })) as RodadaGarimpo[];
}
