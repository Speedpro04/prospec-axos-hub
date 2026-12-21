import { describe, expect, it } from "vitest";
import {
  ESTADOS,
  LITORAL,
  diasDeTeto,
  formDe,
  formatarCnae,
  mesLegivel,
  mudancasGarimpo,
  origemLegivel,
  palavrasDe,
  procurarAtividades,
  proximoEstado,
  situacaoRodada,
  termosDe,
  textoDescartes,
  textoEtapa,
  validarGarimpo,
  type ConfigGarimpo,
  type RodadaGarimpo,
} from "./garimpo";

const atlas: ConfigGarimpo = {
  produto: "programa_atlas",
  ativo: false,
  campanha_id: null,
  estados: ["SP", "RJ"],
  fonte: "google_maps",
  termos: ["marina", "iate clube"],
  buscas_por_dia: 10,
  cnaes: ["9312300"],
  cnae_secundaria: false,
  palavras: ["marina", "náutic"],
  empresas_por_dia: 100,
  atualizado_em: null,
};

const axosReceita: ConfigGarimpo = { ...atlas, produto: "axos_relatorios", fonte: "cnpj", cnaes: ["7120100"], palavras: [], termos: [] };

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

  it("o teto do Google não conta quem garimpa pela Receita", () => {
    expect(diasDeTeto([{ ...axosReceita, ativo: true }, { ...atlas, ativo: true }], 900)).toBe(90);
    expect(diasDeTeto([{ ...axosReceita, ativo: true }], 900)).toBeNull();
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
    expect(situacaoRodada(rodada({ buscas: 0, encontradas: 0, erro: "O Google recusou a chave." })).rotulo).toBe("Falhou");
    // pela Receita não há buscas: com empresas avaliadas, o erro é só um aviso
    expect(situacaoRodada(rodada({ fonte: "cnpj", buscas: 0, encontradas: 50, erro: "A IA não avaliou 3 empresas." })).rotulo).toBe("Com aviso");
    expect(situacaoRodada(rodada({ erro: "Não deu para conferir o WhatsApp." })).rotulo).toBe("Com aviso");
  });

  it("dá nome à origem do lead", () => {
    expect(origemLegivel("csv")).toBe("planilha");
    expect(origemLegivel("garimpo_maps")).toBe("garimpo (Google Maps)");
    expect(origemLegivel("garimpo_cnpj")).toBe("garimpo (Receita Federal)");
    expect(origemLegivel("manual")).toBe("manual");
  });
});

describe("garimpo pela Receita", () => {
  it("manda só os campos da fonte escolhida", () => {
    const f = formDe(axosReceita);
    expect(mudancasGarimpo(axosReceita, f)).toEqual({});
    expect(mudancasGarimpo(axosReceita, { ...f, cnaes: ["7120100", "3311200"], secundaria: true, palavras: "inspeção\nsolda", empresas: 50 })).toEqual({
      cnaes: ["7120100", "3311200"],
      cnae_secundaria: true,
      palavras: ["inspeção", "solda"],
      empresas_por_dia: 50,
    });
    // trocar para o Google não manda os campos da Receita
    expect(mudancasGarimpo(axosReceita, { ...f, fonte: "google_maps", cnaes: [], termos: "inspeção de solda" })).toEqual({
      fonte: "google_maps",
      termos: ["inspeção de solda"],
    });
  });

  it("valida atividades, palavras e empresas por dia, e não cobra termos", () => {
    const f = formDe(axosReceita);
    expect(validarGarimpo({ ...f, ativo: true, campanha_id: "c1", estados: ["SP"] })).toEqual({});
    expect(validarGarimpo({ ...f, ativo: true, campanha_id: "c1", estados: ["SP"], cnaes: [] }).cnaes).toMatch("pelo menos uma atividade");
    expect(validarGarimpo({ ...f, palavras: "50%" }).palavras).toMatch("sem símbolos");
    expect(validarGarimpo({ ...f, empresas: 5 }).empresas).toMatch("De 10 a 500");
    expect(validarGarimpo({ ...f, cnaes: Array.from({ length: 21 }, (_, i) => String(7000000 + i)) }).cnaes).toMatch("No máximo 20");
    // os campos do Google, guardados para depois, não impedem salvar
    expect(validarGarimpo({ ...f, buscas: 0, termos: "x" })).toEqual({});
  });

  it("junta palavras iguais, com ou sem acento", () => {
    expect(palavrasDe("Náutica\nnautica, iate;  marina  ")).toEqual(["Náutica", "iate", "marina"]);
  });

  it("procura atividades por código ou por nome", () => {
    const lista = [
      { codigo: "7120100", descricao: "Testes e análises técnicas" },
      { codigo: "3317102", descricao: "Manutenção e reparação de embarcações para esporte e lazer" },
      { codigo: "3012100", descricao: "Construção de embarcações para esporte e lazer" },
    ];
    expect(procurarAtividades(lista, "7120-1").map((a) => a.codigo)).toEqual(["7120100"]);
    expect(procurarAtividades(lista, "embarcacoes lazer").map((a) => a.codigo)).toEqual(["3317102", "3012100"]);
    expect(procurarAtividades(lista, "ANÁLISES").map((a) => a.codigo)).toEqual(["7120100"]);
    expect(procurarAtividades(lista, "e")).toEqual([]);
  });

  it("escreve código, mês e etapa em português", () => {
    expect(formatarCnae("7120100")).toBe("7120-1/00");
    expect(mesLegivel("2026-12")).toBe("dezembro de 2026");
    expect(mesLegivel(null)).toBe("");
    expect(textoEtapa({ etapa: "estabelecimentos", lidos: 3, total: 10 })).toBe("Lendo os estabelecimentos (3 de 10 arquivos)");
    expect(textoEtapa({ etapa: "gravando", lidos: 0, total: 1 })).toBe("Gravando no banco");
  });
});
