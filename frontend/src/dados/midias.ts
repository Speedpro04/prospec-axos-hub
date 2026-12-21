/**
 * Mídias da campanha (aba Mídias): imagem, vídeo, áudio e PDF que a IA pode enviar na conversa.
 *
 * Decisão de 21/12/2026: só a IA envia, depois que o lead responde, quando o "quando usar" indica.
 * A primeira mensagem continua só com texto. O painel confere o básico antes de enviar; o backend
 * confere de novo pelo conteúdo do arquivo (um .txt renomeado para .pdf não passa).
 */

export type TipoMidia = "imagem" | "video" | "audio" | "documento";

export interface Midia {
  id: string;
  campanha_id: string;
  tipo: TipoMidia;
  nome: string;
  quando_usar: string;
  caminho: string;
  mime: string;
  tamanho_bytes: number;
  criado_em: string;
}

export const MB = 1024 * 1024;
export const LIMITE_BYTES: Record<TipoMidia, number> = { imagem: 5 * MB, video: 16 * MB, audio: 16 * MB, documento: 16 * MB };
export const MAX_POR_CAMPANHA = 10;
export const MAX_NOME = 120;
export const QUANDO_USAR = { min: 5, max: 300 };

export const ROTULO_TIPO: Record<TipoMidia, string> = { imagem: "Imagem", video: "Vídeo", audio: "Áudio", documento: "PDF" };

const POR_EXTENSAO: Record<string, TipoMidia> = {
  jpg: "imagem",
  jpeg: "imagem",
  png: "imagem",
  mp4: "video",
  mp3: "audio",
  ogg: "audio",
  opus: "audio",
  m4a: "audio",
  aac: "audio",
  pdf: "documento",
};

/** Para o seletor de arquivos do navegador. */
export const ACEITA = Object.keys(POR_EXTENSAO)
  .map((e) => `.${e}`)
  .join(",");

export const TEXTO_ACEITOS = "Imagem JPG ou PNG até 5 MB. Vídeo MP4, áudio (MP3, OGG ou M4A) ou PDF até 16 MB.";

const extensao = (nome: string) => (nome.includes(".") ? nome.split(".").pop()!.toLowerCase() : "");

/** Tipo pelo nome do arquivo (o backend confirma pelo conteúdo). */
export function tipoDoArquivo(nome: string): TipoMidia | null {
  return POR_EXTENSAO[extensao(nome)] ?? null;
}

export function nomeSemExtensao(nome: string): string {
  const limpo = nome.replace(/\.[A-Za-z0-9]{1,5}$/, "").trim();
  return (limpo || nome).slice(0, MAX_NOME);
}

/** Mensagem de erro do arquivo escolhido, ou null se pode seguir. */
export function conferirArquivo(arquivo: { name: string; size: number }, jaTem: number): string | null {
  if (jaTem >= MAX_POR_CAMPANHA) return `A campanha já tem ${MAX_POR_CAMPANHA} arquivos. Tire um antes de enviar outro.`;
  const ext = extensao(arquivo.name);
  if (ext === "mov") return "Vídeo .mov não abre em todo celular. Converta para MP4 e envie de novo.";
  const tipo = tipoDoArquivo(arquivo.name);
  if (!tipo) return `Este arquivo não é aceito. ${TEXTO_ACEITOS}`;
  if (arquivo.size === 0) return "O arquivo está vazio.";
  if (arquivo.size > LIMITE_BYTES[tipo]) {
    return `O arquivo tem ${formatarTamanho(arquivo.size)} e passa do limite de ${LIMITE_BYTES[tipo] / MB} MB para ${ROTULO_TIPO[tipo].toLowerCase()}.`;
  }
  return null;
}

export interface ErrosMidia {
  nome?: string;
  quando_usar?: string;
}

export function validarMidia(nome: string, quandoUsar: string): ErrosMidia {
  const erros: ErrosMidia = {};
  const n = nome.trim();
  if (!n) erros.nome = "Dê um nome ao arquivo.";
  else if (n.length > MAX_NOME) erros.nome = `Até ${MAX_NOME} caracteres.`;
  const q = quandoUsar.trim().replace(/\s+/g, " ");
  if (q.length < QUANDO_USAR.min) erros.quando_usar = "Diga em que momento a IA deve enviar o arquivo.";
  else if (q.length > QUANDO_USAR.max) erros.quando_usar = `Até ${QUANDO_USAR.max} caracteres.`;
  return erros;
}

export function formatarTamanho(bytes: number): string {
  if (bytes < 1024) return `${bytes} bytes`;
  if (bytes < MB) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / MB).toFixed(1).replace(".", ",")} MB`;
}

/** Sugestões de "quando usar", para o Marcos não começar do zero. */
export const SUGESTOES_QUANDO: Record<TipoMidia, string> = {
  imagem: "Quando a pessoa quiser ver como fica o sistema na tela.",
  video: "Quando a pessoa perguntar como funciona e quiser ver o sistema em uso.",
  audio: "Quando a pessoa preferir ouvir uma explicação rápida em vez de ler.",
  documento: "Quando a pessoa pedir material, apresentação ou mais detalhes por escrito.",
};
