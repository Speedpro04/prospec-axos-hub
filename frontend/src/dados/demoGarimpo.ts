/** Garimpo da demonstração (VITE_MODO_DEMO=1): configuração e rodadas fictícias, só na memória. */
import type { Produto } from "../lib/produtos";
import { campanhasDaDemo } from "./demoCampanhasDados";
import { proximoEstado, type Atividade, type BaseCnpj, type ConfigGarimpo, type RodadaGarimpo, type ServidorGarimpo } from "./garimpo";

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));
const TETO = 900;

const campanhaDo = (produto: Produto) => campanhasDaDemo().find((c) => c.produto === produto)?.id ?? null;

// Uma amostra da tabela de atividades da Receita (a de verdade tem cerca de 1.400).
const CNAES: Atividade[] = [
  ["2513600", "Fabricação de obras de caldeiraria pesada"],
  ["3011302", "Construção de embarcações para uso comercial e para usos especiais, exceto de grande porte"],
  ["3012100", "Construção de embarcações para esporte e lazer"],
  ["3311200", "Manutenção e reparação de tanques, reservatórios metálicos e caldeiras, exceto para veículos"],
  ["3317101", "Manutenção e reparação de embarcações e estruturas flutuantes"],
  ["3317102", "Manutenção e reparação de embarcações para esporte e lazer"],
  ["4292802", "Obras de montagem industrial"],
  ["4763605", "Comércio varejista de embarcações e outros veículos recreativos; peças e acessórios"],
  ["5099801", "Transporte aquaviário para passeios turísticos"],
  ["5239799", "Atividades auxiliares dos transportes aquaviários não especificadas anteriormente"],
  ["7112000", "Serviços de engenharia"],
  ["7119799", "Atividades técnicas relacionadas à engenharia e arquitetura não especificadas anteriormente"],
  ["7120100", "Testes e análises técnicas"],
  ["7719501", "Locação de embarcações sem tripulação, exceto para fins recreativos"],
  ["9312300", "Clubes sociais, esportivos e similares"],
  ["9329899", "Outras atividades de recreação e lazer não especificadas anteriormente"],
].map(([codigo, descricao]) => ({ codigo, descricao }));

let configs: ConfigGarimpo[] = [
  {
    produto: "programa_atlas", ativo: true, campanha_id: campanhaDo("programa_atlas"), fonte: "cnpj", estados: ["BA", "PR", "RJ", "SC", "SP"],
    termos: ["marina", "clube náutico", "iate clube", "garagem náutica"], buscas_por_dia: 10,
    cnaes: ["9329899", "9312300", "3317102", "5099801", "5239799"], cnae_secundaria: false,
    palavras: ["marina", "náutic", "iate", "yacht", "boat", "barco"], empresas_por_dia: 100, atualizado_em: null,
  },
  {
    produto: "axos_relatorios", ativo: false, campanha_id: null, fonte: "cnpj", estados: [],
    termos: ["ensaios não destrutivos", "inspeção de solda", "inspeção de equipamentos", "ultrassom industrial"], buscas_por_dia: 10,
    cnaes: ["7120100"], cnae_secundaria: false, palavras: [], empresas_por_dia: 100, atualizado_em: null,
  },
];

// Quantas empresas de cada estado a base da demonstração tem para cada produto.
const BASE_POR_UF: Record<string, number> = { BA: 38, PR: 41, RJ: 96, SC: 77, SP: 212, MG: 64, RS: 58 };
const avaliadas: Record<string, number> = {};
let base: BaseCnpj = {
  referencia: "2026-11", empresas: 18_734, atualizada_em: new Date(Date.now() - 23 * 86_400_000).toISOString(), publicado: "2026-12",
  automatico: true, atualizando: null, ultimo_erro: null,
};

export async function cnaesDemo(): Promise<Atividade[]> {
  await espera(150);
  return structuredClone(CNAES);
}

/** Simula a atualização da base: umas dezenas de segundos em vez de perto de uma hora. */
export async function atualizarBaseDemo(): Promise<{ iniciada: true }> {
  await espera(300);
  if (base.atualizando) throw new Error("A base da Receita já está sendo atualizada. Espere terminar.");
  const etapas: [string, number][] = [["tabelas", 0], ...Array.from({ length: 10 }, (_, i): [string, number] => ["estabelecimentos", i]), ...Array.from({ length: 10 }, (_, i): [string, number] => ["empresas", i]), ["gravando", 0]];
  let i = 0;
  base = { ...base, atualizando: { etapa: "começando", lidos: 0, total: 0 } };
  const passo = setInterval(() => {
    if (i >= etapas.length) {
      clearInterval(passo);
      base = { ...base, referencia: "2026-12", empresas: 19_102, atualizada_em: new Date().toISOString(), atualizando: null };
      return;
    }
    const [etapa, lidos] = etapas[i++];
    base = { ...base, atualizando: { etapa, lidos, total: etapa === "estabelecimentos" || etapa === "empresas" ? 10 : 0 } };
  }, 1500);
  return { iniciada: true };
}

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
  rodadaDemo("programa_atlas", "SC", 0, { fonte: "cnpj", buscas: 0, encontradas: 60, novos: 14, fora_do_perfil: 31, sem_whatsapp: 7, repetidos: 8, custo_ia_usd: 0.0027 }),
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

