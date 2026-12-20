/** Garimpo da demonstração (VITE_MODO_DEMO=1): configuração e rodadas fictícias, só na memória. */
import type { Produto } from "../lib/produtos";
import { campanhasDaDemo } from "./demoCampanhasDados";
import { proximoEstado, type ConfigGarimpo, type RodadaGarimpo, type ServidorGarimpo } from "./garimpo";

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));
const TETO = 900;

const campanhaDo = (produto: Produto) => campanhasDaDemo().find((c) => c.produto === produto)?.id ?? null;

let configs: ConfigGarimpo[] = [
  {
    produto: "programa_atlas", ativo: true, campanha_id: campanhaDo("programa_atlas"), estados: ["BA", "PR", "RJ", "SC", "SP"],
    termos: ["marina", "clube náutico", "iate clube", "garagem náutica"], buscas_por_dia: 10, atualizado_em: null,
  },
  {
    produto: "axos_relatorios", ativo: false, campanha_id: null, estados: [],
    termos: ["ensaios não destrutivos", "inspeção de solda", "inspeção de equipamentos", "ultrassom industrial"], buscas_por_dia: 10, atualizado_em: null,
  },
];

function rodadaDemo(produto: Produto, uf: string, diasAtras: number, campos: Partial<RodadaGarimpo> = {}): RodadaGarimpo {
  const inicio = new Date(Date.now() - diasAtras * 86_400_000);
  inicio.setHours(7, 4, 0, 0);
  return {
    id: crypto.randomUUID(), produto, uf, fonte: "google_maps", origem: "agenda", iniciada_em: inicio.toISOString(),
    terminada_em: new Date(inicio.getTime() + 95_000).toISOString(), buscas: 10, encontradas: 0, novos: 0, repetidos: 0,
    sem_telefone: 0, sem_whatsapp: 0, optout: 0, fora_do_perfil: 0, custo_ia_usd: 0, erro: null, ...campos,
  };
}

let rodadas: RodadaGarimpo[] = [
  rodadaDemo("programa_atlas", "SC", 0, { encontradas: 118, novos: 21, fora_do_perfil: 52, sem_whatsapp: 9, sem_telefone: 14, repetidos: 22, custo_ia_usd: 0.0041 }),
  rodadaDemo("programa_atlas", "RJ", 1, { encontradas: 131, novos: 26, fora_do_perfil: 61, sem_whatsapp: 11, sem_telefone: 18, repetidos: 14, optout: 1, custo_ia_usd: 0.0046 }),
  rodadaDemo("programa_atlas", "PR", 2, { buscas: 6, encontradas: 54, novos: 7, fora_do_perfil: 30, sem_whatsapp: 4, sem_telefone: 9, repetidos: 4, custo_ia_usd: 0.0019 }),
  rodadaDemo("programa_atlas", "BA", 3, {
    buscas: 4, encontradas: 47, novos: 9, fora_do_perfil: 25, sem_telefone: 8, repetidos: 5, custo_ia_usd: 0.0017,
    erro: "Não deu para conferir o WhatsApp na Evolution; os leads entraram com essa anotação.",
  }),
  rodadaDemo("axos_relatorios", "MG", 5, { origem: "painel", buscas: 3, encontradas: 41, novos: 11, fora_do_perfil: 19, sem_whatsapp: 3, sem_telefone: 8, custo_ia_usd: 0.0015 }),
];

const rodando = new Set<Produto>();

export async function configGarimpoDemo(): Promise<ConfigGarimpo[]> {
  await espera(200);
  return structuredClone(configs);
}

export async function rodadasDemo(): Promise<RodadaGarimpo[]> {
  await espera(250);
  return structuredClone([...rodadas].sort((a, b) => b.iniciada_em.localeCompare(a.iniciada_em)));
}

const ultimaUf = (produto: Produto) => rodadas.filter((r) => r.produto === produto).sort((a, b) => b.iniciada_em.localeCompare(a.iniciada_em))[0]?.uf ?? null;
const hoje = () => new Date().toDateString();

export async function servidorGarimpoDemo(): Promise<ServidorGarimpo> {
  await espera(200);
  const mes = new Date().toISOString().slice(0, 7);
  const produtos: ServidorGarimpo["produtos"] = {};
  for (const c of configs) {
    produtos[c.produto] = {
      proximo_uf: proximoEstado(c.estados, ultimaUf(c.produto)),
      buscas_hoje: rodadas.filter((r) => r.produto === c.produto && new Date(r.iniciada_em).toDateString() === hoje()).reduce((s, r) => s + r.buscas, 0),
      rodando: rodando.has(c.produto),
    };
  }
  return { chave_google: true, teto_mes: TETO, hora: 7, buscas_mes: rodadas.filter((r) => r.iniciada_em.startsWith(mes)).reduce((s, r) => s + r.buscas, 0), produtos };
}

export async function editarGarimpoDemo(produto: Produto, campos: Record<string, unknown>): Promise<ConfigGarimpo> {
  await espera(300);
  configs = configs.map((c) => (c.produto === produto ? { ...c, ...(campos as Partial<ConfigGarimpo>), atualizado_em: new Date().toISOString() } : c));
  return structuredClone(configs.find((c) => c.produto === produto)!);
}

export async function rodarGarimpoDemo(produto: Produto): Promise<{ iniciada: true; uf: string; limite: number }> {
  await espera(300);
  const c = configs.find((x) => x.produto === produto)!;
  if (rodando.has(produto)) throw new Error("Já tem uma rodada deste produto em andamento. Espere ela terminar.");
  if (!c.campanha_id) throw new Error("Escolha a campanha que recebe os leads do garimpo.");
  if (!c.estados.length) throw new Error("Escolha pelo menos um estado.");
  const usadasHoje = rodadas.filter((r) => r.produto === produto && new Date(r.iniciada_em).toDateString() === hoje()).reduce((s, r) => s + r.buscas, 0);
  const limite = c.buscas_por_dia - usadasHoje;
  if (limite <= 0) throw new Error(`As ${c.buscas_por_dia} buscas de hoje deste produto já foram usadas.`);
  const uf = proximoEstado(c.estados, ultimaUf(produto))!;
  const rodada = rodadaDemo(produto, uf, 0, { origem: "painel", iniciada_em: new Date().toISOString(), terminada_em: null, buscas: 0 });
  rodadas = [rodada, ...rodadas];
  rodando.add(produto);
  setTimeout(() => {
    const buscas = Math.min(limite, 4);
    rodadas = rodadas.map((r) =>
      r.id === rodada.id
        ? { ...r, terminada_em: new Date().toISOString(), buscas, encontradas: 52, novos: 8, fora_do_perfil: 27, sem_whatsapp: 4, sem_telefone: 7, repetidos: 6, custo_ia_usd: 0.0018 }
        : r,
    );
    rodando.delete(produto);
  }, 6000);
  return { iniciada: true, uf, limite };
}
