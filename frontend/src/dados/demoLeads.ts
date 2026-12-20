/**
 * Leads fictícios da demonstração (VITE_MODO_DEMO=1): os das conversas de demonstração, mais leads
 * ainda não abordados. Importar e as ações em lote mudam só esta memória, com as regras do backend.
 */
import { normalizarTelefone } from "../lib/telefone";
import type { StatusLead } from "./conversas";
import { campanhasDaDemo } from "./demoCampanhasDados";
import { listarDemo } from "./demoConversas";
import {
  LIMITE_LINHAS,
  STATUS_MOVIVEIS,
  type CampanhaLeads,
  type Lead,
  type LinhaImportacao,
  type ResumoImportacao,
} from "./leads";

// as mesmas da tela de Campanhas: renomear lá aparece aqui
const campanhasBase = (): CampanhaLeads[] =>
  campanhasDaDemo().map(({ id, nome, produto, ativa }) => ({ id, nome, produto, ativa }));

const NOMES = ["Roberto", "Luciana", "Marcelo", "Patrícia", "Eduardo", "Fernanda", "Gustavo", "Renata", "Thiago", "Camila", "André", "Juliana", "Ricardo", "Aline"];
const SOBRENOMES = ["Almeida", "Barbosa", "Cardoso", "Dias", "Esteves", "Farias", "Gomes", "Teixeira"];
const LUGARES: [string, string, string][] = [
  ["Marina", "Ubatuba", "SP"], ["Marina", "Ilhabela", "SP"], ["Iate Clube", "Paraty", "RJ"], ["Marina", "Guarujá", "SP"],
  ["Estaleiro", "Itajaí", "SC"], ["Náutica", "Florianópolis", "SC"], ["Inspeções", "Curitiba", "PR"], ["END", "Macaé", "RJ"],
];

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));
let extras: Lead[] | null = null;
let sequencia = 0;

function montarExtras(): Lead[] {
  const agora = Date.now();
  return Array.from({ length: 58 }, (_, i) => {
    const [tipo, cidade, uf] = LUGARES[i % LUGARES.length];
    const axos = tipo === "Inspeções" || tipo === "END";
    const [atlas, atlasSc, axosCampanha] = campanhasBase();
    const campanha = axos ? axosCampanha : i % 9 === 0 ? atlasSc : atlas;
    const nome = `${NOMES[i % NOMES.length]} ${SOBRENOMES[(i * 3) % SOBRENOMES.length]}`;
    return {
      id: `demo-lead-${i}`,
      nome: i % 11 === 5 ? null : nome,
      empresa: `${tipo} ${SOBRENOMES[(i + 2) % SOBRENOMES.length]}`,
      telefone: `+55${axos ? 41 : 12}9${String(81000000 + i * 137).padStart(8, "0")}`,
      cidade,
      uf,
      status: (i % 3 === 0 ? "novo" : "na_fila") as StatusLead,
      score: null,
      observacao: null,
      origem: "csv",
      campanha_id: campanha.id,
      campanha: campanha.nome,
      produto: campanha.produto,
      conversa_id: null,
      ultimo: null,
      criado_em: new Date(agora - (i + 1) * 3_600_000 * 5).toISOString(),
    };
  });
}

const dadosExtras = () => (extras ??= montarExtras());

async function todosDemo(): Promise<Lead[]> {
  const conversas = await listarDemo();
  const daConversa: Lead[] = conversas.map((c) => ({
    id: c.lead.id,
    nome: c.lead.nome,
    empresa: c.lead.empresa,
    telefone: c.lead.telefone,
    cidade: c.lead.cidade,
    uf: c.lead.uf,
    status: c.lead.status,
    score: c.lead.score,
    observacao: c.lead.observacao,
    origem: c.lead.origem,
    campanha_id: c.lead.campanha_id,
    campanha: c.lead.campanha,
    produto: c.lead.produto,
    conversa_id: c.id,
    ultimo: c.ultima_mensagem_em,
    criado_em: new Date(Date.now() - 20 * 86_400_000).toISOString(),
  }));
  // nome e produto sempre da campanha atual (pode ter sido renomeada)
  const porId = new Map(campanhasBase().map((c) => [c.id, c]));
  return [...daConversa, ...structuredClone(dadosExtras())].map((l) => {
    const c = porId.get(l.campanha_id);
    return c ? { ...l, campanha: c.nome, produto: c.produto } : l;
  });
}

