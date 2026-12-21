/**
 * Garimpo (PAINEL.md, seção 4.7): tipos, formulário e textos.
 * As regras que gravam são do backend (app/garimpo/painel.py); as daqui só adiantam o aviso.
 */
import type { Produto } from "../lib/produtos";

export type FonteGarimpo = "cnpj" | "google_maps";

/** Uma linha de public.garimpo (uma por produto). */
export interface ConfigGarimpo {
  produto: Produto;
  ativo: boolean;
  campanha_id: string | null;
  fonte: FonteGarimpo;
  estados: string[];
  // Google Maps
  termos: string[];
  buscas_por_dia: number;
  // Receita Federal (CNPJ)
  cnaes: string[];
  cnae_secundaria: boolean;
  palavras: string[];
  empresas_por_dia: number;
  atualizado_em: string | null;
}

/** Uma atividade econômica (public.cnaes). */
export interface Atividade {
  codigo: string;
  descricao: string;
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

/** A base de CNPJ da Receita guardada no banco (o backend baixa e troca uma vez por mês). */
export interface BaseCnpj {
  referencia: string | null; // mês da Receita, AAAA-MM; null = ainda não baixada
  empresas: number;
  atualizada_em: string | null;
  publicado: string | null; // último mês visto na Receita
  automatico: boolean;
  atualizando: { etapa: string; lidos: number; total: number } | null;
  ultimo_erro: { quando: string; erro: string } | null;
}

export interface ServidorProduto {
  proximo_uf: string | null;
  buscas_hoje: number;
  empresas_hoje: number;
  rodando: boolean;
  restantes: Record<string, number> | null; // Receita: empresas ainda não avaliadas, por estado
  base_cobre: boolean | null; // Receita: a base já tem tudo o que o filtro pede?
}

/** O que só o servidor sabe: chave do Google, teto do mês, hora da rodada, a base da Receita e o que está rodando. */
export interface ServidorGarimpo {
  chave_google: boolean;
  teto_mes: number;
  buscas_mes: number;
  hora: number;
  cnpj: BaseCnpj | null;
  produtos: Partial<Record<Produto, ServidorProduto>>;
}

export const MAX_TERMOS = 10;
export const MAX_BUSCAS_DIA = 60;
export const MAX_CNAES = 20;
export const MAX_PALAVRAS = 20;
export const EMPRESAS_DIA = { min: 10, max: 500 } as const;

export const nomeFonte = (fonte: string) => (fonte === "cnpj" ? "Receita Federal" : fonte === "google_maps" ? "Google Maps" : fonte);

/** "7120100" vira "7120-1/00", o jeito que o código aparece no cartão CNPJ. */
export const formatarCnae = (codigo: string) => (/^\d{7}$/.test(codigo) ? `${codigo.slice(0, 4)}-${codigo[4]}/${codigo.slice(5)}` : codigo);

/** Minúsculas e sem acento, para procurar e comparar. */
export const semAcento = (texto: string) => texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/** Atividades que batem com o que foi digitado (código, com ou sem pontuação, ou parte do nome). */
export function procurarAtividades(lista: Atividade[], busca: string, limite = 8): Atividade[] {
  const termo = semAcento(busca.trim());
  if (termo.length < 2) return [];
  const digitos = termo.replace(/\D/g, "");
  const ehCodigo = digitos.length >= 2 && /^[\d\s./-]+$/.test(termo);
  const palavras = termo.split(/\s+/).filter(Boolean);
  return lista
    .filter((a) => (ehCodigo ? a.codigo.startsWith(digitos) : palavras.every((p) => semAcento(a.descricao).includes(p))))
    .slice(0, limite);
}

const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

/** "2026-12" vira "dezembro de 2026". */
export function mesLegivel(referencia: string | null): string {
  const m = /^(\d{4})-(\d{2})$/.exec(referencia ?? "");
  return m ? `${MESES[Number(m[2]) - 1]} de ${m[1]}` : "";
}

/** A etapa da atualização da base em português, para a barra de progresso. */
export function textoEtapa(a: NonNullable<BaseCnpj["atualizando"]>): string {
  const de = a.total ? ` (${a.lidos} de ${a.total} arquivos)` : "";
  if (a.etapa === "estabelecimentos") return `Lendo os estabelecimentos${de}`;
  if (a.etapa === "empresas") return `Lendo os nomes das empresas${de}`;
  if (a.etapa === "tabelas") return "Lendo as tabelas de cidades e atividades";
  if (a.etapa === "gravando") return "Gravando no banco";
  return "Começando";
}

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
  fonte: FonteGarimpo;
  estados: string[];
  termos: string; // um por linha, como o Marcos digitou
  buscas: number;
  cnaes: string[];
  secundaria: boolean;
  palavras: string; // uma por linha ou separadas por vírgula
  empresas: number;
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

/** Palavras do nome: como os termos, mas "Náutica" e "nautica" contam como a mesma. */
export function palavrasDe(texto: string): string[] {
  const saida: string[] = [];
  for (const bruto of texto.split(/[\n,;]/)) {
    const palavra = bruto.split(/\s+/).filter(Boolean).join(" ");
    if (palavra && !saida.some((p) => semAcento(p) === semAcento(palavra))) saida.push(palavra);
  }
  return saida;
}

export function formDe(c: ConfigGarimpo): FormGarimpo {
  return {
    ativo: c.ativo, campanha_id: c.campanha_id ?? "", fonte: c.fonte, estados: [...c.estados].sort(), termos: c.termos.join("\n"),
    buscas: c.buscas_por_dia, cnaes: [...c.cnaes], secundaria: c.cnae_secundaria, palavras: c.palavras.join("\n"), empresas: c.empresas_por_dia,
  };
}

export type ErrosGarimpo = Partial<Record<"campanha" | "estados" | "termos" | "buscas" | "cnaes" | "palavras" | "empresas", string>>;

const PALAVRA_VALIDA = /^[0-9A-Za-zÀ-ÿ' -]+$/;

export function validarGarimpo(f: FormGarimpo): ErrosGarimpo {
  const e: ErrosGarimpo = {};
  const termos = termosDe(f.termos);
  if (termos.length > MAX_TERMOS) e.termos = `No máximo ${MAX_TERMOS} termos.`;
  else if (termos.some((t) => t.length < 2 || t.length > 60)) e.termos = "Cada termo precisa ter de 2 a 60 letras.";
  if (!Number.isInteger(f.buscas) || f.buscas < 1 || f.buscas > MAX_BUSCAS_DIA) e.buscas = `De 1 a ${MAX_BUSCAS_DIA} buscas por dia.`;
  if (f.cnaes.length > MAX_CNAES) e.cnaes = `No máximo ${MAX_CNAES} atividades.`;
  const palavras = palavrasDe(f.palavras);
  if (palavras.length > MAX_PALAVRAS) e.palavras = `No máximo ${MAX_PALAVRAS} palavras.`;
  else if (palavras.some((p) => p.length < 2 || p.length > 40 || !PALAVRA_VALIDA.test(p))) e.palavras = "Cada palavra precisa ter de 2 a 40 letras, sem símbolos.";
  if (!Number.isInteger(f.empresas) || f.empresas < EMPRESAS_DIA.min || f.empresas > EMPRESAS_DIA.max)
    e.empresas = `De ${EMPRESAS_DIA.min} a ${EMPRESAS_DIA.max} empresas por dia.`;
  if (f.ativo) {
    if (!f.campanha_id) e.campanha = "Para ligar, escolha a campanha que recebe os leads.";
    if (!f.estados.length) e.estados = "Para ligar, escolha pelo menos um estado.";
    if (f.fonte === "cnpj" && !f.cnaes.length && !e.cnaes) e.cnaes = "Para ligar, escolha pelo menos uma atividade.";
    if (f.fonte === "google_maps" && !termos.length && !e.termos) e.termos = "Para ligar, escreva pelo menos um termo.";
  }
  // o que é da outra fonte não impede salvar: fica guardado para quando ela voltar
  if (f.fonte === "cnpj") {
    delete e.termos;
    delete e.buscas;
  } else {
    delete e.cnaes;
    delete e.palavras;
    delete e.empresas;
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
  if (f.fonte !== original.fonte) saida.fonte = f.fonte;
  if (f.fonte === "google_maps") {
    const termos = termosDe(f.termos);
    if (termos.join("\n") !== original.termos.join("\n")) saida.termos = termos;
    if (f.buscas !== original.buscas_por_dia) saida.buscas_por_dia = f.buscas;
  } else {
    if (f.cnaes.join() !== original.cnaes.join()) saida.cnaes = [...f.cnaes];
    if (f.secundaria !== original.cnae_secundaria) saida.cnae_secundaria = f.secundaria;
    const palavras = palavrasDe(f.palavras);
    if (palavras.join("\n") !== original.palavras.join("\n")) saida.palavras = palavras;
    if (f.empresas !== original.empresas_por_dia) saida.empresas_por_dia = f.empresas;
  }
  return saida;
}

/** Rodízio: o estado depois do último que rodou (o mesmo cálculo do backend). */
export function proximoEstado(estados: string[], ultimo: string | null): string | null {
  const lista = [...estados].sort();
  if (!lista.length) return null;
  const i = ultimo ? lista.indexOf(ultimo) : -1;
  return i >= 0 ? lista[(i + 1) % lista.length] : lista[0];
}

/** Quantos dias o teto do mês aguenta com as buscas por dia dos produtos ligados no Google. */
export function diasDeTeto(configs: ConfigGarimpo[], teto: number): number | null {
  const porDia = configs.filter((c) => c.ativo && c.fonte === "google_maps").reduce((s, c) => s + c.buscas_por_dia, 0);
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
  if (r.erro && r.buscas === 0 && r.encontradas === 0) return { rotulo: "Falhou", tom: "perigo" };
  if (r.erro) return { rotulo: "Com aviso", tom: "ouro" };
  return { rotulo: "Terminada", tom: "sucesso" };
}

/** Origem do lead em texto (Leads, ficha rápida). */
export function origemLegivel(origem: string): string {
  if (origem === "csv") return "planilha";
  if (origem === "garimpo_maps") return "garimpo (Google Maps)";
  if (origem === "garimpo_cnpj") return "garimpo (Receita Federal)";
  return origem;
}
