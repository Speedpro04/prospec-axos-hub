/**
 * Conversas já vistas pelo Marcos neste navegador (ponto de "não lida" na lista).
 * Fica no localStorage: é só um lembrete visual, não precisa ir para o banco.
 */
const CHAVE = "prospector:vistas";

function ler(): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(CHAVE) ?? "{}") as Record<string, string>;
  } catch {
    return {};
  }
}

export function marcarVista(conversaId: string, quando: string | null) {
  if (!quando) return;
  const vistas = ler();
  if (vistas[conversaId] && vistas[conversaId] >= quando) return;
  vistas[conversaId] = quando;
  try {
    localStorage.setItem(CHAVE, JSON.stringify(vistas));
  } catch {
    // sem espaço ou modo privado: só perde o lembrete
  }
}

/** Chegou mensagem do lead depois da última vez que a conversa foi aberta. */
export function naoLida(conversaId: string, ultimaEntrada: string | null): boolean {
  if (!ultimaEntrada) return false;
  const vista = ler()[conversaId];
  return !vista || Date.parse(ultimaEntrada) > Date.parse(vista);
}
