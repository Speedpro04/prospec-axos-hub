/**
 * Conversas fictícias da demonstração (VITE_MODO_DEMO=1). As ações (assumir, responder, mudar status)
 * alteram só esta memória, com as mesmas regras do backend; nada sai pelo WhatsApp.
 */
import type { Produto } from "../lib/produtos";
import {
  etapaDe,
  type Autor,
  type DetalheConversa,
  type Evento,
  type LeadDaConversa,
  type Mensagem,
  type Modo,
  type ResumoConversa,
  type StatusLead,
} from "./conversas";
import type { Mudanca } from "./fonteConversas";

type Passo = [minutosAtras: number, quem: Exclude<Autor, "sistema">, texto: string] | [number, "ev", string, Record<string, unknown>?];

interface Roteiro {
  id: string;
  modo: Modo;
  produto: Produto;
  lead: Partial<LeadDaConversa> & { nome: string; telefone: string; status: StatusLead };
  passos: Passo[];
  /** última mensagem do lead ainda não respondida pela IA */
  pendente?: boolean;
}

const CAMPANHA: Record<Produto, { id: string; nome: string }> = {
  programa_atlas: { id: "demo-atlas", nome: "Marinas do litoral SP e RJ" },
  axos_relatorios: { id: "demo-axos", nome: "Inspetores de END" },
};

const H = 60;
const D = 24 * H;

