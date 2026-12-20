/** Campanhas fictícias da demonstração (VITE_MODO_DEMO=1), usadas por Leads e por Campanhas. */
import type { CampanhaCompleta } from "./campanhas";

const ROTEIRO_ATLAS = `Produto: Programa Atlas. Cofre de conformidade digital para iates: cada barco tem um dossiê de manutenção, vistorias e documentos.
Posicionamento: governança operacional e rastreabilidade do histórico das embarcações.
Público: marinas e clubes náuticos que recebem barcos acima de 45 pés.
Dores de entrada: o armador perde valor na revenda sem histórico confiável; a seguradora exige vistoria; a marina perde a memória dos barcos a cada troca de equipe.
Perguntas de qualificação, uma por vez:
1. A marina recebe barcos acima de 45 pés?
2. Quantos, aproximadamente?
3. Quem decide sobre ferramentas como essa (gerente, dono)?
4. Como guardam o histórico de manutenção hoje?
Fora do perfil: marina só com barcos pequenos.
Preço e condições: não fale valores. Diga que o Marcos explica as condições na conversa de 15 minutos.`;

const ROTEIRO_AXOS = `Produto: Axos Relatórios. App de laudos técnicos que funciona sem internet, com croqui, revisão de nível 2 e 3, Data Book e QR Code.
Público: empresas e inspetores de ensaios não destrutivos (END).
Dores de entrada: laudo no Word ou no papel, retrabalho, foto perdida, cliente desconfiando de laudo sem verificação.
Perguntas de qualificação, uma por vez:
1. Que tipo de inspeção vocês fazem?
2. Quantos laudos por mês, mais ou menos?
3. Trabalha sozinho ou com equipe?
4. Qual ferramenta usa hoje?
Preço e condições: não fale valores. Diga que o Marcos mostra os planos na demonstração.`;

const BASE = {
  nome_atendente: "assistente do Marcos",
  janela_inicio: "09:00:00",
  janela_fim: "18:00:00",
  pausa_almoco_inicio: "12:00:00",
  pausa_almoco_fim: "14:00:00",
  intervalo_min_seg: 180,
  intervalo_max_seg: 480,
  followup_dias: [2, 5],
  dias_semana: [1, 2, 3, 4, 5],
  criado_em: "2026-12-01T12:00:00Z",
};

let campanhas: CampanhaCompleta[] | null = null;

function montar(): CampanhaCompleta[] {
  const hoje = new Date();
  const ha = (dias: number) => new Date(hoje.getTime() - dias * 86_400_000).toISOString().slice(0, 10);
  return [
    {
      ...BASE, id: "demo-atlas", nome: "Marinas do litoral SP e RJ", produto: "programa_atlas",
      site_url: "https://yachtsatlas.online", objetivo: "agendar uma call de 15 minutos com o Marcos", roteiro: ROTEIRO_ATLAS,
      limite_diario: 50, aquecimento: true, aquecimento_desde: ha(9), ativa: true, instancia_evolution: "prospector-atlas",
    },
    {
      ...BASE, id: "demo-atlas-sc", nome: "Estaleiros de SC", produto: "programa_atlas", site_url: "https://yachtsatlas.online",
      objetivo: "agendar uma call de 15 minutos com o Marcos", roteiro: "", limite_diario: 50, aquecimento: true,
      aquecimento_desde: ha(2), ativa: false, instancia_evolution: "prospector-atlas", followup_dias: [3],
    },
    {
      ...BASE, id: "demo-axos", nome: "Inspetores de END", produto: "axos_relatorios", site_url: "https://axosrelatorios.com",
      objetivo: "marcar um teste do app ou uma demonstração de 15 minutos", roteiro: ROTEIRO_AXOS, limite_diario: 15,
      aquecimento: false, aquecimento_desde: ha(30), ativa: true, instancia_evolution: "prospector-axos",
    },
  ];
}

/** A lista viva da demonstração (as edições mudam esta memória). */
export function campanhasDaDemo(): CampanhaCompleta[] {
  campanhas ??= montar();
  return campanhas;
}
