/**
 * Configurações da demonstração: os números (a conexão vem de demoConexao, a mesma do menu),
 * opt-outs fictícios e um QR code de mentira.
 */
import { diaDe } from "../lib/formato";
import { CONFIG_PADRAO, type Configuracoes, type NumeroWhatsapp, type Optout, type QrConexao, type Servidor } from "./configuracoes";
import { entradaDemo } from "./demo";
import { estadoDemo, lerQrDemo } from "./demoConexao";

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));
let config: Configuracoes = { ...CONFIG_PADRAO, numero_aviso: "+5511900000000", teto_envios_dia: 40, aviso_fora_do_esperado: false };

const SERVIDOR: Servidor = {
  modo_teste: true,
  numeros_permitidos: ["+5511900000000", "+5511900000001"],
  numero_aviso_servidor: null,
  modelo: "claude-haiku-5-5",
  worker_ativo: true,
};

const numeros = (): NumeroWhatsapp[] => [
  {
    instancia: "prospector-atlas", produto: "programa_atlas", campanhas: ["Marinas do litoral SP e RJ", "Estaleiros de SC"], ativa: true,
    estado: estadoDemo("prospector-atlas"), numero: "+5511900000010", perfil: "Marcos | Programa Atlas", erro: null,
  },
  {
    instancia: "prospector-axos", produto: "axos_relatorios", campanhas: ["Inspetores de END"], ativa: true,
    estado: estadoDemo("prospector-axos"), numero: "+5511900000020", perfil: "Marcos | Axos Relatórios", erro: null,
  },
];

export async function configuracoesDemo(): Promise<Configuracoes> {
  await espera(200);
  return { ...config };
}

export async function servidorDemo(): Promise<Servidor> {
  await espera(250);
  return structuredClone(SERVIDOR);
}

export async function numerosDemo(): Promise<NumeroWhatsapp[]> {
  await espera(500);
  return numeros();
}

export async function editarConfiguracoesDemo(campos: Record<string, unknown>): Promise<Configuracoes> {
  await espera(300);
  if ("alerta_gasto_reais" in campos && campos.alerta_gasto_reais !== config.alerta_gasto_reais) config.alerta_gasto_avisado_em = null;
  if ("alerta_gasto_reais" in campos && campos.alerta_gasto_reais === null) campos = { ...campos, alerta_cotacao: null };
  config = { ...config, ...(campos as Partial<Configuracoes>), atualizado_em: new Date().toISOString() };
  return { ...config };
}

export async function estadoNumeroDemo(instancia: string): Promise<{ estado: string }> {
  await espera(200);
  return { estado: numeros().find((n) => n.instancia === instancia)?.estado ?? "erro" };
}

/** Um quadriculado que lembra um QR code, só para a demonstração (não conecta nada). */
function qrDeMentira(): string {
  const n = 25;
  let semente = 7;
  const aleatorio = () => ((semente = (semente * 9301 + 49297) % 233280) / 233280);
  const cantos = (x: number, y: number) => [[0, 0], [n - 7, 0], [0, n - 7]].some(([a, b]) => x >= a && x < a + 7 && y >= b && y < b + 7);
  let quadrados = "";
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const borda = (cx: number, cy: number) => x === cx || x === cx + 6 || y === cy || y === cy + 6;
      const miolo = (cx: number, cy: number) => x >= cx + 2 && x <= cx + 4 && y >= cy + 2 && y <= cy + 4;
      const canto = cantos(x, y);
      const cheio = canto
        ? [[0, 0], [n - 7, 0], [0, n - 7]].some(([a, b]) => x >= a && x < a + 7 && y >= b && y < b + 7 && (borda(a, b) || miolo(a, b)))
        : aleatorio() > 0.55;
      if (cheio) quadrados += `<rect x="${x}" y="${y}" width="1" height="1"/>`;
    }
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 ${n + 4} ${n + 4}" shape-rendering="crispEdges"><rect x="-2" y="-2" width="${n + 4}" height="${n + 4}" fill="#fff"/><g fill="#000">${quadrados}</g></svg>`;
  return `data:image/svg+xml;base64,${btoa(svg)}`;
}

export async function conectarDemo(instancia: string): Promise<QrConexao> {
  await espera(600);
  if (numeros().find((n) => n.instancia === instancia)?.estado === "open") throw new Error("Este número já está conectado.");
  lerQrDemo(instancia); // na demonstração, "lê" o QR depois de alguns segundos
  return { qr: qrDeMentira(), codigo: "DEMO-1234", validade_seg: 40 };
}

const MOTIVOS = ["palavra-chave", "disse que não tem interesse", "palavra-chave", "pediu para não receber mais mensagens", "registrado pelo Marcos no painel"];

export async function optoutDemo(): Promise<Optout[]> {
  await espera(250);
  const agora = Date.now();
  return Array.from({ length: 14 }, (_, i) => ({
    telefone: `+55${["11", "12", "13", "21", "47", "48"][i % 6]}9${String(70000000 + i * 1373).padStart(8, "0")}`,
    motivo: MOTIVOS[i % MOTIVOS.length],
    criado_em: new Date(agora - (i * 31 + 5) * 3_600_000).toISOString(),
  }));
}

export async function custoMesDemo(agora = new Date()): Promise<number> {
  const mes = diaDe(agora).slice(0, 7);
  return entradaDemo(agora).usos.filter((u) => diaDe(u.criado_em).startsWith(mes)).reduce((s, u) => s + u.custo_usd, 0);
}
