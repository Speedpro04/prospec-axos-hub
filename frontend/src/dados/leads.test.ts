import { describe, expect, it } from "vitest";
import { decodificar, escreverCsv, lerCsv } from "../lib/csv";
import { normalizarTelefone, telefoneLegivel } from "../lib/telefone";
import {
  adivinharMapa,
  aplicarMapa,
  FILTRO_INICIAL,
  filtrarLeads,
  ordenarLeads,
  textoResumo,
  type Lead,
} from "./leads";

const lead = (p: Partial<Lead> & { id: string }): Lead => ({
  nome: null, empresa: null, telefone: "+5511900000000", cidade: null, uf: null, status: "novo", score: null,
  observacao: null, origem: "csv", campanha_id: "c1", campanha: "Marinas", produto: "programa_atlas",
  conversa_id: null, ultimo: null, criado_em: "2026-12-01T12:00:00Z", ...p,
});

describe("CSV", () => {
  it("lê o separador do Excel brasileiro, aspas e quebra de linha dentro de aspas", () => {
    const texto = '\uFEFFNome;Telefone;Obs\r\n"Silva; João";(11) 98888-7777;"disse ""ligar"" depois\nà tarde"\r\n\r\nAna;12 99810-2233;\r\n';
    expect(lerCsv(texto)).toEqual([
      ["Nome", "Telefone", "Obs"],
      ["Silva; João", "(11) 98888-7777", 'disse "ligar" depois\nà tarde'],
      ["Ana", "12 99810-2233", ""],
    ]);
  });

  it("aceita vírgula e arquivo sem quebra no fim", () => {
    expect(lerCsv("nome,telefone\nAna,11988887777")).toEqual([["nome", "telefone"], ["Ana", "11988887777"]]);
  });

  it("entende arquivo salvo em Windows-1252", () => {
    const bytes = new Uint8Array([0x4a, 0x6f, 0xe3, 0x6f]); // "João" em Windows-1252
    expect(decodificar(bytes.buffer)).toBe("João");
    expect(decodificar(new TextEncoder().encode("João").buffer as ArrayBuffer)).toBe("João");
  });

  it("escreve sem deixar virar fórmula no Excel, mas mantém o telefone", () => {
    const csv = escreverCsv([["=HYPERLINK(1)", "+5511988887777", "a;b", "-3", "+SOMA(A1)"]]);
    expect(csv).toBe("\uFEFF'=HYPERLINK(1);+5511988887777;\"a;b\";-3;'+SOMA(A1)\r\n");
  });
});

describe("telefone", () => {
  it("segue a mesma regra do backend", () => {
    expect(normalizarTelefone("(24) 99981-1020")).toBe("+5524999811020");
    expect(normalizarTelefone("+55 24 99981-1020")).toBe("+5524999811020");
    expect(normalizarTelefone("5511988887777@s.whatsapp.net")).toBe("+5511988887777");
    expect(normalizarTelefone("3333-4444")).toBeNull();
    expect(normalizarTelefone("(01) 98888-7777")).toBeNull();
    expect(telefoneLegivel("+5524999811020")).toBe("+55 24 99981-1020");
  });
});

describe("mapa de colunas", () => {
  it("adivinha pelo cabeçalho, sem confundir nome da empresa com nome", () => {
    const mapa = adivinharMapa(["Nome da empresa", "Responsável", "Número de barcos", "Celular", "Município", "Estado", "Obs."]);
    expect(mapa).toEqual({ empresa: 0, nome: 1, telefone: 3, cidade: 4, uf: 5, observacao: 6 });
  });

  it("deixa vazio o que não achou e aplica o mapa às linhas", () => {
    const mapa = adivinharMapa(["nome", "whatsapp"]);
    expect(mapa.empresa).toBeNull();
    expect(aplicarMapa([["Ana", " 11 98888-7777 "], ["Beto"]], mapa)).toEqual([
      { telefone: "11 98888-7777", nome: "Ana", empresa: null, cidade: null, uf: null, observacao: null },
      { telefone: null, nome: "Beto", empresa: null, cidade: null, uf: null, observacao: null },
    ]);
  });
});

describe("filtros e ordem", () => {
  const leads = [
    lead({ id: "a", nome: "João Prado", cidade: "Angra dos Reis", uf: "RJ", status: "respondeu", score: 50, ultimo: "2026-12-19T10:00:00Z" }),
    lead({ id: "b", nome: "Ana", empresa: "Marina Azul", telefone: "+5524999811020", status: "agendado", score: 80, ultimo: "2026-12-20T10:00:00Z" }),
    lead({ id: "c", nome: null, status: "novo", produto: "axos_relatorios", campanha_id: "c2" }),
  ];

  it("busca sem acento, por telefone e combina filtros", () => {
    expect(filtrarLeads(leads, { ...FILTRO_INICIAL, busca: "joao" }).map((l) => l.id)).toEqual(["a"]);
    expect(filtrarLeads(leads, { ...FILTRO_INICIAL, busca: "99981" }).map((l) => l.id)).toEqual(["b"]);
    expect(filtrarLeads(leads, { ...FILTRO_INICIAL, cidade: "Angra dos Reis/RJ" }).map((l) => l.id)).toEqual(["a"]);
    expect(filtrarLeads(leads, { ...FILTRO_INICIAL, produto: "axos_relatorios" }).map((l) => l.id)).toEqual(["c"]);
    expect(filtrarLeads(leads, { ...FILTRO_INICIAL, produto: "programa_atlas", status: "agendado" }).map((l) => l.id)).toEqual(["b"]);
  });

  it("ordena com os vazios sempre no fim", () => {
    expect(ordenarLeads(leads, { coluna: "ultimo", crescente: false }).map((l) => l.id)).toEqual(["b", "a", "c"]);
    expect(ordenarLeads(leads, { coluna: "ultimo", crescente: true }).map((l) => l.id)).toEqual(["a", "b", "c"]);
    expect(ordenarLeads(leads, { coluna: "nome", crescente: true }).map((l) => l.id)).toEqual(["b", "a", "c"]);
    expect(ordenarLeads(leads, { coluna: "status", crescente: true }).map((l) => l.id)).toEqual(["c", "a", "b"]);
  });

  it("resume a conferência como o Marcos lê", () => {
    expect(textoResumo({ total: 133, validos: 120, duplicados: 8, invalidos: 3, optout: 2, importados: null, problemas: [] })).toBe(
      "120 válidos · 8 duplicados · 3 telefones inválidos · 2 em opt-out",
    );
    expect(textoResumo({ total: 1, validos: 1, duplicados: 0, invalidos: 0, optout: 0, importados: null, problemas: [] })).toBe("1 válido");
  });
});
