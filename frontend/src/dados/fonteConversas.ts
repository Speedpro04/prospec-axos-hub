/** Conversas lidas direto do Supabase (RLS: só operadores) e o tempo real. */
import type { Produto } from "../lib/produtos";
import { supabase } from "../lib/supabase";
import type { DetalheConversa, Evento, LeadDaConversa, Mensagem, ResumoConversa, UltimaMensagem } from "./conversas";
import { todas, um } from "./fonteSupabase";

type LinhaLead = Omit<LeadDaConversa, "campanha" | "produto" | "qualificacao"> & {
  qualificacao: Record<string, unknown> | null;
  campanhas: { nome: string; produto: Produto } | { nome: string; produto: Produto }[] | null;
};

interface LinhaConversa {
  id: string;
  modo: ResumoConversa["modo"];
  ultima_mensagem_em: string | null;
  ultima_entrada_em: string | null;
  reiniciada_em: string | null;
  leads: LinhaLead | LinhaLead[] | null;
  mensagens: UltimaMensagem[] | null;
}

const CAMPOS_LEAD =
  "id, nome, empresa, telefone, cidade, uf, status, score, qualificacao, resumo, observacao, origem, campanha_id, campanhas(nome, produto)";

function normalizarLead(l: LinhaLead): LeadDaConversa {
  const campanha = um(l.campanhas);
  const { campanhas: _c, qualificacao, ...resto } = l;
  return {
    ...resto,
    qualificacao: Object.fromEntries(Object.entries(qualificacao ?? {}).map(([k, v]) => [k, String(v ?? "")])),
    campanha: campanha?.nome ?? null,
    produto: campanha?.produto ?? null,
  };
}

export async function carregarConversasSupabase(): Promise<ResumoConversa[]> {
  const linhas = await todas<LinhaConversa>((de, ate) =>
    supabase
      .from("conversas")
      .select(`id, modo, ultima_mensagem_em, ultima_entrada_em, reiniciada_em, leads(${CAMPOS_LEAD}), mensagens(texto, autor, direcao, criado_em, processada)`)
      .order("criado_em", { referencedTable: "mensagens", ascending: false })
      .limit(1, { referencedTable: "mensagens" })
      .order("ultima_mensagem_em", { ascending: false, nullsFirst: false })
      .range(de, ate),
  );
  return linhas.flatMap((c) => {
    const lead = um(c.leads);
    if (!lead) return [];
    return [
      {
        id: c.id,
        modo: c.modo,
        ultima_mensagem_em: c.ultima_mensagem_em,
        ultima_entrada_em: c.ultima_entrada_em,
        reiniciada_em: c.reiniciada_em,
        lead: normalizarLead(lead),
        ultima: c.mensagens?.[0] ?? null,
      },
    ];
  });
}

export async function carregarDetalheSupabase(conversaId: string, leadId: string): Promise<DetalheConversa> {
  const [mensagens, eventos] = await Promise.all([
    todas<Mensagem>((de, ate) =>
      supabase
        .from("mensagens")
        .select("id, direcao, autor, texto, criado_em, processada, midia_id")
        .eq("conversa_id", conversaId)
        .order("criado_em")
        .range(de, ate),
    ),
    todas<Evento>((de, ate) =>
      supabase.from("eventos").select("id, tipo, dados, criado_em").eq("lead_id", leadId).order("criado_em").range(de, ate),
    ),
  ]);
  return { mensagens, eventos };
}

export interface Mudanca {
  tabela: "mensagens" | "conversas" | "leads";
  linha: Record<string, unknown>;
}

/** Avisa quando muda mensagem, conversa ou lead. Devolve a função que desliga. */
export function assinarSupabase(aoMudar: (m: Mudanca) => void): () => void {
  const canal = supabase.channel("painel-conversas");
  for (const tabela of ["mensagens", "conversas", "leads"] as const) {
    canal.on("postgres_changes", { event: "*", schema: "public", table: tabela }, (p) =>
      aoMudar({ tabela, linha: (p.new && Object.keys(p.new).length ? p.new : p.old) as Record<string, unknown> }),
    );
  }
  canal.subscribe();
  return () => {
    void supabase.removeChannel(canal);
  };
}
