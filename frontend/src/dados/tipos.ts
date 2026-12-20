import type { Produto } from "../lib/produtos";

export interface Campanha {
  id: string;
  nome: string;
  produto: Produto;
  ativa: boolean;
  instancia_evolution: string;
  limite_diario: number;
  criado_em: string;
  /** aquecimento do chip: o limite começa em 15 e sobe por semana até limite_diario */
  aquecimento?: boolean;
  aquecimento_desde?: string;
}

/** Lead abordado (só o que as medições precisam). */
export interface LeadEnviado {
  id: string;
  campanha_id: string;
  abordado_em: string;
}

export type TipoFunil = "respondeu" | "qualificou" | "agendou" | "optout";

export interface EventoFunil {
  lead_id: string | null;
  campanha_id: string | null;
  tipo: TipoFunil;
  criado_em: string;
}

export interface UsoIa {
  campanha_id: string | null;
  custo_usd: number;
  criado_em: string;
}

/** Conversa esperando o Marcos (modo humano). */
export interface ConversaHumano {
  id: string;
  campanha_id: string | null;
  nome: string | null;
  empresa: string | null;
  ultima_mensagem_em: string | null;
}

export interface EntradaMedicoes {
  campanhas: Campanha[];
  leads: LeadEnviado[];
  eventos: EventoFunil[];
  usos: UsoIa[];
  humanos: ConversaHumano[];
}
