/**
 * Campanhas da demonstração: números tirados dos leads fictícios, edição com as mesmas regras do
 * backend e um simulador de mentira (segue as perguntas do roteiro, sem chamar a IA).
 */
import { diaDe } from "../lib/formato";
import { infoProduto } from "../lib/produtos";
import { numerosDe, type AcaoSimulada, type CampanhaCompleta, type RespostaSimulada, type ResumoCampanha } from "./campanhas";
import { entradaDemo } from "./demo";
import { campanhasDaDemo } from "./demoCampanhasDados";
import { listarLeadsDemo } from "./demoLeads";
import type { Midia } from "./midias";

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));
let sequencia = 0;

export async function listarCampanhasDemo(): Promise<ResumoCampanha[]> {
  const leads = await listarLeadsDemo();
  // envios e respostas: os mesmos 14 dias fictícios das Medições, para os números baterem
  const agora = new Date();
  const hoje = diaDe(agora);
  const medicoes = entradaDemo(agora);
  return campanhasDaDemo().map((c) => {
    const fila = numerosDe(leads.map((l) => ({ ...l, abordado_em: null })), c.id, hoje, diaDe);
    const enviados = medicoes.leads.filter((l) => l.campanha_id === c.id);
    return {
      campanha: structuredClone(c),
      numeros: {
        ...fila,
        abordados: enviados.length,
        responderam: medicoes.eventos.filter((e) => e.campanha_id === c.id && e.tipo === "respondeu").length,
        enviadosHoje: enviados.filter((l) => diaDe(l.abordado_em) === hoje).length,
      },
    };
  });
}

function conferir(c: CampanhaCompleta) {
  const outras = campanhasDaDemo().filter((x) => x.id !== c.id);
  const deOutro = outras.find((x) => x.instancia_evolution === c.instancia_evolution && x.produto !== c.produto);
  if (deOutro) {
    throw new Error(`A instância ${c.instancia_evolution} é do ${infoProduto(deOutro.produto).nome} (campanha ${deOutro.nome}). Cada produto tem o seu número.`);
  }
  if (c.ativa) {
    if (!c.roteiro.trim()) throw new Error("Escreva o roteiro antes de ativar: sem ele a IA não sabe o que oferecer.");
    const ativa = outras.find((x) => x.ativa && x.instancia_evolution === c.instancia_evolution);
    if (ativa) {
      throw new Error(`A campanha ${ativa.nome} já está ativa no mesmo número. Pause ela antes: duas campanhas ativas no mesmo chip dobrariam os envios do dia.`);
    }
  }
}

export async function criarCampanhaDemo(campos: Record<string, unknown>): Promise<CampanhaCompleta> {
  await espera(300);
  const nova = {
    ...(campos as Partial<CampanhaCompleta>),
    id: `demo-nova-${++sequencia}`,
    ativa: false,
    aquecimento_desde: diaDe(new Date()),
    criado_em: new Date().toISOString(),
  } as CampanhaCompleta;
  conferir(nova);
  campanhasDaDemo().push(nova);
  return structuredClone(nova);
}

export async function editarCampanhaDemo(id: string, campos: Record<string, unknown>): Promise<CampanhaCompleta> {
  await espera(300);
  const atual = campanhasDaDemo().find((c) => c.id === id);
  if (!atual) throw new Error("Campanha não encontrada.");
  if (campos.produto && campos.produto !== atual.produto) {
    throw new Error("O produto não muda depois de criada a campanha: crie uma campanha nova.");
  }
  const mudancas: Partial<CampanhaCompleta> = { ...(campos as Partial<CampanhaCompleta>) };
  if (mudancas.aquecimento && !atual.aquecimento) mudancas.aquecimento_desde = diaDe(new Date());
  const nova = { ...atual, ...mudancas };
  conferir(nova);
  Object.assign(atual, mudancas);
  return structuredClone(atual);
}