const ROTEIROS: Roteiro[] = [
  {
    id: "demo-c1",
    modo: "humano",
    produto: "programa_atlas",
    lead: {
      nome: "Carlos Mendes", empresa: "Marina Azul", telefone: "+5524999811020", cidade: "Angra dos Reis", uf: "RJ",
      status: "qualificado", score: 70, resumo: "Gerente da marina, recebe cerca de 20 barcos acima de 45 pés. Pediu preço.",
      qualificacao: { "Recebe barcos acima de 45 pés?": "sim", "Quantos?": "uns 20", "Quem decide?": "o dono, mas ele leva a proposta" },
    },
    passos: [
      [D + 4 * H, "ia", "Oi, Carlos, tudo bem? Aqui é o Marcos, do Programa Atlas. A Marina Azul recebe barcos acima de 45 pés?"],
      [D + 4 * H, "ev", "abordado"],
      [D + 3 * H, "lead", "Tudo, quem fala? Recebemos sim"],
      [D + 3 * H, "ev", "respondeu"],
      [D + 3 * H, "ev", "etapa", { de: "topo", para: "meio" }],
      [D + 3 * H - 2, "ia", "Uso uma ferramenta de IA para responder as primeiras mensagens, e a conversa de 15 minutos é comigo, ao vivo. Quantos barcos grandes vocês têm hoje, mais ou menos?"],
      [D + 2 * H, "lead", "Uns 20. O dono decide, mas eu levo a proposta pra ele"],
      [D + 2 * H - 1, "ev", "qualificou", { score: 70 }],
      [D + 2 * H - 1, "ev", "etapa", { de: "meio", para: "final" }],
      [D + 2 * H - 2, "ia", "Perfeito. Como vocês guardam hoje o histórico de manutenção desses barcos?"],
      [6, "lead", "Planilha e papel. Quanto custa?"],
      [5, "ev", "handoff", { motivo: "pediu preço" }],
      [5, "ia", "Boa pergunta. O Marcos vai te responder pessoalmente sobre as condições."],
    ],
  },
  {
    id: "demo-c2",
    modo: "humano",
    produto: "programa_atlas",
    lead: {
      nome: "Ana Souza", empresa: "Iate Clube do Norte", telefone: "+5512998102233", cidade: "Ilhabela", uf: "SP",
      status: "respondeu", score: 45, qualificacao: { "Recebe barcos acima de 45 pés?": "alguns" },
    },
    passos: [
      [2 * D, "ia", "Oi, Ana, tudo bem? Aqui é o Marcos, do Programa Atlas. O Iate Clube do Norte recebe barcos acima de 45 pés?"],
      [2 * D, "ev", "abordado"],
      [3 * H, "lead", "Oi! Alguns sim. Prefiro falar direto com o Marcos, pode ser?"],
      [3 * H, "ev", "respondeu"],
      [3 * H, "ev", "etapa", { de: "topo", para: "meio" }],
      [3 * H - 1, "ev", "handoff", { motivo: "pediu para falar com o Marcos" }],
      [3 * H - 1, "ia", "Claro. O Marcos vai te responder pessoalmente."],
    ],
  },
  {
    id: "demo-c4",
    modo: "ia",
    produto: "programa_atlas",
    lead: {
      nome: "Beatriz Ramos", empresa: "Marina Porto Belo", telefone: "+5547991203344", cidade: "Porto Belo", uf: "SC",
      status: "agendado", score: 85, resumo: "Dona da marina, 35 barcos acima de 45 pés. Call marcada.",
      qualificacao: { "Recebe barcos acima de 45 pés?": "sim", "Quantos?": "35", "Quem decide?": "ela, é a dona" },
    },
    passos: [
      [3 * D, "ia", "Oi, Beatriz, tudo bem? Aqui é o Marcos, do Programa Atlas. A Marina Porto Belo recebe barcos acima de 45 pés?"],
      [3 * D, "ev", "abordado"],
      [2 * D, "lead", "Recebemos, uns 35. Do que se trata?"],
      [2 * D, "ev", "respondeu"],
      [2 * D, "ev", "etapa", { de: "topo", para: "meio" }],
      [2 * D - 1, "ia", "É um dossiê digital de cada barco: manutenção, vistorias e documentos, verificável por QR code. Quem decide sobre isso aí?"],
      [2 * D - 20, "lead", "Eu mesma, sou a dona"],
      [2 * D - 21, "ev", "qualificou", { score: 85 }],
      [2 * D - 21, "ev", "etapa", { de: "meio", para: "final" }],
      [2 * D - 22, "ia", "Ótimo. Topa 15 minutos com o Marcos para ele mostrar? Quinta às 15h ou sexta às 10h?"],
      [2 * D - 40, "lead", "Quinta 15h, por vídeo"],
      [2 * D - 41, "ev", "agendou", { quando: "quinta às 15h", canal: "video" }],
      [2 * D - 41, "ia", "Combinado, quinta às 15h por vídeo. O Marcos te manda o link."],
    ],
  },
  {
    id: "demo-c5",
    modo: "ia",
    produto: "programa_atlas",
    pendente: true,
    lead: { nome: "Joaquim Prado", empresa: "Marina Bracuí", telefone: "+5524998877001", cidade: "Angra dos Reis", uf: "RJ", status: "respondeu" },
    passos: [
      [5 * H, "ia", "Oi, Joaquim, tudo bem? Aqui é o Marcos, do Programa Atlas. A Marina Bracuí recebe barcos acima de 45 pés?"],
      [5 * H, "ev", "abordado"],
      [1, "lead", "Oi, recebemos alguns. Como funciona?"],
      [1, "ev", "respondeu"],
      [1, "ev", "etapa", { de: "topo", para: "meio" }],
    ],
  },
  {
    id: "demo-c6",
    modo: "ia",
    produto: "programa_atlas",
    lead: { nome: "Felipe Duarte", empresa: "Náutica Guarujá", telefone: "+5513997001122", cidade: "Guarujá", uf: "SP", status: "abordado" },
    passos: [
      [2 * H, "ia", "Oi, Felipe, tudo bem? Aqui é o Marcos, do Programa Atlas. A Náutica Guarujá recebe barcos acima de 45 pés?"],
      [2 * H, "ev", "abordado"],
    ],
  },
  {
    id: "demo-c7",
    modo: "ia",
    produto: "programa_atlas",
    lead: { nome: "Sérgio Lopes", empresa: "Marina Itajaí", telefone: "+5547996554433", cidade: "Itajaí", uf: "SC", status: "perdido" },
    passos: [
      [4 * D, "ia", "Oi, Sérgio, tudo bem? Aqui é o Marcos, do Programa Atlas. A Marina Itajaí recebe barcos acima de 45 pés?"],
      [4 * D, "ev", "abordado"],
      [3 * D, "lead", "Não, aqui só barco até 30 pés"],
      [3 * D, "ev", "respondeu"],
      [3 * D, "ev", "etapa", { de: "topo", para: "meio" }],
      [3 * D - 1, "ev", "perdido", { motivo: "só barcos até 30 pés" }],
      [3 * D - 1, "ev", "etapa", { de: "meio", para: "encerrada" }],
      [3 * D - 2, "ia", "Entendi, obrigado pela atenção, Sérgio. Bons ventos!"],
    ],
  },
  {
    id: "demo-c3",
    modo: "humano",
    produto: "axos_relatorios",
    lead: {
      nome: "Rafael Lima", empresa: "Inspeções Vale", telefone: "+5512997445566", cidade: "Taubaté", uf: "SP",
      status: "qualificado", score: 75, resumo: "Equipe de 6 inspetores de END, cerca de 80 laudos por mês no Word.",
      qualificacao: { "Que tipo de inspeção?": "ultrassom e líquido penetrante", "Laudos por mês?": "uns 80", "Equipe?": "6 inspetores", "Ferramenta hoje?": "Word" },
    },
    passos: [
      [D + 6 * H, "ia", "Oi, Rafael, tudo bem? Aqui é o Marcos, do Axos Relatórios. Que tipo de inspeção a Inspeções Vale faz?"],
      [D + 6 * H, "ev", "abordado"],
      [D + 2 * H, "lead", "Ultrassom e LP. Somos 6, uns 80 laudos por mês, tudo no Word"],
      [D + 2 * H, "ev", "respondeu"],
      [D + 2 * H, "ev", "etapa", { de: "topo", para: "meio" }],
      [D + 2 * H - 1, "ev", "qualificou", { score: 75 }],
      [D + 2 * H - 1, "ev", "etapa", { de: "meio", para: "final" }],
      [D + 2 * H - 2, "ia", "Entendi. O app monta o laudo no campo, mesmo sem internet, com revisão de nível 2 e 3. Quer testar?"],
      [40, "lead", "Quero ver com a equipe toda numa demonstração"],
      [39, "ev", "handoff", { motivo: "quer demonstração com a equipe" }],
      [39, "ia", "Ótimo. O Marcos vai falar com você para combinar a demonstração."],
    ],
  },
  {
    id: "demo-c8",
    modo: "ia",
    produto: "axos_relatorios",
    lead: { nome: "Mariana Costa", empresa: "END Sul Inspeções", telefone: "+5541996332211", cidade: "Curitiba", uf: "PR", status: "respondeu", score: 50 },
    passos: [
      [7 * H, "ia", "Oi, Mariana, tudo bem? Aqui é o Marcos, do Axos Relatórios. Que tipo de inspeção vocês fazem?"],
      [7 * H, "ev", "abordado"],
      [90, "lead", "Partícula magnética, principalmente"],
      [90, "ev", "respondeu"],
      [90, "ev", "etapa", { de: "topo", para: "meio" }],
      [89, "ia", "Legal. Quantos laudos vocês fazem por mês, mais ou menos?"],
      [30, "lead", "Uns 40. Vocês integram com o SAP?"],
      [30, "ev", "duvida", { pergunta: "O Axos Relatórios integra com o SAP que a empresa usa?" }],
      [29, "ia", "Vou confirmar essa integração e já te retorno. Enquanto isso, como vocês fazem o laudo hoje: no papel, na planilha ou em algum sistema?"],
    ],
  },
  {
    id: "demo-c9",
    modo: "pausada",
    produto: "axos_relatorios",
    lead: { nome: "Paulo Nunes", empresa: "Laudos PN", telefone: "+5511995223344", cidade: "São Paulo", uf: "SP", status: "respondeu" },
    passos: [
      [2 * D, "ia", "Oi, Paulo, tudo bem? Aqui é o Marcos, do Axos Relatórios. Que tipo de inspeção a Laudos PN faz?"],
      [2 * D, "ev", "abordado"],
      [D, "lead", "Estou viajando, falo semana que vem"],
      [D, "ev", "respondeu"],
      [D, "ev", "etapa", { de: "topo", para: "meio" }],
      [D - 30, "ev", "pausada"],
    ],
  },
  {
    id: "demo-c10",
    modo: "ia",
    produto: "axos_relatorios",
    lead: { nome: "Henrique Alves", empresa: "HA Inspeções", telefone: "+5531994112233", cidade: "Belo Horizonte", uf: "MG", status: "optout" },
    passos: [
      [3 * D, "ia", "Oi, Henrique, tudo bem? Aqui é o Marcos, do Axos Relatórios. Que tipo de inspeção vocês fazem?"],
      [3 * D, "ev", "abordado"],
      [3 * D - 60, "lead", "Não tenho interesse, pare de mandar"],
      [3 * D - 60, "ev", "respondeu"],
      [3 * D - 60, "ev", "etapa", { de: "topo", para: "meio" }],
      [3 * D - 61, "ev", "optout", { motivo: "pediu para parar" }],
      [3 * D - 61, "ev", "etapa", { de: "meio", para: "encerrada" }],
      [3 * D - 62, "ia", "Tudo certo, não vou mais te enviar mensagens. Obrigado pela atenção."],
    ],
  },
];

