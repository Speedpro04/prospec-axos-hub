/** Escolhe de onde vêm os dados: Supabase e backend de verdade, ou a demonstração. */
import {
  alterarLeadApi,
  apagarMidiaApi,
  assumirConversa,
  atualizarBaseCnpjApi,
  buscarVerificacoes,
  conectarNumeroApi,
  criarCampanhaApi,
  devolverConversa,
  editarCampanhaApi,
  editarConfiguracoesApi,
  editarGarimpoApi,
  editarMidiaApi,
  enviarMidiaApi,
  estadoNumeroApi,
  importarLeadsApi,
  leadsEmLoteApi,
  numerosApi,
  pausarConversa,
  recomecarConversa,
  responderConversa,
  rodarGarimpoApi,
  servidorApi,
  servidorGarimpoApi,
  simularCampanhaApi,
  type AcaoLote,
  type PedidoImportacao,
  type PedidoSimulacao,
  type ResultadoLote,
} from "../lib/api";
import { ultimosDias } from "../lib/formato";
import type { Produto } from "../lib/produtos";
import { MODO_DEMO } from "../lib/supabase";
import type { CampanhaCompleta, RespostaSimulada, ResumoCampanha } from "./campanhas";
import type { Configuracoes, NumeroWhatsapp, Optout, QrConexao, Servidor } from "./configuracoes";
import type { DetalheConversa, ResumoConversa, StatusLead } from "./conversas";
import { entradaDemo, verificacoesDemo } from "./demo";
import { campanhasDaDemo } from "./demoCampanhasDados";
import { criarCampanhaDemo, editarCampanhaDemo, listarCampanhasDemo, simularDemo } from "./demoCampanhas";
import {
  conectarDemo,
  configuracoesDemo,
  custoMesDemo,
  editarConfiguracoesDemo,
  estadoNumeroDemo,
  numerosDemo,
  optoutDemo,
  servidorDemo,
} from "./demoConfiguracoes";
import { atualizarBaseDemo, cnaesDemo, configGarimpoDemo, editarGarimpoDemo, rodadasDemo, rodarGarimpoDemo, servidorGarimpoDemo } from "./demoGarimpo";
import { acoesDemo, assinarDemo, detalheDemo, listarDemo } from "./demoConversas";
import { campanhasDemo, importarDemo, listarLeadsDemo, loteDemo } from "./demoLeads";
import { assinarSupabase, carregarConversasSupabase, carregarDetalheSupabase, type Mudanca } from "./fonteConversas";
import { carregarCampanhasSupabase } from "./fonteCampanhas";
import { carregarMidiasSupabase, linkMidiaSupabase } from "./fonteMidias";
import { apagarMidiaDemo, editarMidiaDemo, enviarMidiaDemo, linkMidiaDemo, midiasDaCampanhaDemo, midiasDemo } from "./demoMidias";
import type { Midia } from "./midias";
import { carregarConfiguracoesSupabase, carregarCustoMesSupabase, carregarOptoutSupabase } from "./fonteConfiguracoes";
import { carregarCnaesSupabase, carregarConfigGarimpoSupabase, carregarRodadasSupabase } from "./fonteGarimpo";
import type { Atividade, ConfigGarimpo, RodadaGarimpo, ServidorGarimpo } from "./garimpo";
import { carregarCampanhasLeadsSupabase, carregarLeadsSupabase } from "./fonteLeads";
import { carregarEntrada, carregarHumanos } from "./fonteSupabase";
import type { CampanhaLeads, Lead, ResumoImportacao } from "./leads";
import type { EntradaMedicoes } from "./tipos";
import type { Verificacoes } from "./verificacoes";

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function carregarMedicoes(periodoDias: number, agora: Date): Promise<EntradaMedicoes> {
  if (MODO_DEMO) {
    await espera(300);
    return entradaDemo(agora);
  }
  // do início do período ou do mês, o que vier antes (o custo do mês precisa do mês inteiro)
  const inicioPeriodo = new Date(`${ultimosDias(periodoDias, agora)[0]}T03:00:00Z`);
  const inicioMes = new Date(`${ultimosDias(1, agora)[0].slice(0, 7)}-01T03:00:00Z`);
  return carregarEntrada(inicioPeriodo < inicioMes ? inicioPeriodo : inicioMes);
}

