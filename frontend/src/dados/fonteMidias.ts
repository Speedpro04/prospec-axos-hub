/** Mídias lidas direto do Supabase (RLS: só operadores). Quem grava é o backend. */
import { supabase } from "../lib/supabase";
import type { Midia } from "./midias";

export async function carregarMidiasSupabase(campanhaId: string): Promise<Midia[]> {
  const { data, error } = await supabase
    .from("midias")
    .select("id, campanha_id, tipo, nome, quando_usar, caminho, mime, tamanho_bytes, criado_em")
    .eq("campanha_id", campanhaId)
    .order("criado_em");
  if (error) throw new Error(error.message);
  return data as Midia[];
}

/** Link assinado de 1 hora para a prévia (o bucket é privado). */
export async function linkMidiaSupabase(m: Midia): Promise<string | null> {
  const { data, error } = await supabase.storage.from("midias").createSignedUrl(m.caminho, 3600);
  if (error) throw new Error("Não consegui abrir o arquivo agora. Tente de novo.");
  return data?.signedUrl ?? null;
}
