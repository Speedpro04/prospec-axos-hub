/**
 * Configurações (PAINEL.md, seção 4.6): tipos, formulário e textos.
 * As regras que gravam são do backend (app/servicos/configuracoes.py); as daqui só adiantam o aviso.
 */
import { normalizarTelefone, telefoneLegivel } from "../lib/telefone";
import type { Produto } from "../lib/produtos";

/** A linha única de public.configuracoes. */
export interface Configuracoes {
  numero_aviso: string | null;
  aviso_handoff: boolean;
  aviso_agendamento: boolean;
  aviso_desconectado: boolean;
  aviso_campanha_pausada: boolean;
  aviso_fora_do_esperado: boolean;
  teto_envios_dia: number;
  alerta_gasto_reais: number | null;
  alerta_cotacao: number | null;
  alerta_gasto_avisado_em: string | null;
  atualizado_em: string | null;
}

export const CONFIG_PADRAO: Configuracoes = {
  numero_aviso: null,
  aviso_handoff: true,
  aviso_agendamento: true,
  aviso_desconectado: true,
  aviso_campanha_pausada: true,
  aviso_fora_do_esperado: true,
  teto_envios_dia: 100,
  alerta_gasto_reais: null,
  alerta_cotacao: null,
  alerta_gasto_avisado_em: null,
  atualizado_em: null,
};

/** O que só o servidor define (variáveis de ambiente). O painel mostra, não muda. */
export interface Servidor {
  modo_teste: boolean;
  numeros_permitidos: string[];
  numero_aviso_servidor: string | null;
  modelo: string;
  worker_ativo: boolean;
}

export type EstadoNumero = "open" | "connecting" | "close" | "erro" | string | null;

export interface NumeroWhatsapp {
  instancia: string;
  produto: Produto;
  campanhas: string[];
  ativa: boolean;
  estado: EstadoNumero;
  numero: string | null;
  perfil: string | null;
  erro: string | null;
}

export interface Optout {
  telefone: string;
  motivo: string | null;
  criado_em: string;
}

export interface QrConexao {
  qr: string | null;
  codigo: string | null;
  validade_seg: number;
}

export const TETO_MAXIMO = 100;

export const TIPOS_AVISO = [
  { chave: "aviso_handoff", rotulo: "Lead quente ou dúvida", texto: "A IA passou a conversa para você (pediu preço, quer falar com uma pessoa) ou tem uma pergunta para você confirmar." },
  { chave: "aviso_agendamento", rotulo: "Call agendada", texto: "O lead aceitou conversar e a IA anotou o horário." },
  { chave: "aviso_desconectado", rotulo: "Número desconectado", texto: "Um dos números caiu na Evolution. O aviso sai pelo outro número." },
  { chave: "aviso_campanha_pausada", rotulo: "Campanha pausada", texto: "A campanha parou sozinha porque quase ninguém respondeu." },
  { chave: "aviso_fora_do_esperado", rotulo: "Mensagem fora do esperado", texto: "Um lead mandou mensagem no número do outro produto, ou alguém pediu para apagar os dados (LGPD)." },
] as const satisfies readonly { chave: keyof Configuracoes; rotulo: string; texto: string }[];

export type ChaveAviso = (typeof TIPOS_AVISO)[number]["chave"];

export function textoEstado(estado: EstadoNumero): { rotulo: string; tom: "sucesso" | "perigo" | "neutra" | "ouro" } {
  if (estado === "open") return { rotulo: "Conectado", tom: "sucesso" };
  if (estado === "connecting") return { rotulo: "Conectando", tom: "ouro" };
  if (estado === "close") return { rotulo: "Desconectado", tom: "perigo" };
  if (estado === "erro") return { rotulo: "Sem resposta", tom: "perigo" };
  return { rotulo: estado ? `Estado: ${estado}` : "Desconhecido", tom: "neutra" };
}

// --- Formulário (Avisos, Limites e alerta de gasto) ---------------------------------------

