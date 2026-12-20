/** Chamadas ao backend FastAPI (/api). Em localhost o Vite repassa para a porta 8000. */
import type { CampanhaCompleta, RespostaSimulada } from "../dados/campanhas";
import type { Configuracoes, NumeroWhatsapp, QrConexao, Servidor } from "../dados/configuracoes";
import type { ConfigGarimpo, ServidorGarimpo } from "../dados/garimpo";
import type { LinhaImportacao, ResumoImportacao } from "../dados/leads";
import type { Verificacoes } from "../dados/verificacoes";
import type { Produto } from "./produtos";
import { supabase } from "./supabase";

export class ErroApi extends Error {}

async function pedir<T>(caminho: string, metodo: "GET" | "POST" | "PATCH" = "GET", corpo?: unknown): Promise<T> {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  const cabecalhos: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
  if (corpo !== undefined) cabecalhos["Content-Type"] = "application/json";
  let r: Response;
  try {
    r = await fetch(caminho, {
      method: metodo,
      headers: cabecalhos,
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    });
  } catch {
    throw new ErroApi("Não consegui falar com o backend. Ele está ligado (porta 8000)?");
  }
  if (r.status === 502 || r.status === 503 || r.status === 504) {
    throw new ErroApi("O backend não respondeu. Confira se o uvicorn está rodando na porta 8000.");
  }
  if (!r.ok) {
    const resposta = await r.json().catch(() => null);
    const detalhe = resposta?.detail;
    // erro de validação do FastAPI vem como lista
    throw new ErroApi(typeof detalhe === "string" ? detalhe : `O backend respondeu com erro ${r.status}.`);
  }
  return r.json() as Promise<T>;
}

export const buscarVerificacoes = () => pedir<Verificacoes>("/api/verificacoes");

type Ok = { ok: true };
const conversa = (id: string, acao: string) => `/api/conversas/${encodeURIComponent(id)}/${acao}`;

export const assumirConversa = (id: string) => pedir<Ok>(conversa(id, "assumir"), "POST");
export const devolverConversa = (id: string) => pedir<Ok>(conversa(id, "devolver"), "POST");
export const pausarConversa = (id: string) => pedir<Ok>(conversa(id, "pausar"), "POST");
export const responderConversa = (id: string, texto: string) => pedir<Ok>(conversa(id, "mensagens"), "POST", { texto });
export const alterarLeadApi = (id: string, campos: { status?: string; observacao?: string }) =>
  pedir<Ok>(`/api/leads/${encodeURIComponent(id)}`, "PATCH", campos);

export interface PedidoImportacao {
  campanha_id: string;
  linhas: LinhaImportacao[];
  gravar: boolean;
  na_fila: boolean;
}
export type AcaoLote = "mover" | "tirar_da_fila" | "colocar_na_fila";
export interface ResultadoLote {
  alterados: number;
  ignorados: number;
}

export const importarLeadsApi = (corpo: PedidoImportacao) => pedir<ResumoImportacao>("/api/leads/importar", "POST", corpo);
export const leadsEmLoteApi = (ids: string[], acao: AcaoLote, campanhaId?: string) =>
  pedir<ResultadoLote>("/api/leads/lote", "POST", { ids, acao, campanha_id: campanhaId ?? null });

export interface PedidoSimulacao {
  lead: { nome?: string; empresa?: string; cidade?: string };
  mensagens: { autor: "lead" | "ia"; texto: string }[];
  /** o roteiro como está na tela, mesmo sem salvar */
  rascunho: { nome_atendente: string; site_url: string | null; objetivo: string; roteiro: string };
}

export const criarCampanhaApi = (campos: Record<string, unknown>) => pedir<CampanhaCompleta>("/api/campanhas", "POST", campos);
export const editarCampanhaApi = (id: string, campos: Record<string, unknown>) =>
  pedir<CampanhaCompleta>(`/api/campanhas/${encodeURIComponent(id)}`, "PATCH", campos);
export const simularCampanhaApi = (id: string, corpo: PedidoSimulacao) =>
  pedir<RespostaSimulada>(`/api/campanhas/${encodeURIComponent(id)}/simular`, "POST", corpo);

// --- Configurações ---------------------------------------------------------------------

const numero = (instancia: string, acao: string) => `/api/whatsapp/${encodeURIComponent(instancia)}/${acao}`;
export const servidorApi = () => pedir<Servidor>("/api/configuracoes/servidor");
export const editarConfiguracoesApi = (campos: Record<string, unknown>) => pedir<Configuracoes>("/api/configuracoes", "PATCH", campos);
export const numerosApi = () => pedir<{ numeros: NumeroWhatsapp[] }>("/api/whatsapp").then((r) => r.numeros);
export const estadoNumeroApi = (instancia: string) => pedir<{ estado: string; erro?: string }>(numero(instancia, "estado"));
export const conectarNumeroApi = (instancia: string) => pedir<QrConexao>(numero(instancia, "conectar"), "POST");

// --- Garimpo ---------------------------------------------------------------------------

export const servidorGarimpoApi = () => pedir<ServidorGarimpo>("/api/garimpo/servidor");
export const editarGarimpoApi = (produto: Produto, campos: Record<string, unknown>) =>
  pedir<ConfigGarimpo>(`/api/garimpo/${produto}`, "PATCH", campos);
export const rodarGarimpoApi = (produto: Produto) =>
  pedir<{ iniciada: true; uf: string; limite: number }>(`/api/garimpo/${produto}/rodar`, "POST");
