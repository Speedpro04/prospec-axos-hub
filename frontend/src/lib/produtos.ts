export type Produto = "programa_atlas" | "axos_relatorios";

export interface InfoProduto {
  id: Produto;
  slug: string; // usado na URL (?produto=programa-atlas)
  nome: string;
  perfil: string; // nome do perfil no WhatsApp
}

export const PRODUTOS: readonly InfoProduto[] = [
  { id: "programa_atlas", slug: "programa-atlas", nome: "Programa Atlas", perfil: "Marcos | Programa Atlas" },
  { id: "axos_relatorios", slug: "axos-relatorios", nome: "Axos Relatórios", perfil: "Marcos | Axos Relatórios" },
];

export function produtoPorSlug(slug: string | null): InfoProduto | undefined {
  return PRODUTOS.find((p) => p.slug === slug);
}

export function infoProduto(id: Produto): InfoProduto {
  return PRODUTOS.find((p) => p.id === id)!;
}
