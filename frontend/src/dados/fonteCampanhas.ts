/** Campanhas lidas direto do Supabase (RLS: só operadores), com os números do cartão. */
import { diaDe } from "../lib/formato";
import { supabase } from "../lib/supabase";
import { numerosDe, type CampanhaCompleta, type ResumoCampanha } from "./campanhas";
import type { StatusLead } from "./conversas";
import { todas } from "./fonteSupabase";

const CAMPOS =
  "id, nome, produto, nome_atendente, site_url, objetivo, roteiro, limite_diario, janela_inicio, janela_fim, pausa_almoco_inicio, pausa_almoco_fim, intervalo_min_seg, intervalo_max_seg, followup_dias, dias_semana, aquecimento, aquecimento_desde, ativa, instancia_evolution, criado_em";

export async function carregarCampanhasSupabase(): Promise<ResumoCampanha[]> {
  const [{ data, error }, leads] = await Promise.all([
    supabase.from("campanhas").select(CAMPOS).order("criado_em"),
    todas<{ campanha_id: string; status: StatusLead; abordado_em: string | null }>((de, ate) =>
      supabase.from("leads").select("campanha_id, status, abordado_em").range(de, ate),
    ),
  ]);
  if (error) throw new Error(error.message);
  const hoje = diaDe(new Date());
  return (data as CampanhaCompleta[]).map((campanha) => ({ campanha, numeros: numerosDe(leads, campanha.id, hoje, diaDe) }));
}
