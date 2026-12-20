/**
 * Leads: tipos, filtros, ordenação e o mapeamento de colunas da importação (PAINEL.md, seção 4.4).
 *
 * A lista inteira vem do banco de uma vez (em páginas de 1000) e é filtrada aqui: com alguns
 * milhares de leads isso é rápido e deixa filtros e ordenação instantâneos.
 */
import type { Produto } from "../lib/produtos";
import { ROTULO_STATUS, type StatusLead } from "./conversas";

export interface Lead {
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
  campanha: string | null;
  produto: Produto | null;
  conversa_id: string | null;
  /** última mensagem da conversa, ou quando foi abordado */
  ultimo: string | null;
  criado_em: string;
}

export interface CampanhaLeads {
  id: string;
  nome: string;
  produto: Produto;
  ativa: boolean;
}

/** Ordem do funil: também é a ordem de "ordenar por status". */
export const STATUS_DO_FUNIL: StatusLead[] = [
  "novo",
  "na_fila",
  "abordado",
  "sem_resposta",
  "respondeu",
  "qualificado",
  "agendado",
  "perdido",
  "optout",
];

/** Só quem ainda não foi abordado muda de campanha (a conversa fica no número em que começou). */
export const STATUS_MOVIVEIS: StatusLead[] = ["novo", "na_fila"];

export type TomStatus = "neutra" | "clara" | "sucesso" | "perigo";

export const TOM_DO_STATUS: Record<StatusLead, TomStatus> = {
  novo: "neutra",
  na_fila: "neutra",
  abordado: "neutra",
  sem_resposta: "neutra",
  respondeu: "clara",
  qualificado: "clara",
  agendado: "sucesso",
  perdido: "perigo",
  optout: "perigo",
};

export const cidadeDe = (l: Pick<Lead, "cidade" | "uf">) => [l.cidade, l.uf].filter(Boolean).join("/");

export interface FiltroLeads {
  busca: string;
  status: StatusLead | "todos";
  campanha: string; // "todas" ou o id
  cidade: string; // "todas" ou "Cidade/UF"
  produto: Produto | "todos";
}

export const FILTRO_INICIAL: FiltroLeads = { busca: "", status: "todos", campanha: "todas", cidade: "todas", produto: "todos" };

const semAcento = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export function filtrarLeads(leads: Lead[], f: FiltroLeads): Lead[] {
  const termo = semAcento(f.busca.trim());
  const digitos = f.busca.replace(/\D/g, "");
  return leads.filter((l) => {
    if (f.produto !== "todos" && l.produto !== f.produto) return false;
    if (f.status !== "todos" && l.status !== f.status) return false;
    if (f.campanha !== "todas" && l.campanha_id !== f.campanha) return false;
    if (f.cidade !== "todas" && cidadeDe(l) !== f.cidade) return false;
    if (!termo) return true;
    if (digitos.length >= 4 && l.telefone.includes(digitos)) return true;
    return [l.nome, l.empresa, l.cidade].some((v) => v && semAcento(v).includes(termo));
  });
}

export function cidadesDe(leads: Lead[]): string[] {
  return [...new Set(leads.map(cidadeDe).filter(Boolean))].sort((a, b) => a.localeCompare(b, "pt-BR"));
}

export type Coluna = "nome" | "empresa" | "cidade" | "status" | "score" | "ultimo";
export interface Ordem {
  coluna: Coluna;
  crescente: boolean;
}

export const ORDEM_INICIAL: Ordem = { coluna: "ultimo", crescente: false };

function chave(l: Lead, coluna: Coluna): string | number | null {
  switch (coluna) {
    case "nome":
      return l.nome?.trim() || null;
    case "empresa":
      return l.empresa?.trim() || null;
    case "cidade":
      return cidadeDe(l) || null;
    case "status":
      return STATUS_DO_FUNIL.indexOf(l.status);
    case "score":
      return l.score;
    case "ultimo":
      return l.ultimo;
  }
}

/** Ordena sem mudar a lista original; vazios sempre no fim, nos dois sentidos. */
export function ordenarLeads(leads: Lead[], { coluna, crescente }: Ordem): Lead[] {
  const sinal = crescente ? 1 : -1;
  return [...leads].sort((a, b) => {
    const x = chave(a, coluna);
    const y = chave(b, coluna);
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1;
    const comparacao = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "pt-BR");
    return comparacao * sinal || b.criado_em.localeCompare(a.criado_em);
  });
}

export const POR_PAGINA = 50;

