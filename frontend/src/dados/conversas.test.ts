import { describe, expect, it } from "vitest";
import {
  contarEtapas,
  conversaAtual,
  etapaDe,
  filtrar,
  iaDigitando,
  itensDoChat,
  textoEvento,
  ultimaAtual,
  type Evento,
  type Filtro,
  type ResumoConversa,
  type StatusLead,
} from "./conversas";

function conversa(id: string, status: StatusLead, extra: Partial<ResumoConversa> = {}, lead: Partial<ResumoConversa["lead"]> = {}): ResumoConversa {
  return {
    id,
    modo: "ia",
    ultima_mensagem_em: "2026-12-20T12:00:00Z",
    ultima_entrada_em: null,
    reiniciada_em: null,
    ultima: null,
    ...extra,
    lead: {
      id: `${id}-l`, nome: `Lead ${id}`, empresa: null, telefone: "+5512999990000", cidade: null, uf: null, status,
      score: null, qualificacao: {}, resumo: null, observacao: null, origem: "csv", campanha_id: "c1", campanha: null,
      produto: "programa_atlas", ...lead,
    },
  };
}

const TUDO: Filtro = { aba: "todas", etapa: "todas", produto: "todos", busca: "" };
const ev = (tipo: string, dados: Record<string, unknown> = {}, criado_em = "2026-12-20T12:00:00Z"): Evento => ({ id: tipo, tipo, dados, criado_em });

describe("etapas do funil", () => {
  it("segue a mesma regra do banco", () => {
    expect(["na_fila", "abordado", "sem_resposta"].map((s) => etapaDe(s as StatusLead))).toEqual(["topo", "topo", "topo"]);
    expect(etapaDe("respondeu")).toBe("meio");
    expect([etapaDe("qualificado"), etapaDe("agendado")]).toEqual(["final", "final"]);
    expect([etapaDe("perdido"), etapaDe("optout")]).toEqual(["encerrada", "encerrada"]);
  });
});

describe("filtros", () => {
  const lista = [
    conversa("a", "abordado", { ultima_mensagem_em: "2026-12-20T15:00:00Z" }),
    conversa("b", "respondeu", { ultima_mensagem_em: "2026-12-20T14:00:00Z" }, { empresa: "Marina Azul", produto: "axos_relatorios" }),
    conversa("c", "qualificado", { modo: "humano", ultima_mensagem_em: "2026-12-19T10:00:00Z" }),
    conversa("d", "agendado", { ultima_mensagem_em: "2026-12-20T13:00:00Z" }),
    conversa("e", "optout", { modo: "humano" }),
  ];

  it("aguardando o Marcos vem primeiro, depois a mais recente", () => {
    expect(filtrar(lista, TUDO).map((c) => c.id)).toEqual(["c", "a", "b", "d", "e"]);
  });

  it("filtra meio e final do funil e conta cada etapa", () => {
    expect(filtrar(lista, { ...TUDO, etapa: "meio" }).map((c) => c.id)).toEqual(["b"]);
    expect(filtrar(lista, { ...TUDO, etapa: "final" }).map((c) => c.id)).toEqual(["c", "d"]);
    expect(contarEtapas(lista, TUDO)).toEqual({ todas: 5, topo: 1, meio: 1, final: 2 });
  });

  it("abas: Você não mostra encerradas; Encerradas ignora a etapa", () => {
    expect(filtrar(lista, { ...TUDO, aba: "voce" }).map((c) => c.id)).toEqual(["c"]);
    expect(filtrar(lista, { ...TUDO, aba: "encerradas", etapa: "meio" }).map((c) => c.id)).toEqual(["e"]);
  });

  it("busca sem acento por empresa e por telefone, e filtra o produto", () => {
    expect(filtrar(lista, { ...TUDO, busca: "marina azul" }).map((c) => c.id)).toEqual(["b"]);
    expect(filtrar(lista, { ...TUDO, busca: "9999 0000" })).toHaveLength(5);
    expect(filtrar(lista, { ...TUDO, produto: "axos_relatorios" }).map((c) => c.id)).toEqual(["b"]);
  });
});

