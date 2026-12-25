/**
 * Conversas: tipos, etapas do funil, filtros e textos dos eventos (PAINEL.md, seção 4.3).
 *
 * Etapa vem do status do lead, com a mesma regra do banco (função public.etapa_funil,
 * que grava um evento "etapa" a cada mudança). Pedido do Marcos em 20/12/2026: registrar
 * as conversas de meio e de final de funil.
 */
import { diaDe } from "../lib/formato";
import type { Produto } from "../lib/produtos";

export type StatusLead =
  | "novo"
  | "na_fila"
  | "abordado"
  | "respondeu"
  | "qualificado"
  | "agendado"
  | "sem_resposta"
  | "perdido"
  | "optout";
export type Modo = "ia" | "humano" | "pausada";
export type Autor = "lead" | "ia" | "humano" | "sistema";
export type Etapa = "topo" | "meio" | "final" | "encerrada";

export const ETAPA_DO_STATUS: Record<StatusLead, Etapa> = {
  novo: "topo",
  na_fila: "topo",
  abordado: "topo",
  sem_resposta: "topo",
  respondeu: "meio",
  qualificado: "final",
  agendado: "final",
  perdido: "encerrada",
  optout: "encerrada",
};

export const etapaDe = (status: StatusLead): Etapa => ETAPA_DO_STATUS[status] ?? "topo";

export const ROTULO_STATUS: Record<StatusLead, string> = {
  novo: "Novo",
  na_fila: "Na fila",
  abordado: "Abordado",
  respondeu: "Respondeu",
  qualificado: "Qualificado",
  agendado: "Agendado",
  sem_resposta: "Sem resposta",
  perdido: "Perdido",
  optout: "Opt-out",
};

/** Ordem do seletor de status na ficha. */
export const STATUS_EM_ORDEM: StatusLead[] = [
  "na_fila",
  "abordado",
  "sem_resposta",
  "respondeu",
  "qualificado",
  "agendado",
  "perdido",
  "optout",
];

export const ROTULO_ETAPA: Record<Etapa, string> = {
  topo: "Topo do funil",
  meio: "Meio do funil",
  final: "Final do funil",
  encerrada: "Encerrada",
};

export const SOBRE_ETAPA: Record<Etapa, string> = {
  topo: "Abordado, ainda sem resposta",
  meio: "Respondeu e está em qualificação",
  final: "Qualificado ou com call agendada",
  encerrada: "Opt-out ou fora do perfil",
};

export interface LeadDaConversa {
  id: string;
  nome: string | null;
  empresa: string | null;
  telefone: string;
  cidade: string | null;
  uf: string | null;
  status: StatusLead;
  score: number | null;
  qualificacao: Record<string, string>;
  resumo: string | null;
  observacao: string | null;
  origem: string;
  campanha_id: string;
  campanha: string | null;
  produto: Produto | null;
}

export interface UltimaMensagem {
  texto: string;
  autor: Autor;
  direcao: "entrada" | "saida";
  criado_em: string;
  processada: boolean;
}

export interface ResumoConversa {
  id: string;
  modo: Modo;
  ultima_mensagem_em: string | null;
  ultima_entrada_em: string | null;
  /** hora do último "Recomeçar com a IA"; a tela mostra só o que veio depois */
  reiniciada_em: string | null;
  lead: LeadDaConversa;
  ultima: UltimaMensagem | null;
}

export interface Mensagem {
  id: string;
  direcao: "entrada" | "saida";
  autor: Autor;
  texto: string;
  criado_em: string;
  processada: boolean;
  /** arquivo da campanha que a IA enviou (null se o arquivo foi tirado da campanha depois) */
  midia_id?: string | null;
}

const ARQUIVO_ENVIADO = /^\[arquivo enviado: (.+)\]$/;

/** Mensagem que levou um arquivo da campanha: devolve "Arquivo enviado: Nome (PDF)", ou null. */
export function anexoDe(texto: string): string | null {
  const m = ARQUIVO_ENVIADO.exec(texto.trim());
  return m ? `Arquivo enviado: ${m[1]}` : null;
}

export interface Evento {
  id: string;
  tipo: string;
  dados: Record<string, unknown>;
  criado_em: string;
}

export interface DetalheConversa {
  mensagens: Mensagem[];
  eventos: Evento[];
}

/** O que veio depois do recomeço, a mesma parte que a IA lê. O resto não é apagado: fica no "Ver conversa anterior". */
const depoisDoRecomeco = (quando: string, reiniciadaEm: string | null) =>
  !reiniciadaEm || Date.parse(quando) >= Date.parse(reiniciadaEm);