export async function carregarVerificacoes(): Promise<Verificacoes> {
  if (MODO_DEMO) {
    await espera(400);
    return verificacoesDemo();
  }
  return buscarVerificacoes();
}

export async function contarHumanos(): Promise<number> {
  if (MODO_DEMO) return entradaDemo().humanos.length;
  return (await carregarHumanos()).length;
}

// --- Conversas ----------------------------------------------------------------------

export function carregarConversas(): Promise<ResumoConversa[]> {
  return MODO_DEMO ? listarDemo() : carregarConversasSupabase();
}

export function carregarDetalhe(conversaId: string, leadId: string): Promise<DetalheConversa> {
  return MODO_DEMO ? detalheDemo(conversaId) : carregarDetalheSupabase(conversaId, leadId);
}

export function assinarConversas(aoMudar: (m: Mudanca) => void): () => void {
  return MODO_DEMO ? assinarDemo(aoMudar) : assinarSupabase(aoMudar);
}

/** Ações que gravam ou enviam: passam pelo backend (na demonstração, só na memória). */
export const acoesConversa = {
  assumir: (id: string) => (MODO_DEMO ? acoesDemo.assumir(id) : assumirConversa(id).then(() => undefined)),
  devolver: (id: string) => (MODO_DEMO ? acoesDemo.devolver(id) : devolverConversa(id).then(() => undefined)),
  pausar: (id: string) => (MODO_DEMO ? acoesDemo.pausar(id) : pausarConversa(id).then(() => undefined)),
  recomecar: (id: string) => (MODO_DEMO ? acoesDemo.recomecar(id) : recomecarConversa(id).then(() => undefined)),
  responder: (id: string, texto: string) =>
    MODO_DEMO ? acoesDemo.responder(id, texto) : responderConversa(id, texto).then(() => undefined),
  alterarLead: (leadId: string, campos: { status?: StatusLead; observacao?: string }) =>
    MODO_DEMO ? acoesDemo.alterarLead(leadId, campos) : alterarLeadApi(leadId, campos).then(() => undefined),
};

// --- Leads --------------------------------------------------------------------------

export function carregarLeads(): Promise<Lead[]> {
  return MODO_DEMO ? listarLeadsDemo() : carregarLeadsSupabase();
}

export function carregarCampanhasDeLeads(): Promise<CampanhaLeads[]> {
  return MODO_DEMO ? campanhasDemo() : carregarCampanhasLeadsSupabase();
}

/** O backend aceita até 1000 leads por pedido: seleções maiores vão em partes. */
async function emLote(ids: string[], acao: AcaoLote, campanhaId?: string): Promise<ResultadoLote> {
  const total: ResultadoLote = { alterados: 0, ignorados: 0 };
  for (let i = 0; i < ids.length; i += 1000) {
    const parte = ids.slice(i, i + 1000);
    const r = MODO_DEMO ? await loteDemo(parte, acao, campanhaId) : await leadsEmLoteApi(parte, acao, campanhaId);
    total.alterados += r.alterados;
    total.ignorados += r.ignorados;
  }
  return total;
}

export const acoesLeads = {
  importar: (corpo: PedidoImportacao): Promise<ResumoImportacao> => (MODO_DEMO ? importarDemo(corpo) : importarLeadsApi(corpo)),
  emLote,
};

// --- Campanhas ------------------------------------------------------------------------

export function carregarCampanhas(): Promise<ResumoCampanha[]> {
  return MODO_DEMO ? listarCampanhasDemo() : carregarCampanhasSupabase();
}