// --- memória ---------------------------------------------------------------------

interface Registro {
  resumo: ResumoConversa;
  detalhe: DetalheConversa;
}

let registros: Registro[] | null = null;
const ouvintes = new Set<(m: Mudanca) => void>();
let sequencia = 0;
const novoId = (prefixo: string) => `${prefixo}-${++sequencia}`;

function montar(): Registro[] {
  const agora = Date.now();
  const quando = (min: number) => new Date(agora - min * 60_000).toISOString();
  return ROTEIROS.map((r) => {
    const mensagens: Mensagem[] = [];
    const eventos: Evento[] = [];
    for (const passo of r.passos) {
      if (passo[1] === "ev") {
        const [min, , tipo, dados] = passo;
        eventos.push({ id: novoId("ev"), tipo, dados: dados ?? {}, criado_em: quando(min) });
      } else {
        const [min, quem, texto] = passo;
        mensagens.push({
          id: novoId("msg"), autor: quem, direcao: quem === "lead" ? "entrada" : "saida", texto, criado_em: quando(min), processada: true,
        });
      }
    }
    const ultima = mensagens[mensagens.length - 1];
    if (r.pendente && ultima) ultima.processada = false;
    const entradas = mensagens.filter((m) => m.direcao === "entrada");
    const lead: LeadDaConversa = {
      id: `${r.id}-lead`, empresa: null, cidade: null, uf: null, score: null, qualificacao: {}, resumo: null, observacao: null,
      origem: "csv", campanha_id: CAMPANHA[r.produto].id, campanha: CAMPANHA[r.produto].nome, produto: r.produto, ...r.lead,
    };
    return {
      resumo: {
        id: r.id,
        modo: r.modo,
        ultima_mensagem_em: ultima?.criado_em ?? null,
        ultima_entrada_em: entradas[entradas.length - 1]?.criado_em ?? null,
        reiniciada_em: null,
        lead,
        ultima: ultima ?? null,
      },
      detalhe: { mensagens, eventos },
    };
  });
}

