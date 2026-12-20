/** Cálculo das medições a partir das linhas do banco (funções puras, testadas em medicoes.test.ts). */
import { diaDe, ultimosDias } from "../lib/formato";
import { limiteDoDia } from "./campanhas";
import { PRODUTOS, type Produto } from "../lib/produtos";
import type { Campanha, ConversaHumano, EntradaMedicoes, TipoFunil } from "./tipos";

export interface Funil {
  enviados: number;
  responderam: number;
  qualificados: number;
  agendadas: number;
  optout: number;
}

export interface Dia {
  dia: string; // aaaa-mm-dd
  enviados: number;
  respostas: number;
}

export interface MedicaoProduto {
  produto: Produto;
  campanha: Campanha | null; // a ativa ou, se nenhuma, a mais recente
  funil: Funil;
  dias: Dia[];
  enviosHoje: number;
  limiteHoje: number | null;
  custoPeriodo: number;
  custoMes: number;
  precisaDeVoce: ConversaHumano[];
}

export interface Medicoes {
  produtos: MedicaoProduto[];
  total: Funil & { custoPeriodo: number };
}

const TIPO_PARA_ETAPA: Record<TipoFunil, keyof Funil> = {
  respondeu: "responderam",
  qualificou: "qualificados",
  agendou: "agendadas",
  optout: "optout",
};

function funilVazio(): Funil {
  return { enviados: 0, responderam: 0, qualificados: 0, agendadas: 0, optout: 0 };
}

function campanhaPrincipal(campanhas: Campanha[]): Campanha | null {
  const ativa = campanhas.find((c) => c.ativa);
  if (ativa) return ativa;
  return [...campanhas].sort((a, b) => b.criado_em.localeCompare(a.criado_em))[0] ?? null;
}

export function calcularMedicoes(entrada: EntradaMedicoes, periodoDias: number, agora: Date): Medicoes {
  const dias = ultimosDias(periodoDias, agora);
  const inicio = dias[0];
  const hoje = dias[dias.length - 1];
  const mes = hoje.slice(0, 7);
  const produtoDaCampanha = new Map(entrada.campanhas.map((c) => [c.id, c.produto]));
  const de = (campanhaId: string | null) => (campanhaId ? produtoDaCampanha.get(campanhaId) : undefined);

  const produtos = PRODUTOS.map(({ id }): MedicaoProduto => {
    const campanhas = entrada.campanhas.filter((c) => c.produto === id);
    const campanha = campanhaPrincipal(campanhas);
    const porDia = new Map(dias.map((d) => [d, { dia: d, enviados: 0, respostas: 0 }]));
    const funil = funilVazio();
    let enviosHoje = 0;

    for (const lead of entrada.leads) {
      if (de(lead.campanha_id) !== id) continue;
      const dia = diaDe(lead.abordado_em);
      if (dia === hoje) enviosHoje++;
      if (dia < inicio) continue;
      funil.enviados++;
      porDia.get(dia)!.enviados++;
    }

    // cada lead conta uma vez por etapa, mesmo que o evento se repita
    const vistos = new Set<string>();
    for (const ev of entrada.eventos) {
      if (de(ev.campanha_id) !== id) continue;
      const dia = diaDe(ev.criado_em);
      if (dia < inicio) continue;
      const chave = `${ev.tipo}:${ev.lead_id}`;
      if (ev.lead_id && vistos.has(chave)) continue;
      vistos.add(chave);
      funil[TIPO_PARA_ETAPA[ev.tipo]]++;
      if (ev.tipo === "respondeu") porDia.get(dia)!.respostas++;
    }

    let custoPeriodo = 0;
    let custoMes = 0;
    for (const uso of entrada.usos) {
      if (de(uso.campanha_id) !== id) continue;
      const dia = diaDe(uso.criado_em);
      if (dia >= inicio) custoPeriodo += uso.custo_usd;
      if (dia.startsWith(mes)) custoMes += uso.custo_usd;
    }

    return {
      produto: id,
      campanha,
      funil,
      dias: [...porDia.values()],
      enviosHoje,
      limiteHoje: campanha ? limiteDoDia({ aquecimento: false, aquecimento_desde: hoje, ...campanha }, hoje) : null,
      custoPeriodo,
      custoMes,
      precisaDeVoce: entrada.humanos.filter((h) => de(h.campanha_id) === id),
    };
  });

  const total = { ...funilVazio(), custoPeriodo: 0 };
  for (const p of produtos) {
    for (const k of Object.keys(p.funil) as (keyof Funil)[]) total[k] += p.funil[k];
    total.custoPeriodo += p.custoPeriodo;
  }
  return { produtos, total };
}
