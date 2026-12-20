import type { Produto } from "../lib/produtos";

export type EstadoItem = "ok" | "atencao" | "falha" | "info";

export interface ItemVerificacao {
  id: string;
  titulo: string;
  estado: EstadoItem;
  detalhe: string;
  acao?: { rotulo: string; destino: string };
}

export interface NumeroVerificado {
  produto: Produto;
  nome: string;
  instancia: string | null;
  campanha: { id: string; nome: string } | null;
  itens: ItemVerificacao[];
}

export interface Verificacoes {
  gerado_em: string;
  sistema: ItemVerificacao[];
  numeros: NumeroVerificado[];
}

export interface Resumo {
  total: number;
  emOrdem: number; // em ordem ou só informação
  atencao: number;
  falhas: number;
}

export function resumir(itens: ItemVerificacao[]): Resumo {
  const atencao = itens.filter((i) => i.estado === "atencao").length;
  const falhas = itens.filter((i) => i.estado === "falha").length;
  return { total: itens.length, emOrdem: itens.length - atencao - falhas, atencao, falhas };
}

export function textoResumo(r: Resumo): string {
  if (r.falhas) return r.falhas === 1 ? "1 com falha" : `${r.falhas} com falha`;
  if (r.atencao) return r.atencao === 1 ? "1 pede atenção" : `${r.atencao} pedem atenção`;
  return `${r.emOrdem} de ${r.total} em ordem`;
}

/** Estado da conexão do número, para o rodapé do menu e as etiquetas. */
export function conexaoDo(v: Verificacoes | null, produto: Produto): EstadoItem | null {
  const item = v?.numeros.find((n) => n.produto === produto)?.itens.find((i) => i.id === "conexao");
  return item?.estado ?? null;
}
