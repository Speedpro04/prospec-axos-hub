import { describe, expect, it } from "vitest";
import {
  diaDoTeto,
  formularioDe,
  formularioVazio,
  limiteDoDia,
  mudancas,
  numerosDe,
  paraGravar,
  textoAcao,
  textoJanela,
  validar,
  type CampanhaCompleta,
} from "./campanhas";

const campanha: CampanhaCompleta = {
  id: "c1", nome: "Marinas", produto: "programa_atlas", nome_atendente: "assistente do Marcos", site_url: null,
  objetivo: "call de 15 min", roteiro: "Produto: Atlas", limite_diario: 40, janela_inicio: "09:00:00", janela_fim: "18:00:00",
  pausa_almoco_inicio: "12:00:00", pausa_almoco_fim: "14:00:00", intervalo_min_seg: 180, intervalo_max_seg: 480,
  followup_dias: [2, 5], dias_semana: [1, 2, 3, 4, 5], aquecimento: true, aquecimento_desde: "2026-12-01", ativa: false,
  instancia_evolution: "prospector-atlas", criado_em: "2026-12-01T12:00:00Z",
};

describe("aquecimento", () => {
  it("bate com o backend: 15, sobe 10 por semana até o teto", () => {
    expect(["2026-12-01", "2026-12-07", "2026-12-08", "2026-12-15", "2026-12-22"].map((d) => limiteDoDia(campanha, d))).toEqual([15, 15, 25, 35, 40]);
    expect(diaDoTeto(campanha)).toBe("2026-12-22");
    expect(limiteDoDia({ ...campanha, aquecimento: false }, "2026-12-01")).toBe(40);
    expect(diaDoTeto({ ...campanha, aquecimento: false })).toBeNull();
  });
});

describe("textos", () => {
  it("descreve a janela como o Marcos fala", () => {
    expect(textoJanela(campanha)).toBe("seg a sex, 9h–12h e 14h–18h");
    expect(textoJanela({ ...campanha, pausa_almoco_inicio: null, dias_semana: [6, 7], janela_inicio: "08:30" })).toBe("sáb, dom, 8h30–18h");
    expect(textoJanela({ ...campanha, dias_semana: [1, 2, 3, 4, 5, 6, 7] })).toContain("todos os dias");
  });

  it("acao do simulador no condicional", () => {
    expect(textoAcao({ ferramenta: "transferir_para_humano", entrada: { motivo: "pediu preço" } })).toBe("Passaria para você: pediu preço");
    expect(textoAcao({ ferramenta: "registrar_duvida", entrada: { pergunta: "Integra com o SAP?" } })).toBe("Avisaria você da dúvida: Integra com o SAP?");
    expect(textoAcao({ ferramenta: "registrar_qualificacao", entrada: { score: 70 } })).toBe("Registraria a qualificação · score 70");
  });
});

describe("formulário", () => {
  it("vai e volta do banco, com intervalo em minutos", () => {
    const f = formularioDe(campanha);
    expect(f.intervalo_min_min).toBe(3);
    expect(f.janela_inicio).toBe("09:00");
    expect(paraGravar(f)).toMatchObject({ intervalo_min_seg: 180, followup_dias: [2, 5], pausa_almoco_inicio: "12:00" });
    expect(mudancas(f, f)).toEqual({});
    expect(mudancas(f, { ...f, com_pausa: false, intervalo_max_min: 10 })).toEqual({
      pausa_almoco_inicio: null, pausa_almoco_fim: null, intervalo_max_seg: 600,
    });
    expect(paraGravar({ ...f, com_followup: false }).followup_dias).toEqual([]);
    expect(paraGravar({ ...f, followup_2: null }).followup_dias).toEqual([2]);
  });

  it("avisa antes do backend", () => {
    const f = { ...formularioVazio("programa_atlas"), nome: "Teste", objetivo: "call", instancia_evolution: "atlas" };
    expect(validar(f)).toEqual({});
    expect(Object.keys(validar({ ...f, janela_fim: "08:00", pausa_almoco_inicio: "15:00", dias_semana: [] }))).toEqual([
      "janela_fim", "pausa_almoco_fim", "dias_semana",
    ]);
    expect(validar({ ...f, instancia_evolution: "com espaço" }).instancia_evolution).toBeDefined();
    expect(validar({ ...f, followup_2: 1 }).followup_2).toBeDefined();
  });
});

describe("números do cartão", () => {
  it("conta fila, abordados, respostas e envios de hoje", () => {
    const dia = (d: string) => d.slice(0, 10);
    const n = numerosDe(
      [
        { campanha_id: "c1", status: "na_fila", abordado_em: null },
        { campanha_id: "c1", status: "novo", abordado_em: null },
        { campanha_id: "c1", status: "abordado", abordado_em: "2026-12-20T13:00:00Z" },
        { campanha_id: "c1", status: "respondeu", abordado_em: "2026-12-19T13:00:00Z" },
        { campanha_id: "c2", status: "respondeu", abordado_em: "2026-12-20T13:00:00Z" },
      ],
      "c1",
      "2026-12-20",
      dia,
    );
    expect(n).toEqual({ enviadosHoje: 1, naFila: 1, novos: 1, abordados: 2, responderam: 1 });
  });
});