export function conversaAtual(detalhe: DetalheConversa, reiniciadaEm: string | null): { atual: DetalheConversa; anteriores: number } {
  const mensagens = detalhe.mensagens.filter((m) => depoisDoRecomeco(m.criado_em, reiniciadaEm));
  const eventos = detalhe.eventos.filter((e) => depoisDoRecomeco(e.criado_em, reiniciadaEm));
  return { atual: { mensagens, eventos }, anteriores: detalhe.mensagens.length - mensagens.length };
}

/** A última mensagem para a lista: a de antes do recomeço não conta. */
export function ultimaAtual(c: Pick<ResumoConversa, "ultima" | "reiniciada_em">): UltimaMensagem | null {
  return c.ultima && depoisDoRecomeco(c.ultima.criado_em, c.reiniciada_em) ? c.ultima : null;
}

/** A IA vai responder: a última mensagem é do lead, ainda não processada, e a conversa está com a IA. */
export function iaDigitando(c: Pick<ResumoConversa, "modo" | "ultima">): boolean {
  return c.modo === "ia" && !!c.ultima && c.ultima.direcao === "entrada" && !c.ultima.processada;
}

export function nomeDoLead(lead: Pick<LeadDaConversa, "nome" | "telefone">): string {
  return lead.nome?.trim() || lead.telefone;
}

export function encerrada(c: ResumoConversa): boolean {
  return etapaDe(c.lead.status) === "encerrada";
}

// --- filtros -----------------------------------------------------------------

export type Aba = "todas" | "voce" | "ia" | "encerradas";
export type FiltroEtapa = "todas" | "topo" | "meio" | "final";

export interface Filtro {
  aba: Aba;
  etapa: FiltroEtapa;
  produto: Produto | "todos";
  busca: string;
}

const semAcento = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();

function casaBusca(c: ResumoConversa, busca: string): boolean {
  const termo = semAcento(busca.trim());
  if (!termo) return true;
  const digitos = termo.replace(/\D/g, "");
  const { nome, empresa, telefone } = c.lead;
  if (digitos.length >= 3 && telefone.replace(/\D/g, "").includes(digitos)) return true;
  return [nome, empresa].some((v) => v && semAcento(v).includes(termo));
}

function casaAba(c: ResumoConversa, aba: Aba): boolean {
  if (aba === "encerradas") return encerrada(c);
  if (aba === "voce") return c.modo === "humano" && !encerrada(c);
  if (aba === "ia") return c.modo === "ia" && !encerrada(c);
  return true;
}

/** Aplica tudo menos a etapa (base das contagens de cada etapa). */
function filtrarSemEtapa(conversas: ResumoConversa[], f: Filtro): ResumoConversa[] {
  return conversas.filter(
    (c) => (f.produto === "todos" || c.lead.produto === f.produto) && casaAba(c, f.aba) && casaBusca(c, f.busca),
  );
}

/** Aguardando o Marcos primeiro; depois a mais recente. */
export function ordenar(conversas: ResumoConversa[]): ResumoConversa[] {
  const peso = (c: ResumoConversa) => (c.modo === "humano" && !encerrada(c) ? 0 : 1);
  const quando = (c: ResumoConversa) => (c.ultima_mensagem_em ? Date.parse(c.ultima_mensagem_em) : 0);
  return [...conversas].sort((a, b) => peso(a) - peso(b) || quando(b) - quando(a));
}

export function filtrar(conversas: ResumoConversa[], f: Filtro): ResumoConversa[] {
  const base = filtrarSemEtapa(conversas, f);
  const porEtapa = f.etapa === "todas" || f.aba === "encerradas" ? base : base.filter((c) => etapaDe(c.lead.status) === f.etapa);
  return ordenar(porEtapa);
}

export function contarEtapas(conversas: ResumoConversa[], f: Filtro): Record<FiltroEtapa, number> {
  const base = filtrarSemEtapa(conversas, f);
  const conta = (e: Etapa) => base.filter((c) => etapaDe(c.lead.status) === e).length;
  return { todas: base.length, topo: conta("topo"), meio: conta("meio"), final: conta("final") };
}

// --- eventos ---------------------------------------------------------------------

const CANAL: Record<string, string> = { ligacao: "ligação", video: "vídeo", whatsapp: "WhatsApp" };

export interface TextoEvento {
  texto: string;
  /** mudança de etapa: aparece em dourado no chat */
  etapa?: Etapa;
  /** pergunta que espera resposta do Marcos: aparece em um cartão de destaque no chat */
  duvida?: string;
}

const doPainel = (ev: Evento) => ev.dados.origem === "painel";
const dado = (ev: Evento, campo: string) => {
  const v = ev.dados[campo];
  return typeof v === "string" || typeof v === "number" ? String(v) : "";
};

/**
 * Texto do evento. No chat aparecem só os que contam a história da conversa;
 * na ficha aparecem todos.
 */