export function exportarLinhas(leads: Lead[]): (string | number | null)[][] {
  return [
    ["nome", "telefone", "empresa", "cidade", "uf", "status", "score", "campanha", "observacao"],
    ...leads.map((l) => [l.nome, l.telefone, l.empresa, l.cidade, l.uf, ROTULO_STATUS[l.status], l.score, l.campanha, l.observacao]),
  ];
}

// --- Importação -----------------------------------------------------------------------

export type Campo = "telefone" | "nome" | "empresa" | "cidade" | "uf" | "observacao";
export const CAMPOS: { campo: Campo; rotulo: string }[] = [
  { campo: "telefone", rotulo: "Telefone" },
  { campo: "nome", rotulo: "Nome" },
  { campo: "empresa", rotulo: "Empresa" },
  { campo: "cidade", rotulo: "Cidade" },
  { campo: "uf", rotulo: "UF" },
  { campo: "observacao", rotulo: "Observação" },
];

export type Mapa = Record<Campo, number | null>;

// na ordem de prioridade: "Nome da empresa" é empresa, não nome
const PALAVRAS: [Campo, string[]][] = [
  ["telefone", ["telefone", "celular", "whatsapp", "whats", "fone", "phone", "tel", "numero", "contato telefonico"]],
  ["empresa", ["empresa", "razao social", "nome fantasia", "company", "organizacao", "marina", "estaleiro"]],
  ["uf", ["uf", "estado", "state"]],
  ["cidade", ["cidade", "municipio", "city", "localidade"]],
  ["observacao", ["observacao", "observacoes", "obs", "notas", "nota", "comentario", "comentarios"]],
  ["nome", ["nome", "name", "contato", "responsavel", "cliente"]],
];

/** Adivinha qual coluna do arquivo é cada campo, pelo nome do cabeçalho. */
export function adivinharMapa(cabecalho: string[]): Mapa {
  const mapa: Mapa = { telefone: null, nome: null, empresa: null, cidade: null, uf: null, observacao: null };
  const nomes = cabecalho.map((c) => semAcento(c).replace(/[_\-.]+/g, " ").trim());
  const usadas = new Set<number>();
  // primeiro os nomes exatos, depois os que contêm a palavra
  for (const exato of [true, false]) {
    for (const [campo, palavras] of PALAVRAS) {
      if (mapa[campo] !== null) continue;
      // a palavra mais forte primeiro: "Celular" ganha de "Número de barcos"
      let i = -1;
      for (const p of palavras) {
        i = nomes.findIndex((n, idx) => !usadas.has(idx) && (exato ? n === p : new RegExp(`\\b${p}\\b`).test(n)));
        if (i >= 0) break;
      }
      if (i >= 0) {
        mapa[campo] = i;
        usadas.add(i);
      }
    }
  }
  return mapa;
}

export interface LinhaImportacao {
  telefone: string | null;
  nome: string | null;
  empresa: string | null;
  cidade: string | null;
  uf: string | null;
  observacao: string | null;
}

export function aplicarMapa(linhas: string[][], mapa: Mapa): LinhaImportacao[] {
  // o backend recusa célula com mais de 2000 caracteres; nada útil de um lead passa disso
  const pegar = (l: string[], i: number | null) => (i === null ? null : (l[i] ?? "").trim().slice(0, 2000) || null);
  return linhas.map((l) => ({
    telefone: pegar(l, mapa.telefone),
    nome: pegar(l, mapa.nome),
    empresa: pegar(l, mapa.empresa),
    cidade: pegar(l, mapa.cidade),
    uf: pegar(l, mapa.uf),
    observacao: pegar(l, mapa.observacao),
  }));
}

export type Motivo = "telefone inválido" | "repetido na planilha" | "já está na base" | "em opt-out";

export interface ResumoImportacao {
  total: number;
  validos: number;
  duplicados: number;
  invalidos: number;
  optout: number;
  importados: number | null;
  problemas: { indice: number; telefone: string; motivo: Motivo }[];
}

export const LIMITE_LINHAS = 5000;

export function textoResumo(r: ResumoImportacao): string {
  const partes = [`${r.validos} ${r.validos === 1 ? "válido" : "válidos"}`];
  if (r.duplicados) partes.push(`${r.duplicados} ${r.duplicados === 1 ? "duplicado" : "duplicados"}`);
  if (r.invalidos) partes.push(`${r.invalidos} ${r.invalidos === 1 ? "telefone inválido" : "telefones inválidos"}`);
  if (r.optout) partes.push(`${r.optout} em opt-out`);
  return partes.join(" · ");
}

/** Linha do problema como o Marcos vê no Excel: a 1 é o cabeçalho. */
export const linhaDaPlanilha = (indice: number) => indice + 2;
