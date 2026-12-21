/**
 * Dados fictícios para conferir o visual em localhost (VITE_MODO_DEMO=1).
 * Geram linhas no mesmo formato do banco, então passam pelo mesmo cálculo das medições.
 */
import { estadoDemo } from "./demoConexao";
import { diaCurto, diaDaSemana, diaDe, ultimosDias } from "../lib/formato";
import { diaDoTeto, limiteDoDia } from "./campanhas";
import type { Campanha, ConversaHumano, EntradaMedicoes, EventoFunil, LeadEnviado, TipoFunil, UsoIa } from "./tipos";
import { calcularMedicoes, type MedicaoProduto } from "./medicoes";
import type { ItemVerificacao, Verificacoes } from "./verificacoes";

interface Perfil {
  campanha: Campanha;
  enviados: number;
  responderam: number;
  qualificados: number;
  agendadas: number;
  optout: number;
  custo: number;
  humanos: Omit<ConversaHumano, "campanha_id">[];
}

const PERFIS: Perfil[] = [
  {
    campanha: {
      id: "demo-atlas", nome: "Marinas do litoral SP e RJ", produto: "programa_atlas", ativa: true,
      instancia_evolution: "prospector-atlas", limite_diario: 50, criado_em: "2026-12-01T12:00:00Z", aquecimento: true,
    },
    enviados: 120, responderam: 22, qualificados: 9, agendadas: 4, optout: 3, custo: 0.29,
    humanos: [
      { id: "demo-c1", nome: "Carlos Mendes", empresa: "Marina Azul", ultima_mensagem_em: null },
      { id: "demo-c2", nome: "Ana Souza", empresa: "Iate Clube do Norte", ultima_mensagem_em: null },
    ],
  },
  {
    campanha: {
      id: "demo-axos", nome: "Inspetores de END", produto: "axos_relatorios", ativa: true,
      instancia_evolution: "prospector-axos", limite_diario: 15, criado_em: "2026-12-01T12:00:00Z", aquecimento: false,
    },
    enviados: 64, responderam: 9, qualificados: 3, agendadas: 1, optout: 1, custo: 0.13,
    humanos: [{ id: "demo-c3", nome: "Rafael Lima", empresa: "Inspeções Vale", ultima_mensagem_em: null }],
  },
];

const PADRAO = [11, 13, 12, 14, 10, 13, 12, 11, 14, 12];

/** Distribui `total` pelos dias úteis (o worker não envia no fim de semana), sem passar do limite. */
function distribuir(total: number, dias: string[], limite: number): number[] {
  const uteis = dias.map((d) => !["sáb.", "dom."].includes(diaDaSemana(d)));
  const valores = dias.map((_, i) => (uteis[i] ? PADRAO[i % PADRAO.length] : 0));
  const soma = valores.reduce((a, b) => a + b, 0) || 1;
  const escalados = valores.map((v) => Math.min(limite, Math.floor((v * total) / soma)));
  let falta = total - escalados.reduce((a, b) => a + b, 0);
  for (let i = 0; falta > 0 && i < dias.length * 2; i++) {
    const j = i % dias.length;
    if (uteis[j] && escalados[j] < limite) {
      escalados[j]++;
      falta--;
    }
  }
  return escalados;
}

function horario(dia: string, minutos: number): string {
  // 12:00 UTC = 09:00 em São Paulo
  return new Date(Date.parse(`${dia}T12:00:00Z`) + minutos * 60_000).toISOString();
}

export function entradaDemo(agora = new Date()): EntradaMedicoes {
  const dias = ultimosDias(14, agora);
  const entrada: EntradaMedicoes = { campanhas: [], leads: [], eventos: [], usos: [], humanos: [] };

  for (const p of PERFIS) {
    // o mesmo aquecimento da tela de Campanhas na demonstração: começou há 9 dias
    const c = { ...p.campanha, aquecimento_desde: diaDe(new Date(agora.getTime() - 9 * 86_400_000)) };
    entrada.campanhas.push(c);
    const leads: LeadEnviado[] = [];
    distribuir(p.enviados, dias, 15).forEach((n, i) => {
      for (let k = 0; k < n; k++) {
        const quando = horario(dias[i], k * 25);
        if (Date.parse(quando) <= agora.getTime()) {
          leads.push({ id: `${c.id}-l${leads.length}`, campanha_id: c.id, abordado_em: quando });
        }
      }
    });
    entrada.leads.push(...leads);

    // respostas espalhadas pelos leads; as etapas seguintes saem de quem respondeu
    const passo = Math.max(1, Math.floor(leads.length / p.responderam));
    const responderam = leads.filter((_, i) => i % passo === 0).slice(0, p.responderam);
    const evento = (lead: LeadEnviado, tipo: TipoFunil, horas: number): EventoFunil => {
      const quando = new Date(Math.min(Date.parse(lead.abordado_em) + horas * 3_600_000, agora.getTime()));
      return { lead_id: lead.id, campanha_id: c.id, tipo, criado_em: quando.toISOString() };
    };
    responderam.forEach((l) => entrada.eventos.push(evento(l, "respondeu", 2)));
    responderam.slice(0, p.qualificados).forEach((l) => entrada.eventos.push(evento(l, "qualificou", 3)));
    responderam.slice(0, p.agendadas).forEach((l) => entrada.eventos.push(evento(l, "agendou", 4)));
    responderam.slice(-p.optout).forEach((l) => entrada.eventos.push(evento(l, "optout", 3)));

    // custo de IA nos últimos 5 dias (fica dentro do mês e do período)
    const usos: UsoIa[] = Array.from({ length: 10 }, (_, i) => ({
      campanha_id: c.id,
      custo_usd: p.custo / 10,
      criado_em: new Date(agora.getTime() - (i + 1) * 11 * 3_600_000).toISOString(),
    }));
    entrada.usos.push(...usos);

    entrada.humanos.push(
      ...p.humanos.map((h, i) => ({
        ...h,
        campanha_id: c.id,
        ultima_mensagem_em: new Date(agora.getTime() - (i * 40 + 6) * 60_000).toISOString(),
      })),
    );
  }
  return entrada;
}

