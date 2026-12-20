/** Leads e campanhas lidos direto do Supabase (RLS: só operadores). */
import type { Produto } from "../lib/produtos";
import { supabase } from "../lib/supabase";
import type { StatusLead } from "./conversas";
import { todas, um } from "./fonteSupabase";
import type { CampanhaLeads, Lead } from "./leads";

type Varios<T> = T | T[] | null;

interface LinhaLead {
  id: string;
  nome: string | null;
  empresa: string | null;
  telefone: string;
  cidade: string | null;
  uf: string | null;
  status: StatusLead;
  score: number | null;
  observacao: string | null;
  origem: string;
  campanha_id: string;
  abordado_em: string | null;
  criado_em: string;
  campanhas: Varios<{ nome: string; produto: Produto }>;
  conversas: Varios<{ id: string; ultima_mensagem_em: string | null }>;
}

export async function carregarLeadsSupabase(): Promise<Lead[]> {
  const linhas = await todas<LinhaLead>((de, ate) =>
    supabase
      .from("leads")
      .select(
        "id, nome, empresa, telefone, cidade, uf, status, score, observacao, origem, campanha_id, abordado_em, criado_em, campanhas(nome, produto), conversas(id, ultima_mensagem_em)",
      )
      .order("criado_em", { ascending: false })
      .range(de, ate),
  );
  return linhas.map(({ campanhas, conversas, abordado_em, ...l }) => {
    const campanha = um(campanhas);
    const conversa = um(conversas);
    return {
      ...l,
      campanha: campanha?.nome ?? null,
      produto: campanha?.produto ?? null,
      conversa_id: conversa?.id ?? null,
      ultimo: conversa?.ultima_mensagem_em ?? abordado_em,
    };
  });
}

export async function carregarCampanhasLeadsSupabase(): Promise<CampanhaLeads[]> {
  const { data, error } = await supabase.from("campanhas").select("id, nome, produto, ativa").order("criado_em");
  if (error) throw new Error(error.message);
  return data as CampanhaLeads[];
}