describe("eventos", () => {
  it("mudança para meio e final aparece no chat; voltar para encerrada só na ficha", () => {
    expect(textoEvento(ev("etapa", { para: "meio" }), "chat")).toEqual({ texto: "Entrou no meio do funil", etapa: "meio" });
    expect(textoEvento(ev("etapa", { para: "final" }), "chat")?.texto).toBe("Entrou no final do funil");
    expect(textoEvento(ev("etapa", { para: "encerrada" }), "chat")).toBeNull();
    expect(textoEvento(ev("etapa", { para: "encerrada" }), "ficha")?.texto).toBe("Saiu do funil");
  });

  it("separa o que a IA fez do que o Marcos fez pelo painel", () => {
    expect(textoEvento(ev("qualificou", { score: 70 }), "chat")?.texto).toBe("IA registrou qualificação · score 70");
    expect(textoEvento(ev("qualificou", { origem: "painel" }), "chat")?.texto).toBe("Você marcou como qualificado");
    expect(textoEvento(ev("agendou", { quando: "quinta 15h", canal: "video" }), "chat")?.texto).toBe("Call agendada: quinta 15h por vídeo");
    expect(textoEvento(ev("handoff", { motivo: "pediu preço" }), "chat")?.texto).toBe("Transferido para você: pediu preço");
    expect(textoEvento(ev("duvida", { pergunta: "Integra com o SAP?" }), "chat")?.texto).toBe(
      "Dúvida para você confirmar: Integra com o SAP? A IA segue a conversa.",
    );
    expect(textoEvento(ev("duvida", { pergunta: "Integra com o SAP?" }), "chat")?.duvida).toBe("Integra com o SAP?"); // cartão de destaque
    expect(textoEvento(ev("handoff", { motivo: "pediu preço" }), "chat")?.duvida).toBeUndefined();
    expect(textoEvento(ev("recomecada_ia", { modo_anterior: "humano" }), "chat")?.texto).toBe(
      "Recomeçada com a IA: daqui para baixo ela começa do zero",
    );
  });

  it("junta mensagens e eventos na ordem, com separador de dia no fuso de São Paulo", () => {
    const itens = itensDoChat({
      mensagens: [
        { id: "1", direcao: "saida", autor: "ia", texto: "Oi", criado_em: "2026-12-19T23:30:00Z", processada: true },
        { id: "2", direcao: "entrada", autor: "lead", texto: "Oi!", criado_em: "2026-12-20T03:30:00Z", processada: true },
      ],
      eventos: [ev("etapa", { para: "meio" }, "2026-12-20T03:30:00Z"), ev("abordado", {}, "2026-12-19T23:30:00Z")],
    });
    // 23:30 UTC de 19/12 ainda é dia 19 em São Paulo; 03:30 UTC de 20/12 é 00:30 do dia 20
    expect(itens.map((i) => (i.tipo === "dia" ? i.dia : i.tipo))).toEqual(["2026-12-19", "mensagem", "2026-12-20", "mensagem", "evento"]);
  });
});

describe("conversa recomeçada", () => {
  const msg = (id: string, criado_em: string) => ({ id, direcao: "entrada" as const, autor: "lead" as const, texto: id, criado_em, processada: true });
  const detalhe = {
    mensagens: [msg("antiga", "2026-12-24T10:37:16Z"), msg("nova", "2026-12-24T11:53:00Z")],
    eventos: [
      ev("handoff", { motivo: "quer assinar" }, "2026-12-24T10:37:23Z"),
      ev("recomecada_ia", {}, "2026-12-24T11:39:06Z"),
      ev("recomecada_ia", {}, "2026-12-24T11:52:30.200Z"),
    ],
  };

  it("mostra só o que veio depois do último recomeço e conta as mensagens de antes", () => {
    const { atual, anteriores } = conversaAtual(detalhe, "2026-12-24T11:52:30.123456+00:00");
    expect(atual.mensagens.map((m) => m.id)).toEqual(["nova"]);
    expect(atual.eventos.map((e) => e.criado_em)).toEqual(["2026-12-24T11:52:30.200Z"]);
    expect(anteriores).toBe(1);
  });

  it("sem recomeço, mostra tudo", () => {
    expect(conversaAtual(detalhe, null)).toEqual({ atual: detalhe, anteriores: 0 });
  });

  it("a lista não mostra a última mensagem de antes do recomeço", () => {
    const ultima = { ...msg("antiga", "2026-12-24T10:37:16Z") };
    expect(ultimaAtual({ ultima, reiniciada_em: "2026-12-24T11:52:30Z" })).toBeNull();
    expect(ultimaAtual({ ultima, reiniciada_em: "2026-12-24T10:00:00Z" })).toBe(ultima);
    expect(ultimaAtual({ ultima, reiniciada_em: null })).toBe(ultima);
  });
});

it("IA digitando: última do lead ainda não processada, com a IA no comando", () => {
  const ultima = { texto: "oi", autor: "lead" as const, direcao: "entrada" as const, criado_em: "", processada: false };
  expect(iaDigitando({ modo: "ia", ultima })).toBe(true);
  expect(iaDigitando({ modo: "humano", ultima })).toBe(false);
  expect(iaDigitando({ modo: "ia", ultima: { ...ultima, processada: true } })).toBe(false);
});