const ok = (id: string, titulo: string, detalhe: string) => ({ id, titulo, estado: "ok" as const, detalhe });
const info = (id: string, titulo: string, detalhe: string) => ({ id, titulo, estado: "info" as const, detalhe });

function textoAquecimento(c: Campanha, hoje: string): string {
  if (!c.aquecimento) return `Desligado: limite fixo de ${c.limite_diario} por dia.`;
  const limite = limiteDoDia({ aquecimento: true, aquecimento_desde: c.aquecimento_desde ?? hoje, limite_diario: c.limite_diario }, hoje);
  const teto = diaDoTeto({ aquecimento: true, aquecimento_desde: c.aquecimento_desde ?? hoje, limite_diario: c.limite_diario })!;
  return limite >= c.limite_diario
    ? `Ligado e já no limite de ${c.limite_diario} por dia.`
    : `Ligado: hoje até ${limite} por dia, subindo 10 por semana até ${c.limite_diario} (em ${diaCurto(teto)}).`;
}

function itensNumero(m: MedicaoProduto, instancia: string, c: Campanha, hoje: string): ItemVerificacao[] {
  const { enviados, responderam } = m.funil;
  const campanha = c.nome;
  return [
    estadoDemo(instancia) === "open"
      ? ok("conexao", "Conexão com a Evolution", `Conectado (instância ${instancia}).`)
      : {
          id: "conexao", titulo: "Conexão com a Evolution", estado: "falha" as const,
          detalhe: `Desconectado (instância ${instancia}, estado close).`, acao: { rotulo: "Reconectar", destino: "/configuracoes" },
        },
    ok("webhook", "Webhook recebendo", "Último evento há 4 min."),
    ok("campanha", "Campanha ligada ao número", `${campanha} usa a instância ${instancia}.`),
    ok("ativa", "Campanha ativa", "Ativa."),
    ok("envios_hoje", "Envios de hoje", `${m.enviosHoje} de ${m.limiteHoje}.`),
    (c.aquecimento ? ok : info)("aquecimento", "Aquecimento do chip", textoAquecimento(c, hoje)),
    info("bloqueios", "Bloqueios e denúncias", "Ainda não medido: a Evolution não avisa quando um contato bloqueia ou denuncia."),
    enviados >= 50
      ? ok("taxa_resposta", "Taxa de resposta", `${Math.round((responderam / enviados) * 100)}% (${responderam} de ${enviados}).`)
      : info("taxa_resposta", "Taxa de resposta", `${responderam} de ${enviados} responderam. A checagem vale a partir de 50 abordagens.`),
    ok("numero_errado", "Mensagens no número errado (24 h)", "Nenhuma."),
    ok("erros_envio", "Erros de envio (24 h)", "Nenhum."),
  ];
}

export function verificacoesDemo(agora = new Date()): Verificacoes {
  const entrada = entradaDemo(agora);
  const [mAtlas, mAxos] = calcularMedicoes(entrada, 14, agora).produtos;
  const hoje = diaDe(agora);
  const campanha = (id: string) => entrada.campanhas.find((c) => c.id === id)!;
  const axos = itensNumero(mAxos, "prospector-axos", campanha("demo-axos"), hoje);
  axos[8] = {
    id: "numero_errado", titulo: "Mensagens no número errado (24 h)", estado: "atencao",
    detalhe: "1 lead de outro produto escreveu neste número. A IA não respondeu.",
  };
  axos[9] = {
    id: "erros_envio", titulo: "Erros de envio (24 h)", estado: "atencao",
    detalhe: "1 erro. Último: a Evolution respondeu HTTP 500.",
  };
  return {
    gerado_em: agora.toISOString(),
    sistema: [
      ok("backend", "Backend", "Respondendo. Ligado às 08:02."),
      ok("redis", "Redis", "Conectado. Esta cópia do backend roda o worker."),
      ok("worker", "Worker de envio", "Rodando. Última rodada agora há pouco."),
      ok("banco", "Banco de dados", "Consultado agora."),
      ok("ia", "IA", "claude-haiku-5-5. Última resposta há 12 min."),
      ok("modo_teste", "Modo de teste", "Ligado: só envia para 1 número liberado."),
    ],
    numeros: [
      {
        produto: "programa_atlas", nome: "Programa Atlas", instancia: "prospector-atlas",
        campanha: { id: "demo-atlas", nome: "Marinas do litoral SP e RJ" },
        itens: itensNumero(mAtlas, "prospector-atlas", campanha("demo-atlas"), hoje),
      },
      {
        produto: "axos_relatorios", nome: "Axos Relatórios", instancia: "prospector-axos",
        campanha: { id: "demo-axos", nome: "Inspetores de END" },
        itens: axos.map((i) => (i.estado === "atencao" ? { ...i, acao: { rotulo: "Abrir conversas", destino: "/conversas?produto=axos-relatorios" } } : i)),
      },
    ],
  };
}
