import { describe, expect, it } from "vitest";
import {
  CONFIG_PADRAO,
  avisoBloqueado,
  filtrarOptout,
  formDe,
  motivoLegivel,
  mudancasConfig,
  textoParaReais,
  validarConfig,
  type Configuracoes,
} from "./configuracoes";

const salva: Configuracoes = { ...CONFIG_PADRAO, numero_aviso: "+5512988880000", alerta_gasto_reais: 50, alerta_cotacao: 5.5 };

describe("formulário de configurações", () => {
  it("vai e volta sem mudança", () => {
    const f = formDe(salva);
    expect(f.numero_aviso).toBe("+55 12 98888-0000");
    expect(f.com_alerta).toBe(true);
    expect(mudancasConfig(salva, f, 5.5)).toEqual({});
  });

  it("manda só o que mudou, com a cotação junto do alerta", () => {
    const f = formDe(salva);
    expect(mudancasConfig(salva, { ...f, numero_aviso: "(11) 97777-6666", teto: 40 }, 5.5)).toEqual({
      numero_aviso: "+5511977776666",
      teto_envios_dia: 40,
    });
    expect(mudancasConfig(salva, { ...f, alerta_reais: "49,90" }, 5.6)).toEqual({ alerta_gasto_reais: 49.9, alerta_cotacao: 5.6 });
    expect(mudancasConfig(salva, { ...f, com_alerta: false, numero_aviso: "" }, 5.5)).toEqual({ alerta_gasto_reais: null, numero_aviso: null });
    expect(mudancasConfig(salva, { ...f, avisos: { ...f.avisos, aviso_agendamento: false } }, 5.5)).toEqual({ aviso_agendamento: false });
  });

  it("avisa erros antes do backend", () => {
    const f = formDe(salva);
    expect(validarConfig(f)).toEqual({});
    expect(Object.keys(validarConfig({ ...f, numero_aviso: "1234", teto: 0, alerta_reais: "abc" }))).toEqual(["numero_aviso", "teto", "alerta_reais"]);
    expect(textoParaReais("R$ 1.250,50")).toBe(1250.5);
  });
});

describe("textos e regras", () => {
  it("aviso bloqueado no modo de teste", () => {
    const servidor = { modo_teste: true, numeros_permitidos: ["+5512900000000"], numero_aviso_servidor: null, modelo: "claude-haiku-5-5", worker_ativo: false };
    expect(avisoBloqueado("+5512988880000", servidor)).toBe(true);
    expect(avisoBloqueado("+5512900000000", servidor)).toBe(false);
    expect(avisoBloqueado("+5512988880000", { ...servidor, modo_teste: false })).toBe(false);
  });

  it("busca no opt-out por número ou motivo", () => {
    const lista = [
      { telefone: "+5511988887777", motivo: "palavra-chave", criado_em: "2026-12-01T10:00:00Z" },
      { telefone: "+5521977776666", motivo: "sem interesse", criado_em: "2026-12-02T10:00:00Z" },
    ];
    expect(filtrarOptout(lista, "(11) 98888").map((o) => o.telefone)).toEqual(["+5511988887777"]);
    expect(filtrarOptout(lista, "interesse")).toHaveLength(1);
    expect(motivoLegivel("palavra-chave")).toBe("Mandou SAIR ou PARAR");
    expect(motivoLegivel(null)).toBe("Sem motivo anotado");
  });
});