export async function listarLeadsDemo(): Promise<Lead[]> {
  return todosDemo();
}

export async function campanhasDemo(): Promise<CampanhaLeads[]> {
  await espera(100);
  return campanhasBase();
}

export async function importarDemo(corpo: {
  campanha_id: string;
  linhas: LinhaImportacao[];
  gravar: boolean;
  na_fila: boolean;
}): Promise<ResumoImportacao> {
  await espera(400);
  if (corpo.linhas.length > LIMITE_LINHAS) {
    throw new Error(`A planilha tem ${corpo.linhas.length} linhas. Importe no máximo ${LIMITE_LINHAS} por vez.`);
  }
  const campanha = campanhasBase().find((c) => c.id === corpo.campanha_id);
  if (!campanha) throw new Error("Campanha não encontrada.");
  const base = await todosDemo();
  const naBase = new Set(base.map((l) => l.telefone));
  const optout = new Set(base.filter((l) => l.status === "optout").map((l) => l.telefone));

  const problemas: ResumoImportacao["problemas"] = [];
  const validos: Lead[] = [];
  const vistos = new Set<string>();
  corpo.linhas.forEach((l, indice) => {
    const bruto = (l.telefone ?? "").trim();
    const telefone = normalizarTelefone(bruto);
    if (!telefone) return problemas.push({ indice, telefone: bruto, motivo: "telefone inválido" });
    if (vistos.has(telefone)) return problemas.push({ indice, telefone: bruto, motivo: "repetido na planilha" });
    vistos.add(telefone);
    if (optout.has(telefone)) return problemas.push({ indice, telefone: bruto, motivo: "em opt-out" });
    if (naBase.has(telefone)) return problemas.push({ indice, telefone: bruto, motivo: "já está na base" });
    const uf = (l.uf ?? "").trim().toUpperCase();
    validos.push({
      id: `demo-importado-${++sequencia}`,
      nome: l.nome, empresa: l.empresa, telefone, cidade: l.cidade, uf: /^[A-Z]{2}$/.test(uf) ? uf : null,
      status: corpo.na_fila ? "na_fila" : "novo", score: null, observacao: l.observacao, origem: "csv",
      campanha_id: campanha.id, campanha: campanha.nome, produto: campanha.produto, conversa_id: null, ultimo: null,
      criado_em: new Date().toISOString(),
    });
  });
  if (corpo.gravar) dadosExtras().unshift(...validos);
  const conta = (...m: string[]) => problemas.filter((p) => m.includes(p.motivo)).length;
  return {
    total: corpo.linhas.length,
    validos: validos.length,
    duplicados: conta("repetido na planilha", "já está na base"),
    invalidos: conta("telefone inválido"),
    optout: conta("em opt-out"),
    importados: corpo.gravar ? validos.length : null,
    problemas,
  };
}

export async function loteDemo(ids: string[], acao: "mover" | "tirar_da_fila" | "colocar_na_fila", campanhaId?: string) {
  await espera(250);
  const destino = campanhasBase().find((c) => c.id === campanhaId);
  if (acao === "mover" && !destino) throw new Error("Campanha de destino não encontrada.");
  const alvo = new Set(ids);
  let alterados = 0;
  for (const l of dadosExtras()) {
    if (!alvo.has(l.id)) continue;
    if (acao === "mover" && destino && STATUS_MOVIVEIS.includes(l.status)) {
      Object.assign(l, { campanha_id: destino.id, campanha: destino.nome, produto: destino.produto });
      alterados++;
    } else if (acao === "tirar_da_fila" && l.status === "na_fila") {
      l.status = "novo";
      alterados++;
    } else if (acao === "colocar_na_fila" && l.status === "novo") {
      l.status = "na_fila";
      alterados++;
    }
  }
  return { alterados, ignorados: alvo.size - alterados };
}