function dados(): Registro[] {
  registros ??= montar();
  return registros;
}

const copia = <T,>(v: T): T => structuredClone(v);
const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));

function avisar(tabela: Mudanca["tabela"], linha: Record<string, unknown>) {
  for (const ouvinte of ouvintes) ouvinte({ tabela, linha });
}

function registro(conversaId: string): Registro {
  const r = dados().find((x) => x.resumo.id === conversaId);
  if (!r) throw new Error("Conversa não encontrada.");
  return r;
}

function evento(r: Registro, tipo: string, dadosEv: Record<string, unknown> = {}) {
  r.detalhe.eventos.push({ id: novoId("ev"), tipo, dados: dadosEv, criado_em: new Date().toISOString() });
}

function mudarModo(r: Registro, modo: Modo) {
  r.resumo.modo = modo;
  avisar("conversas", { id: r.resumo.id, modo });
}

export async function listarDemo(): Promise<ResumoConversa[]> {
  await espera(250);
  return copia(dados().map((r) => r.resumo));
}

export async function detalheDemo(conversaId: string): Promise<DetalheConversa> {
  await espera(150);
  return copia(registro(conversaId).detalhe);
}

export function assinarDemo(aoMudar: (m: Mudanca) => void): () => void {
  ouvintes.add(aoMudar);
  return () => {
    ouvintes.delete(aoMudar);
  };
}

