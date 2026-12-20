/**
 * Garimpo (PAINEL.md, seção 4.7): tipos, formulário e textos.
 * As regras que gravam são do backend (app/garimpo/painel.py); as daqui só adiantam o aviso.
 */
import type { Produto } from "../lib/produtos";

/** Uma linha de public.garimpo (uma por produto). */
export interface ConfigGarimpo {
  produto: Produto;
  ativo: boolean;
  campanha_id: string | null;
  estados: string[];
  termos: string[];
  buscas_por_dia: number;
  atualizado_em: string | null;
}

/** Uma linha de public.garimpo_rodadas. */
export interface RodadaGarimpo {
  id: string;
  produto: Produto;
  uf: string;
  fonte: string;
  origem: "agenda" | "painel";
  iniciada_em: string;
  terminada_em: string | null;
  buscas: number;
  encontradas: number;
  novos: number;
  repetidos: number;
  sem_telefone: number;
  sem_whatsapp: number;
  optout: number;
  fora_do_perfil: number;
  custo_ia_usd: number;
  erro: string | null;
}

/** O que só o servidor sabe: chave do Google, teto do mês, hora da rodada e o que está rodando. */
export interface ServidorGarimpo {
  chave_google: boolean;
  teto_mes: number;
  buscas_mes: number;
  hora: number;
  produtos: Partial<Record<Produto, { proximo_uf: string | null; buscas_hoje: number; rodando: boolean }>>;
}

export const MAX_TERMOS = 10;
export const MAX_BUSCAS_DIA = 60;

export const ESTADOS: readonly { uf: string; nome: string }[] = [
  { uf: "AC", nome: "Acre" }, { uf: "AL", nome: "Alagoas" }, { uf: "AM", nome: "Amazonas" }, { uf: "AP", nome: "Amapá" },
  { uf: "BA", nome: "Bahia" }, { uf: "CE", nome: "Ceará" }, { uf: "DF", nome: "Distrito Federal" }, { uf: "ES", nome: "Espírito Santo" },
  { uf: "GO", nome: "Goiás" }, { uf: "MA", nome: "Maranhão" }, { uf: "MG", nome: "Minas Gerais" }, { uf: "MS", nome: "Mato Grosso do Sul" },
  { uf: "MT", nome: "Mato Grosso" }, { uf: "PA", nome: "Pará" }, { uf: "PB", nome: "Paraíba" }, { uf: "PE", nome: "Pernambuco" },
  { uf: "PI", nome: "Piauí" }, { uf: "PR", nome: "Paraná" }, { uf: "RJ", nome: "Rio de Janeiro" }, { uf: "RN", nome: "Rio Grande do Norte" },
  { uf: "RO", nome: "Rondônia" }, { uf: "RR", nome: "Roraima" }, { uf: "RS", nome: "Rio Grande do Sul" }, { uf: "SC", nome: "Santa Catarina" },
  { uf: "SE", nome: "Sergipe" }, { uf: "SP", nome: "São Paulo" }, { uf: "TO", nome: "Tocantins" },
];