export function textoEvento(ev: Evento, onde: "chat" | "ficha"): TextoEvento | null {
  const motivo = dado(ev, "motivo");
  switch (ev.tipo) {
    case "etapa": {
      const para = dado(ev, "para") as Etapa;
      if (para === "meio") return { texto: "Entrou no meio do funil", etapa: "meio" };
      if (para === "final") return { texto: "Entrou no final do funil", etapa: "final" };
      if (para === "topo") return { texto: "Voltou para o topo do funil", etapa: "topo" };
      return onde === "ficha" ? { texto: "Saiu do funil" } : null;
    }
    case "abordado":
      return onde === "ficha" ? { texto: "Primeira mensagem enviada" } : null;
    case "followup":
      return { texto: `Follow-up ${dado(ev, "numero") || ""} enviado`.replace("  ", " ") };
    case "convite_site":
      return { texto: "Convite com o teste grátis enviado (10 minutos depois do site)" };
    case "retorno_site":
      return { texto: "Follow-up enviado (dois dias depois de a pessoa ficar de ver o site)" };
    case "sem_resposta":
      return { texto: "Sem resposta depois dos follow-ups" };
    case "respondeu":
      if (doPainel(ev)) return { texto: "Você mudou o status para Respondeu" };
      return onde === "ficha" ? { texto: "Respondeu" } : null;
    case "qualificou":
      if (doPainel(ev)) return { texto: "Você marcou como qualificado" };
      return { texto: `IA registrou qualificação${dado(ev, "score") ? ` · score ${dado(ev, "score")}` : ""}` };
    case "agendou": {
      if (doPainel(ev)) return { texto: "Você marcou como agendado" };
      const canal = CANAL[dado(ev, "canal")] ?? dado(ev, "canal");
      return { texto: `Call agendada: ${dado(ev, "quando")}${canal ? ` por ${canal}` : ""}` };
    }
    case "handoff":
      return { texto: motivo ? `Transferido para você: ${motivo}` : "Transferido para você" };
    case "duvida":
      return { texto: `Dúvida para você confirmar: ${dado(ev, "pergunta")} A IA segue a conversa.`, duvida: dado(ev, "pergunta") };
    case "devolvida_ia":
      return { texto: "Devolvida à IA" };
    case "recomecada_ia":
      return { texto: "Recomeçada com a IA: daqui para baixo ela começa do zero" };
    case "pausada":
      return { texto: "Conversa pausada" };
    case "optout":
      return { texto: doPainel(ev) ? "Você registrou opt-out" : `Opt-out${motivo ? `: ${motivo}` : ""}` };
    case "perdido":
      return { texto: doPainel(ev) ? "Você marcou como perdido" : `Fora do perfil${motivo ? `: ${motivo}` : ""}` };
    case "status_alterado": {
      const para = dado(ev, "para") as StatusLead;
      return { texto: `Você mudou o status para ${ROTULO_STATUS[para] ?? para}` };
    }
    case "envio_bloqueado_modo_teste":
      return { texto: "Envio bloqueado pelo modo de teste" };
    case "instancia_divergente":
      return { texto: "Escreveu no número do outro produto. A IA não respondeu." };
    case "erro": {
      const etapa = dado(ev, "etapa");
      if (etapa === "envio") return { texto: "Falha ao enviar pelo WhatsApp" };
      if (etapa === "agente") return { texto: "A IA teve um erro ao responder" };
      return { texto: "Erro registrado" };
    }
    default:
      return onde === "ficha" ? { texto: ev.tipo } : null;
  }
}

// --- linha do tempo do chat ------------------------------------------------------

export type ItemChat =
  | { tipo: "dia"; chave: string; dia: string }
  | { tipo: "mensagem"; chave: string; mensagem: Mensagem }
  | { tipo: "evento"; chave: string; evento: Evento; texto: TextoEvento };

/** Junta mensagens e eventos por hora, com separador de dia (fuso de São Paulo). */
export function itensDoChat(detalhe: DetalheConversa): ItemChat[] {
  const brutos: Array<{ quando: number; item: ItemChat }> = [
    ...detalhe.mensagens.map((m) => ({
      quando: Date.parse(m.criado_em),
      item: { tipo: "mensagem", chave: `m-${m.id}`, mensagem: m } as ItemChat,
    })),
    ...detalhe.eventos.flatMap((e) => {
      const texto = textoEvento(e, "chat");
      return texto
        ? [{ quando: Date.parse(e.criado_em) + 1, item: { tipo: "evento", chave: `e-${e.id}`, evento: e, texto } as ItemChat }]
        : [];
    }),
  ].sort((a, b) => a.quando - b.quando);

  const saida: ItemChat[] = [];
  let diaAtual = "";
  for (const { quando, item } of brutos) {
    const dia = diaDe(new Date(quando));
    if (dia !== diaAtual) {
      saida.push({ tipo: "dia", chave: `d-${dia}`, dia });
      diaAtual = dia;
    }
    saida.push(item);
  }
  return saida;
}