const ENCERRADOS: StatusLead[] = ["optout", "perdido"];
const EVENTO_DO_STATUS: Partial<Record<StatusLead, string>> = {
  respondeu: "respondeu", qualificado: "qualificou", agendado: "agendou", perdido: "perdido", optout: "optout",
};

export const acoesDemo = {
  async assumir(id: string) {
    const r = registro(id);
    if (r.resumo.modo === "humano") return;
    evento(r, "handoff", { motivo: "Marcos assumiu pelo painel" });
    mudarModo(r, "humano");
  },
  async devolver(id: string) {
    const r = registro(id);
    if (ENCERRADOS.includes(r.resumo.lead.status)) {
      throw new Error("A IA não conversa com quem saiu da prospecção (opt-out ou perdido).");
    }
    if (r.resumo.modo === "ia") return;
    evento(r, "devolvida_ia");
    mudarModo(r, "ia");
  },
  async recomecar(id: string) {
    const r = registro(id);
    if (ENCERRADOS.includes(r.resumo.lead.status)) {
      throw new Error("A IA não conversa com quem saiu da prospecção (opt-out ou perdido).");
    }
    if (r.resumo.lead.status === "agendado") r.resumo.lead.status = "respondeu";
    r.resumo.reiniciada_em = new Date().toISOString();
    evento(r, "recomecada_ia", { modo_anterior: r.resumo.modo });
    mudarModo(r, "ia");
  },
  async pausar(id: string) {
    const r = registro(id);
    if (r.resumo.modo === "pausada") return;
    evento(r, "pausada");
    mudarModo(r, "pausada");
  },
  async responder(id: string, texto: string) {
    const r = registro(id);
    if (r.resumo.modo !== "humano") throw new Error("Assuma a conversa para escrever.");
    if (r.resumo.lead.status === "optout") throw new Error("Este contato pediu para não receber mensagens. Nada foi enviado.");
    await espera(300);
    const m: Mensagem = {
      id: novoId("msg"), autor: "humano", direcao: "saida", texto: texto.trim(), criado_em: new Date().toISOString(), processada: true,
    };
    r.detalhe.mensagens.push(m);
    r.resumo.ultima = m;
    r.resumo.ultima_mensagem_em = m.criado_em;
    avisar("mensagens", { conversa_id: id });
  },
  async alterarLead(leadId: string, campos: { status?: StatusLead; observacao?: string }) {
    const r = dados().find((x) => x.resumo.lead.id === leadId);
    if (!r) throw new Error("Lead não encontrado.");
    const lead = r.resumo.lead;
    const anterior = lead.status;
    if (campos.observacao !== undefined) lead.observacao = campos.observacao.trim() || null;
    if (campos.status && campos.status !== anterior) {
      if (anterior === "optout") throw new Error("Opt-out não pode ser desfeito: o contato pediu para não receber mensagens.");
      lead.status = campos.status;
      if (etapaDe(anterior) !== etapaDe(campos.status)) {
        evento(r, "etapa", { de: etapaDe(anterior), para: etapaDe(campos.status), status_de: anterior, status_para: campos.status });
      }
      evento(r, EVENTO_DO_STATUS[campos.status] ?? "status_alterado", { origem: "painel", de: anterior, para: campos.status });
    }
    avisar("leads", { id: leadId });
  },
};