const PRECO = /pre[cç]o|quanto custa|valor|mensalidade/i;
const SAIR = /n[aã]o tenho interesse|pare|parar|sair|remover|n[aã]o quero/i;
const ACEITE = /pode ser|bora|vamos|amanh[aã]|ter[cç]a|quinta|segunda|sexta|quarta|\d+h/i;
const MATERIAL = /material|apresenta[cç][aã]o|v[ií]deo|pdf|cat[aá]logo|mostrar|ver como/i;

/** Responde seguindo as perguntas numeradas do roteiro, uma por vez. */
export async function simularDemo(
  campanha: Pick<CampanhaCompleta, "nome_atendente" | "roteiro" | "produto" | "objetivo">,
  lead: { nome?: string; empresa?: string },
  mensagens: { autor: "lead" | "ia"; texto: string; midia_id?: string }[],
  midias: Midia[] = [],
): Promise<RespostaSimulada> {
  await espera(700);
  const custo = 0.0012;
  const perguntas = campanha.roteiro
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => /^\d+\.\s*\S/.test(l))
    .map((l) => l.replace(/^\d+\.\s*/, ""));
  const produto = infoProduto(campanha.produto).nome;

  if (!mensagens.length) {
    const nome = lead.nome?.trim() ? `, ${lead.nome.trim()}` : "";
    const primeira = perguntas[0] ? ` ${perguntas[0]}` : ` Posso te contar em 1 minuto como funciona?`;
    return {
      texto: `Oi${nome}, tudo bem? Aqui é o ${campanha.nome_atendente}, do ${produto}.${primeira}`,
      acoes: [], humano: false, encerrado: false, custo_usd: custo,
    };
  }

  const ultima = mensagens[mensagens.length - 1].texto;
  const acao = (ferramenta: string, entrada: Record<string, unknown>): AcaoSimulada[] => [{ ferramenta, entrada }];
  if (SAIR.test(ultima)) {
    return { texto: "Tudo certo, não vou mais te enviar mensagens. Obrigado pela atenção!", acoes: acao("registrar_optout", { motivo: "pediu para parar" }), humano: false, encerrado: true, custo_usd: custo };
  }
  const enviadas = new Set(mensagens.map((m) => m.midia_id).filter(Boolean));
  const arquivo = MATERIAL.test(ultima) ? midias.find((m) => !enviadas.has(m.id)) : undefined;
  if (arquivo) {
    const rotulo = { imagem: "imagem", video: "vídeo", audio: "áudio", documento: "PDF" }[arquivo.tipo];
    return {
      texto: "Claro, te mando agora.",
      acoes: acao("enviar_midia", { midia: arquivo.id, nome: arquivo.nome, tipo: arquivo.tipo }),
      humano: false, encerrado: false, custo_usd: custo,
      midias: [{ id: arquivo.id, nome: arquivo.nome, tipo: arquivo.tipo, texto: `[arquivo enviado: ${arquivo.nome} (${rotulo})]` }],
    };
  }
  if (PRECO.test(ultima)) {
    return { texto: null, acoes: acao("transferir_para_humano", { motivo: "pediu preço", urgencia: "alta" }), humano: true, encerrado: false, custo_usd: custo };
  }
  const feitas = mensagens.filter((m) => m.autor === "ia").length;
  if (feitas > perguntas.length && ACEITE.test(ultima)) {
    return { texto: "Combinado! O Marcos te manda o link da conversa.", acoes: acao("agendar_call", { quando: ultima, canal: "video" }), humano: false, encerrado: false, custo_usd: custo };
  }
  if (feitas < perguntas.length) {
    const acoes = feitas >= 2 ? acao("registrar_qualificacao", { score: 40 + feitas * 10 }) : [];
    return { texto: `Entendi. ${perguntas[feitas]}`, acoes, humano: false, encerrado: false, custo_usd: custo };
  }
  return {
    texto: `Obrigado pelas respostas. O próximo passo é ${campanha.objetivo || "uma conversa rápida com o Marcos"}. Que dia fica bom para você?`,
    acoes: [], humano: false, encerrado: false, custo_usd: custo,
  };
}
