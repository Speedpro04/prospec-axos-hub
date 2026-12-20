import { describe, expect, it } from "vitest";
import { entradaDemo } from "./demo";
import { calcularMedicoes } from "./medicoes";
import type { Campanha, EntradaMedicoes } from "./tipos";

const AGORA = new Date("2026-12-18T20:00:00Z"); // sexta, 17h em São Paulo

const campanha = (id: string, produto: Campanha["produto"], ativa = true): Campanha => ({
  id, nome: id, produto, ativa, instancia_evolution: id, limite_diario: 15, criado_em: "2026-12-01T12:00:00Z",
});

function entrada(parcial: Partial<EntradaMedicoes>): EntradaMedicoes {
  return { campanhas: [], leads: [], eventos: [], usos: [], humanos: [], ...parcial };
}

describe("calcularMedicoes", () => {
  it("separa os números por produto e soma o total", () => {
    const e = entrada({
      campanhas: [campanha("atlas", "programa_atlas"), campanha("axos", "axos_relatorios")],
      leads: [
        { id: "l1", campanha_id: "atlas", abordado_em: "2026-12-18T13:00:00Z" },
        { id: "l2", campanha_id: "atlas", abordado_em: "2026-12-17T13:00:00Z" },
        { id: "l3", campanha_id: "axos", abordado_em: "2026-12-18T14:00:00Z" },
      ],
      eventos: [
        { lead_id: "l1", campanha_id: "atlas", tipo: "respondeu", criado_em: "2026-12-18T15:00:00Z" },
        { lead_id: "l1", campanha_id: "atlas", tipo: "respondeu", criado_em: "2026-12-18T16:00:00Z" }, // repetido
        { lead_id: "l1", campanha_id: "atlas", tipo: "agendou", criado_em: "2026-12-18T17:00:00Z" },
      ],
      usos: [
        { campanha_id: "atlas", custo_usd: 0.01, criado_em: "2026-12-18T15:00:00Z" },
        { campanha_id: "axos", custo_usd: 0.02, criado_em: "2026-12-18T15:00:00Z" },
      ],
      humanos: [{ id: "c1", campanha_id: "atlas", nome: "Carlos", empresa: null, ultima_mensagem_em: null }],
    });
    const m = calcularMedicoes(e, 14, AGORA);
    const [atlas, axos] = m.produtos;
    expect(atlas.produto).toBe("programa_atlas");
    expect(atlas.funil).toEqual({ enviados: 2, responderam: 1, qualificados: 0, agendadas: 1, optout: 0 });
    expect(atlas.enviosHoje).toBe(1);
    expect(atlas.limiteHoje).toBe(15);
    expect(atlas.precisaDeVoce).toHaveLength(1);
    expect(axos.funil.enviados).toBe(1);
    expect(axos.precisaDeVoce).toHaveLength(0);
    expect(m.total.enviados).toBe(3);
    expect(m.total.custoPeriodo).toBeCloseTo(0.03);
    expect(atlas.dias).toHaveLength(14);
    expect(atlas.dias.at(-1)).toEqual({ dia: "2026-12-18", enviados: 1, respostas: 1 });
  });

  it("usa o dia de São Paulo, não o de UTC", () => {
    // 01:30 UTC do dia 18 ainda é dia 17 em São Paulo
    const e = entrada({
      campanhas: [campanha("atlas", "programa_atlas")],
      leads: [{ id: "l1", campanha_id: "atlas", abordado_em: "2026-12-18T01:30:00Z" }],
    });
    const [atlas] = calcularMedicoes(e, 7, AGORA).produtos;
    expect(atlas.enviosHoje).toBe(0);
    expect(atlas.dias.find((d) => d.dia === "2026-12-17")?.enviados).toBe(1);
  });

  it("deixa fora do período o que é mais antigo, mas conta no custo do mês", () => {
    const e = entrada({
      campanhas: [campanha("atlas", "programa_atlas")],
      leads: [{ id: "l1", campanha_id: "atlas", abordado_em: "2026-12-02T13:00:00Z" }],
      usos: [{ campanha_id: "atlas", custo_usd: 0.05, criado_em: "2026-12-02T13:00:00Z" }],
    });
    const [atlas] = calcularMedicoes(e, 7, AGORA).produtos;
    expect(atlas.funil.enviados).toBe(0);
    expect(atlas.custoPeriodo).toBe(0);
    expect(atlas.custoMes).toBeCloseTo(0.05);
  });

  it("escolhe a campanha ativa; sem ativa, a mais recente; sem campanha, nada", () => {
    const pausada = { ...campanha("antiga", "programa_atlas", false), criado_em: "2026-11-01T00:00:00Z" };
    const recente = { ...campanha("recente", "programa_atlas", false), criado_em: "2026-12-10T00:00:00Z" };
    let m = calcularMedicoes(entrada({ campanhas: [pausada, recente] }), 14, AGORA);
    expect(m.produtos[0].campanha?.id).toBe("recente");
    m = calcularMedicoes(entrada({ campanhas: [pausada, campanha("ativa", "programa_atlas")] }), 14, AGORA);
    expect(m.produtos[0].campanha?.id).toBe("ativa");
    expect(m.produtos[1].campanha).toBeNull();
    expect(m.produtos[1].limiteHoje).toBeNull();
  });

  it("a demonstração bate com os números do protótipo", () => {
    const [atlas, axos] = calcularMedicoes(entradaDemo(AGORA), 14, AGORA).produtos;
    expect(atlas.funil).toEqual({ enviados: 120, responderam: 22, qualificados: 9, agendadas: 4, optout: 3 });
    expect(axos.funil).toEqual({ enviados: 64, responderam: 9, qualificados: 3, agendadas: 1, optout: 1 });
    expect(atlas.custoMes).toBeCloseTo(0.29);
    expect(atlas.dias.reduce((s, d) => s + d.enviados, 0)).toBe(120);
  });
});
