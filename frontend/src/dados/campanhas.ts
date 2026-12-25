/**
 * Campanhas: tipos, aquecimento, formulário e textos (PAINEL.md, seção 4.5).
 *
 * As regras que gravam são do backend (app/servicos/campanhas.py); as daqui só adiantam o aviso
 * na tela e precisam bater com as de lá. O aquecimento repete app/limites.py.
 */
import type { Produto } from "../lib/produtos";
import type { StatusLead } from "./conversas";

export interface CampanhaCompleta {
  id: string;
  nome: string;
  produto: Produto;
  nome_atendente: string;
  site_url: string | null;
  objetivo: string;
  roteiro: string;
  limite_diario: number;
  janela_inicio: string;
  janela_fim: string;
  pausa_almoco_inicio: string | null;
  pausa_almoco_fim: string | null;
  intervalo_min_seg: number;
  intervalo_max_seg: number;
  followup_dias: number[];
  dias_semana: number[];
  aquecimento: boolean;
  aquecimento_desde: string;
  ativa: boolean;
  instancia_evolution: string;
  criado_em: string;
}

export interface NumerosCampanha {
  enviadosHoje: number;
  naFila: number;
  novos: number;
  abordados: number;
  responderam: number;
}

export interface ResumoCampanha {
  campanha: CampanhaCompleta;
  numeros: NumerosCampanha;
}

// --- Aquecimento (o mesmo de backend/app/limites.py) ------------------------------------

export const AQUECIMENTO_INICIAL = 15;
export const AQUECIMENTO_PASSO = 10;
export const TETO = 50;

const diasEntre = (de: string, ate: string) => Math.round((Date.parse(`${ate}T12:00:00Z`) - Date.parse(`${de}T12:00:00Z`)) / 86_400_000);

type ComAquecimento = Pick<CampanhaCompleta, "limite_diario" | "aquecimento" | "aquecimento_desde">;

/** Envios novos permitidos no dia (aaaa-mm-dd, horário de São Paulo). */
export function limiteDoDia(c: ComAquecimento, dia: string): number {
  if (!c.aquecimento) return c.limite_diario;
  const semanas = Math.max(0, Math.floor(diasEntre(c.aquecimento_desde.slice(0, 10), dia) / 7));
  return Math.min(c.limite_diario, AQUECIMENTO_INICIAL + AQUECIMENTO_PASSO * semanas);
}