export const acoesCampanha = {
  criar: (campos: Record<string, unknown>): Promise<CampanhaCompleta> => (MODO_DEMO ? criarCampanhaDemo(campos) : criarCampanhaApi(campos)),
  editar: (id: string, campos: Record<string, unknown>): Promise<CampanhaCompleta> =>
    MODO_DEMO ? editarCampanhaDemo(id, campos) : editarCampanhaApi(id, campos),
  simular: (id: string, corpo: PedidoSimulacao): Promise<RespostaSimulada> => {
    if (!MODO_DEMO) return simularCampanhaApi(id, corpo);
    const c = campanhasDaDemo().find((x) => x.id === id);
    if (!c) return Promise.reject(new Error("Campanha não encontrada."));
    return simularDemo({ ...c, ...corpo.rascunho }, corpo.lead, corpo.mensagens, midiasDaCampanhaDemo(id));
  },
};

// --- Mídias da campanha ----------------------------------------------------------------

export const carregarMidias = (campanhaId: string): Promise<Midia[]> => (MODO_DEMO ? midiasDemo(campanhaId) : carregarMidiasSupabase(campanhaId));
export const linkMidia = (m: Midia): Promise<string | null> => (MODO_DEMO ? linkMidiaDemo(m) : linkMidiaSupabase(m));

export const acoesMidias = {
  enviar: (campanhaId: string, arquivo: File, nome: string, quandoUsar: string): Promise<Midia> =>
    MODO_DEMO ? enviarMidiaDemo(campanhaId, arquivo, nome, quandoUsar) : enviarMidiaApi(campanhaId, arquivo, nome, quandoUsar),
  editar: (id: string, campos: { nome?: string; quando_usar?: string }): Promise<Midia> => (MODO_DEMO ? editarMidiaDemo(id, campos) : editarMidiaApi(id, campos)),
  apagar: async (id: string): Promise<void> => {
    if (MODO_DEMO) await apagarMidiaDemo(id);
    else await apagarMidiaApi(id);
  },
};

// --- Configurações ----------------------------------------------------------------------

export const carregarConfiguracoes = (): Promise<Configuracoes> => (MODO_DEMO ? configuracoesDemo() : carregarConfiguracoesSupabase());
export const carregarServidor = (): Promise<Servidor> => (MODO_DEMO ? servidorDemo() : servidorApi());
export const carregarNumeros = (): Promise<NumeroWhatsapp[]> => (MODO_DEMO ? numerosDemo() : numerosApi());
export const carregarOptout = (): Promise<Optout[]> => (MODO_DEMO ? optoutDemo() : carregarOptoutSupabase());
export const carregarCustoMes = (): Promise<number> => (MODO_DEMO ? custoMesDemo() : carregarCustoMesSupabase());

export const acoesConfiguracoes = {
  editar: (campos: Record<string, unknown>): Promise<Configuracoes> => (MODO_DEMO ? editarConfiguracoesDemo(campos) : editarConfiguracoesApi(campos)),
  estadoNumero: (instancia: string): Promise<{ estado: string; erro?: string }> => (MODO_DEMO ? estadoNumeroDemo(instancia) : estadoNumeroApi(instancia)),
  conectar: (instancia: string): Promise<QrConexao> => (MODO_DEMO ? conectarDemo(instancia) : conectarNumeroApi(instancia)),
};

// --- Garimpo ----------------------------------------------------------------------------

export const carregarConfigGarimpo = (): Promise<ConfigGarimpo[]> => (MODO_DEMO ? configGarimpoDemo() : carregarConfigGarimpoSupabase());
export const carregarRodadas = (): Promise<RodadaGarimpo[]> => (MODO_DEMO ? rodadasDemo() : carregarRodadasSupabase());
export const carregarServidorGarimpo = (): Promise<ServidorGarimpo> => (MODO_DEMO ? servidorGarimpoDemo() : servidorGarimpoApi());
export const carregarCnaes = (): Promise<Atividade[]> => (MODO_DEMO ? cnaesDemo() : carregarCnaesSupabase());

export const acoesGarimpo = {
  editar: (produto: Produto, campos: Record<string, unknown>): Promise<ConfigGarimpo> =>
    MODO_DEMO ? editarGarimpoDemo(produto, campos) : editarGarimpoApi(produto, campos),
  rodar: (produto: Produto) => (MODO_DEMO ? rodarGarimpoDemo(produto) : rodarGarimpoApi(produto)),
  atualizarBase: () => (MODO_DEMO ? atualizarBaseDemo() : atualizarBaseCnpjApi()),
};
