import { describe, expect, it } from "vitest";
import { reais } from "./formato";

describe("reais", () => {
  it("converte dólar para real pela cotação e formata em pt-BR", () => {
    expect(reais(0.29, 5.5).replace(/\s/g, " ")).toBe("R$ 1,60");
    expect(reais(0, 5.5).replace(/\s/g, " ")).toBe("R$ 0,00");
    expect(reais(1000, 5).replace(/\s/g, " ")).toBe("R$ 5.000,00");
  });
});