/** Dia em que o aquecimento chega ao teto (aaaa-mm-dd), ou null se está desligado. */
export function diaDoTeto(c: ComAquecimento): string | null {
  if (!c.aquecimento) return null;
  const semanas = Math.ceil(Math.max(0, c.limite_diario - AQUECIMENTO_INICIAL) / AQUECIMENTO_PASSO);
  const d = new Date(`${c.aquecimento_desde.slice(0, 10)}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + semanas * 7);
  return d.toISOString().slice(0, 10);
}

// --- Números do cartão ---------------------------------------------------------------

/** Mesma conta da pausa automática e das Verificações (backend/app/servicos/envio.py). */
const RESPONDERAM: StatusLead[] = ["respondeu", "qualificado", "agendado", "perdido", "optout"];

export function numerosDe(leads: { campanha_id: string; status: StatusLead; abordado_em: string | null }[], campanhaId: string, hoje: string, diaDe: (d: string) => string): NumerosCampanha {
  const n: NumerosCampanha = { enviadosHoje: 0, naFila: 0, novos: 0, abordados: 0, responderam: 0 };
  for (const l of leads) {
    if (l.campanha_id !== campanhaId) continue;
    if (l.status === "na_fila") n.naFila++;
    else if (l.status === "novo") n.novos++;
    else n.abordados++;
    if (RESPONDERAM.includes(l.status)) n.responderam++;
    if (l.abordado_em && diaDe(l.abordado_em) === hoje) n.enviadosHoje++;
  }
  return n;
}

// --- Textos --------------------------------------------------------------------------

export const DIAS_SEMANA = [
  { n: 1, curto: "Seg", nome: "segunda" },
  { n: 2, curto: "Ter", nome: "terça" },
  { n: 3, curto: "Qua", nome: "quarta" },
  { n: 4, curto: "Qui", nome: "quinta" },
  { n: 5, curto: "Sex", nome: "sexta" },
  { n: 6, curto: "Sáb", nome: "sábado" },
  { n: 7, curto: "Dom", nome: "domingo" },
];

export const hhmm = (t: string | null | undefined) => (t ? t.slice(0, 5) : "");

/** "9h" ou "9h30" */
function horaCurta(t: string): string {
  const [h, m] = hhmm(t).split(":");
  return `${Number(h)}h${m === "00" ? "" : m}`;
}

export function textoDias(dias: number[]): string {
  const ordenados = [...dias].sort((a, b) => a - b);
  if (ordenados.join() === "1,2,3,4,5") return "seg a sex";
  if (ordenados.length === 7) return "todos os dias";
  const seguidos = ordenados.length > 2 && ordenados.every((d, i) => i === 0 || d === ordenados[i - 1] + 1);
  const curto = (n: number) => DIAS_SEMANA[n - 1].curto.toLowerCase();
  if (seguidos) return `${curto(ordenados[0])} a ${curto(ordenados[ordenados.length - 1])}`;
  return ordenados.map(curto).join(", ");
}

export function textoJanela(c: Pick<CampanhaCompleta, "janela_inicio" | "janela_fim" | "pausa_almoco_inicio" | "pausa_almoco_fim" | "dias_semana">): string {
  const faixas =
    c.pausa_almoco_inicio && c.pausa_almoco_fim
      ? `${horaCurta(c.janela_inicio)}–${horaCurta(c.pausa_almoco_inicio)} e ${horaCurta(c.pausa_almoco_fim)}–${horaCurta(c.janela_fim)}`
      : `${horaCurta(c.janela_inicio)}–${horaCurta(c.janela_fim)}`;
  return `${textoDias(c.dias_semana)}, ${faixas}`;
}

export function textoFollowup(dias: number[]): string {
  if (!dias.length) return "Sem lembretes";
  if (dias.length === 1) return `Lembrete ${dias[0]} ${dias[0] === 1 ? "dia" : "dias"} depois`;
  return `Lembretes ${dias[0]} e ${dias[1]} dias depois`;
}

// --- Formulário ----------------------------------------------------------------------

/** O que a tela edita. Intervalos em minutos (o banco guarda segundos). */
export interface Formulario {
  nome: string;
  produto: Produto;
  nome_atendente: string;
  site_url: string;
  objetivo: string;
  roteiro: string;
  instancia_evolution: string;
  limite_diario: number;
  aquecimento: boolean;
  janela_inicio: string;
  janela_fim: string;
  com_pausa: boolean;
  pausa_almoco_inicio: string;
  pausa_almoco_fim: string;
  dias_semana: number[];
  intervalo_min_min: number;
  intervalo_max_min: number;
  com_followup: boolean;
  followup_1: number;
  followup_2: number | null;
}

export function formularioVazio(produto: Produto, instancia = ""): Formulario {
  return {
    nome: "",
    produto,
    nome_atendente: "Marcos",
    site_url: "",
    objetivo: "",
    roteiro: "",
    instancia_evolution: instancia,
    limite_diario: TETO,
    aquecimento: true,
    janela_inicio: "09:00",
    janela_fim: "18:00",
    com_pausa: true,
    pausa_almoco_inicio: "12:00",
    pausa_almoco_fim: "14:00",
    dias_semana: [1, 2, 3, 4, 5],
    intervalo_min_min: 3,
    intervalo_max_min: 8,
    com_followup: true,
    followup_1: 2,
    followup_2: 5,
  };
}

export function formularioDe(c: CampanhaCompleta): Formulario {
  return {
    nome: c.nome,
    produto: c.produto,
    nome_atendente: c.nome_atendente,
    site_url: c.site_url ?? "",
    objetivo: c.objetivo,
    roteiro: c.roteiro,
    instancia_evolution: c.instancia_evolution,
    limite_diario: c.limite_diario,
    aquecimento: c.aquecimento,
    janela_inicio: hhmm(c.janela_inicio),
    janela_fim: hhmm(c.janela_fim),
    com_pausa: !!(c.pausa_almoco_inicio && c.pausa_almoco_fim),
    pausa_almoco_inicio: hhmm(c.pausa_almoco_inicio) || "12:00",
    pausa_almoco_fim: hhmm(c.pausa_almoco_fim) || "14:00",
    dias_semana: [...c.dias_semana].sort((a, b) => a - b),
    intervalo_min_min: Math.round(c.intervalo_min_seg / 60),
    intervalo_max_min: Math.round(c.intervalo_max_seg / 60),
    com_followup: c.followup_dias.length > 0,
    followup_1: c.followup_dias[0] ?? 2,
    followup_2: c.followup_dias.length > 1 ? c.followup_dias[1] : c.followup_dias.length ? null : 5,
  };
}

/** Campos como o backend espera. */
export function paraGravar(f: Formulario): Record<string, unknown> {
  const followup = f.com_followup ? [f.followup_1, ...(f.followup_2 ? [f.followup_2] : [])] : [];
  return {
    nome: f.nome.trim(),
    produto: f.produto,
    nome_atendente: f.nome_atendente.trim(),
    site_url: f.site_url.trim() || null,
    objetivo: f.objetivo.trim(),
    roteiro: f.roteiro,
    instancia_evolution: f.instancia_evolution.trim(),
    limite_diario: f.limite_diario,
    aquecimento: f.aquecimento,
    janela_inicio: f.janela_inicio,
    janela_fim: f.janela_fim,
    pausa_almoco_inicio: f.com_pausa ? f.pausa_almoco_inicio : null,
    pausa_almoco_fim: f.com_pausa ? f.pausa_almoco_fim : null,
    dias_semana: [...f.dias_semana].sort((a, b) => a - b),
    intervalo_min_seg: f.intervalo_min_min * 60,
    intervalo_max_seg: f.intervalo_max_min * 60,
    followup_dias: followup,
  };
}

/** Só o que mudou (o PATCH manda só isso). */
export function mudancas(original: Formulario, atual: Formulario): Record<string, unknown> {
  const a = paraGravar(original);
  const b = paraGravar(atual);
  return Object.fromEntries(Object.entries(b).filter(([k, v]) => JSON.stringify(v) !== JSON.stringify(a[k])));
}

export type Aba = "geral" | "roteiro" | "envio" | "followup" | "midias" | "testar";
export type Erros = Partial<Record<keyof Formulario, string>>;

/** Em qual aba fica cada campo (para levar o Marcos até o erro). */
export const ABA_DO_CAMPO: Record<keyof Formulario, Aba> = {
  nome: "geral",
  produto: "geral",
  nome_atendente: "geral",
  site_url: "geral",
  objetivo: "geral",
  instancia_evolution: "geral",
  roteiro: "roteiro",
  limite_diario: "envio",
  aquecimento: "envio",
  janela_inicio: "envio",
  janela_fim: "envio",
  com_pausa: "envio",
  pausa_almoco_inicio: "envio",
  pausa_almoco_fim: "envio",
  dias_semana: "envio",
  intervalo_min_min: "envio",
  intervalo_max_min: "envio",
  com_followup: "followup",
  followup_1: "followup",
  followup_2: "followup",
};

export const LIMITE_ROTEIRO = 20000;

export function validar(f: Formulario): Erros {
  const e: Erros = {};
  if (!f.nome.trim()) e.nome = "Dê um nome à campanha.";
  if (!f.nome_atendente.trim()) e.nome_atendente = "Diga quem assina as mensagens.";
  if (!f.objetivo.trim()) e.objetivo = "Escreva o objetivo da conversa.";
  if (f.site_url.trim() && !/^https?:\/\/\S+$/.test(f.site_url.trim())) e.site_url = "O site precisa começar com https://.";
  if (!/^[A-Za-z0-9_.| -]{1,100}$/.test(f.instancia_evolution.trim()))
    e.instancia_evolution = "Nome exato da instância na Evolution (letras, números, espaço, |, -, _ e .).";
  if (f.roteiro.length > LIMITE_ROTEIRO) e.roteiro = `O roteiro passa de ${LIMITE_ROTEIRO.toLocaleString("pt-BR")} caracteres.`;
  if (!Number.isInteger(f.limite_diario) || f.limite_diario < 1 || f.limite_diario > TETO)
    e.limite_diario = `De 1 a ${TETO} envios por dia.`;
  if (!(f.janela_inicio < f.janela_fim)) e.janela_fim = "O fim precisa ser depois do começo.";
  if (f.com_pausa && !(f.janela_inicio < f.pausa_almoco_inicio && f.pausa_almoco_inicio < f.pausa_almoco_fim && f.pausa_almoco_fim < f.janela_fim))
    e.pausa_almoco_fim = "A pausa precisa ficar dentro do horário, com o fim depois do começo.";
  if (!f.dias_semana.length) e.dias_semana = "Escolha pelo menos um dia.";
  if (!Number.isInteger(f.intervalo_min_min) || f.intervalo_min_min < 1) e.intervalo_min_min = "No mínimo 1 minuto.";
  if (!Number.isInteger(f.intervalo_max_min) || f.intervalo_max_min < f.intervalo_min_min || f.intervalo_max_min > 60)
    e.intervalo_max_min = "Entre o mínimo e 60 minutos.";
  if (f.com_followup) {
    if (!Number.isInteger(f.followup_1) || f.followup_1 < 1 || f.followup_1 > 30) e.followup_1 = "De 1 a 30 dias.";
    if (f.followup_2 !== null && (!Number.isInteger(f.followup_2) || f.followup_2 <= f.followup_1 || f.followup_2 > 30))
      e.followup_2 = "Depois do primeiro, até 30 dias.";
  }
  return e;
}

/** Estrutura do roteiro que a IA entende bem (a mesma do seed e do AGENT.md, seção 3). */
export const MODELO_ROTEIRO = `Produto:
Posicionamento:
Público:
Dores de entrada:
Perguntas de qualificação, uma por vez:
1.
2.
3.
Fora do perfil:
Preço e condições: não fale valores. Diga que o Marcos explica na conversa de 15 minutos.`;

// --- Simulador -------------------------------------------------------------------------

export interface AcaoSimulada {
  ferramenta: string;
  entrada: Record<string, unknown>;
}

export interface MidiaSimulada {
  id: string;
  nome: string;
  tipo: string;
  /** como fica na conversa: "[arquivo enviado: Apresentação (PDF)]" */
  texto: string;
}

export interface RespostaSimulada {
  texto: string | null;
  acoes: AcaoSimulada[];
  humano: boolean;
  encerrado: boolean;
  custo_usd: number;
  /** arquivos que a IA enviaria logo depois do texto */
  midias?: MidiaSimulada[];
}

/** O que a IA faria de verdade, no condicional (no simulador nada acontece). */
export function textoAcao(a: AcaoSimulada): string {
  const e = a.entrada;
  const motivo = typeof e.motivo === "string" && e.motivo ? `: ${e.motivo}` : "";
  switch (a.ferramenta) {
    case "registrar_qualificacao":
      return `Registraria a qualificação${typeof e.score === "number" ? ` · score ${e.score}` : ""}`;
    case "agendar_call":
      return `Agendaria a call${e.quando ? `: ${String(e.quando)}` : ""}${e.canal ? ` por ${String(e.canal)}` : ""}`;
    case "transferir_para_humano":
      return `Passaria para você${motivo}`;
    case "registrar_duvida":
      return `Avisaria você da dúvida${typeof e.pergunta === "string" && e.pergunta ? `: ${e.pergunta}` : ""}`;
    case "registrar_optout":
      return `Registraria opt-out${motivo}`;
    case "marcar_perdido":
      return `Marcaria como perdido${motivo}`;
    case "enviar_midia":
      return `Enviaria o arquivo${typeof e.nome === "string" && e.nome ? `: ${e.nome}` : ""}`;
    default:
      return a.ferramenta;
  }
}
