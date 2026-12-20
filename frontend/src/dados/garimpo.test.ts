import { describe, expect, it } from "vitest";
import {
  ESTADOS,
  LITORAL,
  diasDeTeto,
  formDe,
  mudancasGarimpo,
  origemLegivel,
  proximoEstado,
  situacaoRodada,
  termosDe,
  textoDescartes,
  validarGarimpo,
  type ConfigGarimpo,
  type RodadaGarimpo,
} from "./garimpo";

const atlas: ConfigGarimpo = {
  produto: "programa_atlas",
  ativo: false,
  campanha_id: null,
  estados: ["SP", "RJ"],
  termos: ["marina", "iate clube"],
  buscas_por_dia: 10,
  atualizado_em: null,
};

const rodada = (campos: Partial<RodadaGarimpo> = {}): RodadaGarimpo => ({
  id: "r1", produto: "programa_atlas", uf: "SP", fonte: "google_maps", origem: "agenda", iniciada_em: "2026-12-21T10:00:00Z",
  terminada_em: "2026-12-21T10:02:00Z", buscas: 10, encontradas: 100, novos: 20, repetidos: 0, sem_telefone: 0, sem_whatsapp: 0,
  optout: 0, fora_do_perfil: 0, custo_ia_usd: 0.004, erro: null, ...campos,
});

describe("formulário do garimpo", () => {
  it("vai e volta sem mudança, com os estados em ordem", () => {
    const f = formDe(atlas);
    expect(f.estados).toEqual(["RJ", "SP"]);
    expect(f.termos).toBe("marina\niate clube");
    expect(mudancasGarimpo(atlas, f)).toEqual({});
  });

  it("manda só o que mudou", () => {
    const f = formDe(atlas);
    expect(mudancasGarimpo(atlas, { ...f, ativo: true, campanha_id: "c1", buscas: 15 })).toEqual({ ativo: true, campanha_id: "c1", buscas_por_dia: 15 });
    expect(mudancasGarimpo(atlas, { ...f, estados: ["SC", "RJ"] })).toEqual({ estados: ["RJ", "SC"] });
    expect(mudancasGarimpo(atlas, { ...f, termos: "marina\n  iate   clube \n" })).toEqual({});
    expect(mudancasGarimpo(atlas, { ...f, termos: "marina, garagem náutica" })).toEqual({ termos: ["marina", "garagem náutica"] });
  });

  it("separa termos por linha ou vírgula, sem repetir", () => {
    expect(termosDe(" marina\nMarina\n\nclube   náutico, iate clube;")).toEqual(["marina", "clube náutico", "iate clube"]);
  });

  it("avisa o que falta para ligar e os limites", () => {
    const f = formDe(atlas);
    expect(validarGarimpo(f)).toEqual({});
    expect(Object.keys(validarGarimpo({ ...f, ativo: true, estados: [], termos: "" }))).toEqual(["campanha", "estados", "termos"]);
    expect(validarGarimpo({ ...f, buscas: 0 }).buscas).toBeTruthy();
    expect(validarGarimpo({ ...f, buscas: 61 }).buscas).toBeTruthy();
    expect(validarGarimpo({ ...f, termos: Array.from({ length: 11 }, (_, i) => `termo ${i}`).join("\n") }).termos).toMatch("No máximo 10");
    expect(validarGarimpo({ ...f, termos: "x" }).termos).toMatch("de 2 a 60");
  });
});

describe("rodízio e teto", () => {
  it("segue a ordem dos estados e volta ao começo", () => {
    expect(proximoEstado(["SP", "RJ", "SC"], null)).toBe("RJ");
    expect(proximoEstado(["SP", "RJ", "SC"], "RJ")).toBe("SC");
    expect(proximoEstado(["SP", "RJ", "SC"], "SP")).toBe("RJ");
    expect(proximoEstado(["RJ", "SC"], "BA")).toBe("RJ");
    expect(proximoEstado([], "RJ")).toBeNull();
  });

  it("conta quantos dias o teto aguenta só com os produtos ligados", () => {
    const axos: ConfigGarimpo = { ...atlas, produto: "axos_relatorios", ativo: true, buscas_por_dia: 20 };
    expect(diasDeTeto([atlas, axos], 900)).toBe(45);
    expect(diasDeTeto([{ ...atlas, ativo: true }, axos], 900)).toBe(30);
    expect(diasDeTeto([atlas], 900)).toBeNull();
  });

  it("tem os 27 estados e o litoral dentro deles", () => {
    expect(ESTADOS).toHaveLength(27);
    expect(LITORAL.every((uf) => ESTADOS.some((e) => e.uf === uf))).toBe(true);
  });
});

describe("histórico", () => {
  it("descreve o que ficou de fora", () => {
    expect(textoDescartes(rodada({ fora_do_perfil: 12, sem_whatsapp: 1, repetidos: 3 }))).toBe("12 fora do perfil, 1 sem WhatsApp, 3 já vistas");
    expect(textoDescartes(rodada({ optout: 1 }))).toBe("1 pediu para sair");
    expect(textoDescartes(rodada())).toBe("Nenhuma");
  });

  it("mostra a situação da rodada", () => {
    expect(situacaoRodada(rodada()).rotulo).toBe("Terminada");
    expect(situacaoRodada(rodada({ terminada_em: null })).rotulo).toBe("Rodando");
    expect(situacaoRodada(rodada({ buscas: 0, erro: "O Google recusou a chave." })).rotulo).toBe("Falhou");
    expect(situacaoRodada(rodada({ erro: "Não deu para conferir o WhatsApp." })).rotulo).toBe("Com aviso");
  });

  it("dá nome à origem do lead", () => {
    expect(origemLegivel("csv")).toBe("planilha");
    expect(origemLegivel("garimpo_maps")).toBe("garimpo (Google Maps)");
    expect(origemLegivel("manual")).toBe("manual");
  });
});