/** Os 17 estados com mar: atalho para o Programa Atlas (marinas). */
export const LITORAL = ["AL", "AP", "BA", "CE", "ES", "MA", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RS", "SC", "SE", "SP"];

export const nomeEstado = (uf: string | null) => ESTADOS.find((e) => e.uf === uf)?.nome ?? uf ?? "";

// --- Formulário ----------------------------------------------------------------------------

export interface FormGarimpo {
  ativo: boolean;
  campanha_id: string; // "" = nenhuma
  estados: string[];
  termos: string; // um por linha, como o Marcos digitou
  buscas: number;
}

/** Separa por linha (ou vírgula), tira espaços repetidos e termos iguais. */
export function termosDe(texto: string): string[] {
  const saida: string[] = [];
  for (const bruto of texto.split(/[\n,;]/)) {
    const termo = bruto.split(/\s+/).filter(Boolean).join(" ");
    if (termo && !saida.some((t) => t.toLowerCase() === termo.toLowerCase())) saida.push(termo);
  }
  return saida;
}

export function formDe(c: ConfigGarimpo): FormGarimpo {
  return { ativo: c.ativo, campanha_id: c.campanha_id ?? "", estados: [...c.estados].sort(), termos: c.termos.join("\n"), buscas: c.buscas_por_dia };
}

export type ErrosGarimpo = Partial<Record<"campanha" | "estados" | "termos" | "buscas", string>>;

export function validarGarimpo(f: FormGarimpo): ErrosGarimpo {
  const e: ErrosGarimpo = {};
  const termos = termosDe(f.termos);
  if (termos.length > MAX_TERMOS) e.termos = `No máximo ${MAX_TERMOS} termos.`;
  else if (termos.some((t) => t.length < 2 || t.length > 60)) e.termos = "Cada termo precisa ter de 2 a 60 letras.";
  if (!Number.isInteger(f.buscas) || f.buscas < 1 || f.buscas > MAX_BUSCAS_DIA) e.buscas = `De 1 a ${MAX_BUSCAS_DIA} buscas por dia.`;
  if (f.ativo) {
    if (!f.campanha_id) e.campanha = "Para ligar, escolha a campanha que recebe os leads.";
    if (!f.estados.length) e.estados = "Para ligar, escolha pelo menos um estado.";
    if (!termos.length && !e.termos) e.termos = "Para ligar, escreva pelo menos um termo.";
  }
  return e;
}

/** Só o que mudou, como o PATCH espera. */
export function mudancasGarimpo(original: ConfigGarimpo, f: FormGarimpo): Record<string, unknown> {
  const saida: Record<string, unknown> = {};
  if (f.ativo !== original.ativo) saida.ativo = f.ativo;
  if ((f.campanha_id || null) !== original.campanha_id) saida.campanha_id = f.campanha_id || null;
  const estados = [...f.estados].sort();
  if (estados.join() !== [...original.estados].sort().join()) saida.estados = estados;
  const termos = termosDe(f.termos);
  if (termos.join("\n") !== original.termos.join("\n")) saida.termos = termos;
  if (f.buscas !== original.buscas_por_dia) saida.buscas_por_dia = f.buscas;
  return saida;
}

/** Rodízio: o estado depois do último que rodou (o mesmo cálculo do backend). */
export function proximoEstado(estados: string[], ultimo: string | null): string | null {
  const lista = [...estados].sort();
  if (!lista.length) return null;
  const i = ultimo ? lista.indexOf(ultimo) : -1;
  return i >= 0 ? lista[(i + 1) % lista.length] : lista[0];
}

/** Quantos dias o teto do mês aguenta com as buscas por dia dos produtos ligados. */
export function diasDeTeto(configs: ConfigGarimpo[], teto: number): number | null {
  const porDia = configs.filter((c) => c.ativo).reduce((s, c) => s + c.buscas_por_dia, 0);
  return porDia ? Math.floor(teto / porDia) : null;
}

// --- Histórico ------------------------------------------------------------------------------

export const descartadas = (r: RodadaGarimpo) => r.repetidos + r.sem_telefone + r.sem_whatsapp + r.optout + r.fora_do_perfil;

/** "12 fora do perfil, 5 sem WhatsApp, 3 já vistas" (só o que aconteceu). */
export function textoDescartes(r: RodadaGarimpo): string {
  const partes: [number, string, string][] = [
    [r.fora_do_perfil, "fora do perfil", "fora do perfil"],
    [r.sem_whatsapp, "sem WhatsApp", "sem WhatsApp"],
    [r.sem_telefone, "sem telefone", "sem telefone"],
    [r.repetidos, "já vista", "já vistas"],
    [r.optout, "pediu para sair", "pediram para sair"],
  ];
  const texto = partes.filter(([n]) => n > 0).map(([n, um, varios]) => `${n} ${n === 1 ? um : varios}`).join(", ");
  return texto || "Nenhuma";
}

export type SituacaoRodada = { rotulo: string; tom: "sucesso" | "perigo" | "neutra" | "ouro" };

export function situacaoRodada(r: RodadaGarimpo): SituacaoRodada {
  if (!r.terminada_em) return { rotulo: "Rodando", tom: "ouro" };
  if (r.erro && r.buscas === 0) return { rotulo: "Falhou", tom: "perigo" };
  if (r.erro) return { rotulo: "Com aviso", tom: "ouro" };
  return { rotulo: "Terminada", tom: "sucesso" };
}

/** Origem do lead em texto (Leads, ficha rápida). */
export function origemLegivel(origem: string): string {
  if (origem === "csv") return "planilha";
  if (origem === "garimpo_maps") return "garimpo (Google Maps)";
  return origem;
}