// as atividades que estavam nos filtros quando a base da demonstração foi baixada
const CNAES_DA_BASE = new Set(["9329899", "9312300", "3317102", "5099801", "5239799", "7120100"]);

function restantesDe(c: ConfigGarimpo): Record<string, number> {
  return Object.fromEntries(c.estados.map((uf) => [uf, Math.max(0, (BASE_POR_UF[uf] ?? 0) - (avaliadas[`${c.produto}-${uf}`] ?? 0))]));
}

function proximoComEmpresas(c: ConfigGarimpo): string | null {
  const ordem = [...c.estados].sort();
  const primeiro = proximoEstado(ordem, ultimaUf(c.produto));
  if (!primeiro) return null;
  const i = ordem.indexOf(primeiro);
  const restantes = restantesDe(c);
  return [...ordem.slice(i), ...ordem.slice(0, i)].find((uf) => restantes[uf] > 0) ?? null;
}

const ultimaUf = (produto: Produto) => rodadas.filter((r) => r.produto === produto).sort((a, b) => b.iniciada_em.localeCompare(a.iniciada_em))[0]?.uf ?? null;
const hoje = () => new Date().toDateString();

export async function servidorGarimpoDemo(): Promise<ServidorGarimpo> {
  await espera(200);
  const mes = new Date().toISOString().slice(0, 7);
  const produtos: ServidorGarimpo["produtos"] = {};
  for (const c of configs) {
    const deHoje = rodadas.filter((r) => r.produto === c.produto && new Date(r.iniciada_em).toDateString() === hoje());
    const restantes = c.fonte === "cnpj" ? restantesDe(c) : null;
    produtos[c.produto] = {
      proximo_uf: c.fonte === "cnpj" ? proximoComEmpresas(c) : proximoEstado(c.estados, ultimaUf(c.produto)),
      buscas_hoje: deHoje.reduce((s, r) => s + r.buscas, 0),
      empresas_hoje: deHoje.filter((r) => r.fonte === "cnpj").reduce((s, r) => s + r.encontradas, 0),
      rodando: rodando.has(c.produto),
      restantes,
      base_cobre: c.fonte === "cnpj" ? c.cnaes.every((x) => CNAES_DA_BASE.has(x)) : null,
    };
  }
  return {
    chave_google: false, teto_mes: TETO, hora: 7, buscas_mes: rodadas.filter((r) => r.iniciada_em.startsWith(mes)).reduce((s, r) => s + r.buscas, 0),
    cnpj: structuredClone(base), produtos,
  };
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
  const deHoje = rodadas.filter((r) => r.produto === produto && new Date(r.iniciada_em).toDateString() === hoje());
  if (c.fonte === "cnpj") {
    if (!c.cnaes.length) throw new Error("Escolha pelo menos uma atividade (CNAE).");
    if (!c.cnaes.every((x) => CNAES_DA_BASE.has(x)))
      throw new Error("A base da Receita foi baixada antes deste filtro de atividades e palavras. Atualize a base para garimpar com ele.");
    const limite = c.empresas_por_dia - deHoje.filter((r) => r.fonte === "cnpj").reduce((s, r) => s + r.encontradas, 0);
    if (limite <= 0) throw new Error(`As ${c.empresas_por_dia} empresas de hoje deste produto já foram avaliadas.`);
    const uf = proximoComEmpresas(c);
    if (!uf) throw new Error("Todas as empresas da Receita nos estados escolhidos já foram avaliadas. Inclua estados ou atividades, ou espere a Receita publicar o mês que vem.");
    const encontradas = Math.min(limite, restantesDe(c)[uf]);
    const rodada = rodadaDemo(produto, uf, 0, { fonte: "cnpj", origem: "painel", iniciada_em: new Date().toISOString(), terminada_em: null, buscas: 0, encontradas });
    rodadas = [rodada, ...rodadas];
    rodando.add(produto);
    setTimeout(() => {
      avaliadas[`${produto}-${uf}`] = (avaliadas[`${produto}-${uf}`] ?? 0) + encontradas;
      const novos = Math.round(encontradas * 0.22);
      const fora = Math.round(encontradas * 0.48);
      const semZap = Math.round(encontradas * 0.12);
      rodadas = rodadas.map((r) =>
        r.id === rodada.id
          ? { ...r, terminada_em: new Date().toISOString(), novos, fora_do_perfil: fora, sem_whatsapp: semZap, repetidos: encontradas - novos - fora - semZap, custo_ia_usd: 0.0021 }
          : r,
      );
      rodando.delete(produto);
    }, 6000);
    return { iniciada: true, uf, limite };
  }
  const limite = c.buscas_por_dia - deHoje.reduce((s, r) => s + r.buscas, 0);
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
