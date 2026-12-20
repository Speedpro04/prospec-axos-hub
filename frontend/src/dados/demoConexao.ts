/**
 * Conexão dos números na demonstração, a mesma para o menu, Verificações e Configurações.
 * O número do Axos começa caído para dar para ver o Reconectar; o QR de mentira "conecta" depois de alguns segundos.
 */
const CAIDOS = new Set(["prospector-axos"]);
const conectaEm: Record<string, number> = {};

export function estadoDemo(instancia: string): "open" | "close" {
  if (!CAIDOS.has(instancia)) return "open";
  const em = conectaEm[instancia];
  return em !== undefined && Date.now() >= em ? "open" : "close";
}

/** Faz de conta que o QR foi lido daqui a alguns segundos. */
export function lerQrDemo(instancia: string, emMs = 8000) {
  conectaEm[instancia] = Date.now() + emMs;
}