export interface FormConfig {
  numero_aviso: string; // como o Marcos digitou
  avisos: Record<ChaveAviso, boolean>;
  teto: number;
  com_alerta: boolean;
  alerta_reais: string; // "50" ou "49,90"
}

const reaisParaTexto = (v: number | null) => (v === null ? "" : String(v).replace(".", ","));
export const textoParaReais = (t: string) => {
  const limpo = t.trim().replace(/\s|R\$/g, "").replace(/\.(?=\d{3}(\D|$))/g, "").replace(",", ".");
  return limpo === "" ? Number.NaN : Number(limpo);
};

export function formDe(c: Configuracoes): FormConfig {
  return {
    numero_aviso: c.numero_aviso ? telefoneLegivel(c.numero_aviso) : "",
    avisos: Object.fromEntries(TIPOS_AVISO.map((t) => [t.chave, c[t.chave]])) as Record<ChaveAviso, boolean>,
    teto: c.teto_envios_dia,
    com_alerta: c.alerta_gasto_reais !== null,
    alerta_reais: reaisParaTexto(c.alerta_gasto_reais) || "50",
  };
}

export type ErrosConfig = Partial<Record<"numero_aviso" | "teto" | "alerta_reais", string>>;

export function validarConfig(f: FormConfig): ErrosConfig {
  const e: ErrosConfig = {};
  if (f.numero_aviso.trim() && !normalizarTelefone(f.numero_aviso)) e.numero_aviso = "Número inválido. Use DDD e número, por exemplo (11) 98888-7777.";
  if (!Number.isInteger(f.teto) || f.teto < 1 || f.teto > TETO_MAXIMO) e.teto = `De 1 a ${TETO_MAXIMO} abordagens por dia.`;
  if (f.com_alerta) {
    const v = textoParaReais(f.alerta_reais);
    if (!(v > 0) || v > 100_000) e.alerta_reais = "Valor em reais maior que zero, por exemplo 50 ou 49,90.";
  }
  return e;
}

/** Só o que mudou, como o PATCH espera. O alerta leva a cotação do painel no dia em que foi salvo. */
export function mudancasConfig(original: Configuracoes, f: FormConfig, cotacao: number): Record<string, unknown> {
  const saida: Record<string, unknown> = {};
  const numero = f.numero_aviso.trim() ? normalizarTelefone(f.numero_aviso) : null;
  if (numero !== original.numero_aviso) saida.numero_aviso = numero;
  for (const t of TIPOS_AVISO) if (f.avisos[t.chave] !== original[t.chave]) saida[t.chave] = f.avisos[t.chave];
  if (f.teto !== original.teto_envios_dia) saida.teto_envios_dia = f.teto;
  const alerta = f.com_alerta ? Math.round(textoParaReais(f.alerta_reais) * 100) / 100 : null;
  if (alerta !== original.alerta_gasto_reais) {
    saida.alerta_gasto_reais = alerta;
    if (alerta !== null) saida.alerta_cotacao = cotacao;
  }
  return saida;
}

/** Com o modo de teste, o aviso só sai para número liberado no servidor. */
export function avisoBloqueado(numero: string | null, servidor: Servidor | null): boolean {
  return !!numero && !!servidor?.modo_teste && !servidor.numeros_permitidos.includes(numero);
}

export function filtrarOptout(lista: Optout[], busca: string): Optout[] {
  const termo = busca.trim().toLowerCase();
  if (!termo) return lista;
  const digitos = termo.replace(/\D/g, "");
  return lista.filter((o) => (digitos && o.telefone.replace(/\D/g, "").includes(digitos)) || (o.motivo ?? "").toLowerCase().includes(termo));
}

/** "palavra-chave" vem do atalho do backend (SAIR, PARAR); o resto é o motivo que a IA ou o painel escreveu. */
export function motivoLegivel(m: string | null): string {
  if (m === "palavra-chave") return "Mandou SAIR ou PARAR";
  const t = m?.trim();
  return t ? t[0].toUpperCase() + t.slice(1) : "Sem motivo anotado";
}
