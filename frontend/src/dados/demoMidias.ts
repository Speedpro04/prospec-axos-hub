/**
 * Mídias da demonstração: ficam na memória da aba. O arquivo que você escolhe abre na prévia
 * (link local do navegador); o exemplo que já vem na lista não tem arquivo de verdade.
 */
import { conferirArquivo, nomeSemExtensao, tipoDoArquivo, validarMidia, type Midia } from "./midias";

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));
const MIME: Record<string, string> = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  mp4: "video/mp4",
  mp3: "audio/mpeg",
  ogg: "audio/ogg",
  opus: "audio/ogg",
  m4a: "audio/mp4",
  aac: "audio/aac",
  pdf: "application/pdf",
};

let sequencia = 0;
const porCampanha = new Map<string, Midia[]>();
const links = new Map<string, string>();

function exemplo(campanhaId: string): Midia[] {
  if (campanhaId !== "demo-atlas") return [];
  return [
    {
      id: "demo-midia-1",
      campanha_id: campanhaId,
      tipo: "documento",
      nome: "Apresentação do Programa Atlas",
      quando_usar: "Quando a marina pedir material ou quiser entender melhor antes da conversa com o Marcos.",
      caminho: `${campanhaId}/demo-midia-1.pdf`,
      mime: "application/pdf",
      tamanho_bytes: 1_240_000,
      criado_em: "2026-12-20T13:00:00.000Z",
    },
  ];
}

function lista(campanhaId: string): Midia[] {
  if (!porCampanha.has(campanhaId)) porCampanha.set(campanhaId, exemplo(campanhaId));
  return porCampanha.get(campanhaId)!;
}

export async function midiasDemo(campanhaId: string): Promise<Midia[]> {
  await espera(200);
  return structuredClone(lista(campanhaId));
}

/** Para o simulador da demonstração saber o que pode "enviar". */
export const midiasDaCampanhaDemo = (campanhaId: string): Midia[] => lista(campanhaId);

export async function linkMidiaDemo(m: Midia): Promise<string | null> {
  return links.get(m.id) ?? null;
}

export async function enviarMidiaDemo(campanhaId: string, arquivo: File, nome: string, quandoUsar: string): Promise<Midia> {
  await espera(600);
  const atual = lista(campanhaId);
  const erro = conferirArquivo(arquivo, atual.length);
  if (erro) throw new Error(erro);
  const erros = validarMidia(nome, quandoUsar);
  if (erros.nome || erros.quando_usar) throw new Error(erros.nome ?? erros.quando_usar);
  const ext = arquivo.name.split(".").pop()!.toLowerCase();
  const m: Midia = {
    id: `demo-midia-nova-${++sequencia}`,
    campanha_id: campanhaId,
    tipo: tipoDoArquivo(arquivo.name)!,
    nome: nomeSemExtensao(nome.trim()),
    quando_usar: quandoUsar.trim().replace(/\s+/g, " "),
    caminho: `${campanhaId}/nova-${sequencia}.${ext === "jpeg" ? "jpg" : ext}`,
    mime: MIME[ext] ?? "application/octet-stream",
    tamanho_bytes: arquivo.size,
    criado_em: new Date().toISOString(),
  };
  links.set(m.id, URL.createObjectURL(arquivo));
  atual.push(m);
  return structuredClone(m);
}

export async function editarMidiaDemo(id: string, campos: { nome?: string; quando_usar?: string }): Promise<Midia> {
  await espera(300);
  for (const ms of porCampanha.values()) {
    const m = ms.find((x) => x.id === id);
    if (!m) continue;
    const nome = campos.nome ?? m.nome;
    const quando = campos.quando_usar ?? m.quando_usar;
    const erros = validarMidia(nome, quando);
    if (erros.nome || erros.quando_usar) throw new Error(erros.nome ?? erros.quando_usar);
    m.nome = nomeSemExtensao(nome.trim());
    m.quando_usar = quando.trim().replace(/\s+/g, " ");
    return structuredClone(m);
  }
  throw new Error("Arquivo não encontrado.");
}

export async function apagarMidiaDemo(id: string): Promise<void> {
  await espera(300);
  for (const [campanha, ms] of porCampanha) {
    porCampanha.set(campanha, ms.filter((x) => x.id !== id));
  }
  const link = links.get(id);
  if (link) URL.revokeObjectURL(link);
  links.delete(id);
}
