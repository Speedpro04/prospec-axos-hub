export const FUSO = "America/Sao_Paulo";

const inteiro = new Intl.NumberFormat("pt-BR");
const real = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const chaveDia = new Intl.DateTimeFormat("en-CA", { timeZone: FUSO, year: "numeric", month: "2-digit", day: "2-digit" });
const horaMinuto = new Intl.DateTimeFormat("pt-BR", { timeZone: FUSO, hour: "2-digit", minute: "2-digit" });
const semana = new Intl.DateTimeFormat("pt-BR", { timeZone: "UTC", weekday: "short" });

export const numero = (n: number) => inteiro.format(n);
/**
 * Cotação usada para mostrar em reais o custo de IA (a Anthropic cobra em dólar).
 * Definida em VITE_COTACAO_DOLAR no frontend/.env.local; não é cotação ao vivo.
 */
export const COTACAO_DOLAR = Number(import.meta.env.VITE_COTACAO_DOLAR) || 5.5;

/** Valor em dólar mostrado em reais pela cotação configurada ("R$ 1,60"). */
export const reais = (valorUsd: number, cotacao = COTACAO_DOLAR) => real.format(valorUsd * cotacao);

export const textoCotacao = () => `Convertido de dólar a ${real.format(COTACAO_DOLAR)} por US$ 1.`;
export const hora = (d: Date | string) => horaMinuto.format(new Date(d));

/** Percentual inteiro ("18%"); sem base, devolve travessão. */
export function taxa(parte: number, todo: number): string {
  if (!todo) return "–";
  return `${Math.round((parte / todo) * 100)}%`;
}

/** Dia no fuso de São Paulo, no formato aaaa-mm-dd (ordenável). */
export function diaDe(d: Date | string): string {
  return chaveDia.format(new Date(d));
}

/** "20/12" a partir de aaaa-mm-dd. */
export function diaCurto(dia: string): string {
  const [, mes, d] = dia.split("-");
  return `${d}/${mes}`;
}

/** "sex." a partir de aaaa-mm-dd. */
export function diaDaSemana(dia: string): string {
  return semana.format(new Date(`${dia}T12:00:00Z`));
}

/** Os últimos `quantos` dias até hoje (inclusive), em aaaa-mm-dd. */
export function ultimosDias(quantos: number, agora: Date): string[] {
  const hoje = diaDe(agora);
  const base = new Date(`${hoje}T12:00:00Z`);
  return Array.from({ length: quantos }, (_, i) => {
    const d = new Date(base);
    d.setUTCDate(base.getUTCDate() - (quantos - 1 - i));
    return d.toISOString().slice(0, 10);
  });
}

export function haQuanto(d: Date | string, agora = new Date()): string {
  const seg = Math.max(0, Math.round((agora.getTime() - new Date(d).getTime()) / 1000));
  if (seg < 60) return "agora";
  if (seg < 3600) return `há ${Math.floor(seg / 60)} min`;
  if (seg < 86400) return `há ${Math.floor(seg / 3600)} h`;
  const dias = Math.floor(seg / 86400);
  return dias === 1 ? "há 1 dia" : `há ${dias} dias`;
}
