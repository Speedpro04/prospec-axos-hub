/** Leitura direta do Supabase (publishable key + RLS: só operadores enxergam os dados). */
import { supabase } from "../lib/supabase";
import type { Campanha, ConversaHumano, EntradaMedicoes, EventoFunil, LeadEnviado, UsoIa } from "./tipos";

// Sem os tipos gerados do banco, o supabase-js não conhece o formato das junções; o formato vem descrito aqui.
export type Resposta = PromiseLike<{ data: unknown; error: { message: string } | null }>;

/** Junção muitos-para-um: o PostgREST devolve objeto, mas aceita também lista. */
export function um<T>(valor: T | T[] | null | undefined): T | null {
  return Array.isArray(valor) ? (valor[0] ?? null) : (valor ?? null);
}

/** O Supabase devolve no máximo 1000 linhas por vez; busca em páginas. */
export async function todas<T>(montar: (de: number, ate: number) => Resposta): Promise<T[]> {
  const passo = 1000;
  const saida: T[] = [];
  for (let de = 0; ; de += passo) {
    const { data, error } = await montar(de, de + passo - 1);
    if (error) throw new Error(error.message);
    const linhas = (data ?? []) as T[];
    saida.push(...linhas);
    if (linhas.length < passo) return saida;
  }
}

interface Lead {
  campanha_id: string;
  nome?: string | null;
  empresa?: string | null;
}

interface ComLead {
  leads: Lead | Lead[] | null;
}

export async function carregarCampanhas(): Promise<Campanha[]> {
  const { data, error } = await supabase
    .from("campanhas")
    .select("id, nome, produto, ativa, instancia_evolution, limite_diario, criado_em, aquecimento, aquecimento_desde")
    .order("criado_em");
  if (error) throw new Error(error.message);
  return data as Campanha[];
}

export async function carregarHumanos(): Promise<ConversaHumano[]> {
  const linhas = await todas<{ id: string; ultima_mensagem_em: string | null } & ComLead>((de, ate) =>
    supabase
      .from("conversas")
      .select("id, ultima_mensagem_em, leads(campanha_id, nome, empresa)")
      .eq("modo", "humano")
      .order("ultima_mensagem_em", { ascending: false })
      .range(de, ate),
  );
  return linhas.map((l) => {
    const lead = um(l.leads);
    return {
      id: l.id,
      ultima_mensagem_em: l.ultima_mensagem_em,
      campanha_id: lead?.campanha_id ?? null,
      nome: lead?.nome ?? null,
      empresa: lead?.empresa ?? null,
    };
  });
}

/** Tudo o que Medições precisa desde `desde` (início do período ou do mês, o que vier antes). */
export async function carregarEntrada(desde: Date): Promise<EntradaMedicoes> {
  const iso = desde.toISOString();
  const [campanhas, leads, eventos, usos, humanos] = await Promise.all([
    carregarCampanhas(),
    todas<LeadEnviado>((de, ate) =>
      supabase.from("leads").select("id, campanha_id, abordado_em").gte("abordado_em", iso).range(de, ate),
    ),
    todas<Omit<EventoFunil, "campanha_id"> & ComLead>((de, ate) =>
      supabase
        .from("eventos")
        .select("lead_id, tipo, criado_em, leads(campanha_id)")
        .in("tipo", ["respondeu", "qualificou", "agendou", "optout"])
        .gte("criado_em", iso)
        .range(de, ate),
    ),
    todas<{ custo_usd: number | string; criado_em: string; campanha_id: string | null; conversas: ComLead | ComLead[] | null }>((de, ate) =>
      supabase
        .from("uso_ia")
        .select("custo_usd, criado_em, campanha_id, conversas(leads(campanha_id))")
        .gte("criado_em", iso)
        .range(de, ate),
    ),
    carregarHumanos(),
  ]);

  return {
    campanhas,
    leads,
    eventos: eventos.map(({ leads, ...e }) => ({ ...e, campanha_id: um(leads)?.campanha_id ?? null })),
    usos: usos.map((u): UsoIa => ({
      custo_usd: Number(u.custo_usd),
      criado_em: u.criado_em,
      // o simulador não tem conversa: o custo vem marcado com a campanha
      campanha_id: u.campanha_id ?? um(um(u.conversas)?.leads)?.campanha_id ?? null,
    })),
    humanos,
  };
}

export async function nomeDoOperador(userId: string): Promise<string | null> {
  const { data, error } = await supabase.from("operadores").select("nome").eq("user_id", userId).maybeSingle();
  if (error) throw new Error(error.message);
  return data?.nome ?? null;
}
