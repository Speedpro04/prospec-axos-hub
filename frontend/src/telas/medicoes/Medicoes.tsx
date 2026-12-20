import { ArrowRight, Upload } from "lucide-react";
import { useMemo, type KeyboardEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { LinhaVerificacao } from "../../componentes/EstadoVerificacao";
import { BotaoLink, classeBotao } from "../../componentes/ui/Botao";
import { Cabecalho } from "../../componentes/ui/Cabecalho";
import { Cartao } from "../../componentes/ui/Cartao";
import { CarregandoTela, ErroCarga, EstadoVazio } from "../../componentes/ui/Estados";
import { Etiqueta } from "../../componentes/ui/Etiqueta";
import { carregarMedicoes } from "../../dados/fonte";
import { calcularMedicoes, type Funil, type MedicaoProduto, type Medicoes as TMedicoes } from "../../dados/medicoes";
import { conexaoDo, resumir, textoResumo, type Verificacoes } from "../../dados/verificacoes";
import { useVerificacoes } from "../../estado/verificacoes";
import { haQuanto, numero, reais, taxa, textoCotacao } from "../../lib/formato";
import { infoProduto, PRODUTOS, produtoPorSlug, type InfoProduto } from "../../lib/produtos";
import { useCarga } from "../../lib/useCarga";
import { GraficoAtividade } from "./GraficoAtividade";

const PERIODOS = [7, 14, 30];

interface Etapa {
  chave: keyof Funil;
  rotulo: string;
  base?: keyof Funil;
  sobre?: string;
  status: string; // filtro da tela Leads
  ouro?: boolean;
}

const ETAPAS: Etapa[] = [
  { chave: "enviados", rotulo: "Enviados", status: "abordado" },
  { chave: "responderam", rotulo: "Responderam", base: "enviados", sobre: "dos enviados", status: "respondeu" },
  { chave: "qualificados", rotulo: "Qualificados", base: "responderam", sobre: "das respostas", status: "qualificado" },
  { chave: "agendadas", rotulo: "Agendadas", base: "qualificados", sobre: "dos qualificados", status: "agendado", ouro: true },
  { chave: "optout", rotulo: "Opt-out", base: "enviados", sobre: "dos enviados", status: "optout" },
];

export function Medicoes() {
  const [params, setParams] = useSearchParams();
  const produto = produtoPorSlug(params.get("produto"));
  const dias = PERIODOS.includes(Number(params.get("dias"))) ? Number(params.get("dias")) : 14;
  const carga = useCarga(() => carregarMedicoes(dias, new Date()), [dias]);
  const verificacoes = useVerificacoes();
  const medicoes = useMemo(() => (carga.dados ? calcularMedicoes(carga.dados, dias, new Date()) : null), [carga.dados, dias]);

  const mudar = (chave: string, valor: string | null) => {
    const novo = new URLSearchParams(params);
    if (valor === null) novo.delete(chave);
    else novo.set(chave, valor);
    setParams(novo, { replace: true });
  };

  const abas: (InfoProduto | null)[] = [null, ...PRODUTOS];
  const indiceAtivo = abas.findIndex((a) => a?.slug === produto?.slug);
  const tecladoAbas = (e: KeyboardEvent) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const proximo = (indiceAtivo + (e.key === "ArrowRight" ? 1 : abas.length - 1)) % abas.length;
    mudar("produto", abas[proximo]?.slug ?? null);
    document.getElementById(`aba-${abas[proximo]?.slug ?? "geral"}`)?.focus();
  };

  return (
    <>
      <Cabecalho
        titulo="Medições"
        direita={
          <label className="flex items-center gap-2 text-sm text-suave">
            Período
            <select
              value={dias}
              onChange={(e) => mudar("dias", e.target.value === "14" ? null : e.target.value)}
              className="min-h-11 rounded-axos border border-borda bg-cartao px-3 text-texto"
            >
              {PERIODOS.map((p) => (
                <option key={p} value={p}>
                  Últimos {p} dias
                </option>
              ))}
            </select>
          </label>
        }
      />

      <div role="tablist" aria-label="Produto" className="flex flex-wrap gap-1 border-b border-borda" onKeyDown={tecladoAbas}>
        {abas.map((aba) => {
          const ativa = (aba?.slug ?? null) === (produto?.slug ?? null);
          return (
            <button
              key={aba?.slug ?? "geral"}
              id={`aba-${aba?.slug ?? "geral"}`}
              type="button"
              role="tab"
              aria-selected={ativa}
              tabIndex={ativa ? 0 : -1}
              onClick={() => mudar("produto", aba?.slug ?? null)}
              className={`-mb-px min-h-11 border-b-2 px-4 text-sm ${
                ativa ? "border-ouro font-semibold text-texto" : "border-transparent font-medium text-suave hover:text-texto"
              }`}
            >
              {aba?.nome ?? "Visão geral"}
            </button>
          );
        })}
      </div>

      <div role="tabpanel" aria-labelledby={`aba-${produto?.slug ?? "geral"}`} className="flex flex-col gap-6">
        {carga.estado === "erro" ? (
          <ErroCarga mensagem={carga.erro} tentarDeNovo={carga.recarregar} />
        ) : !medicoes ? (
          <CarregandoTela rotulo="Carregando medições" />
        ) : produto ? (
          <AbaProduto
            m={medicoes.produtos.find((p) => p.produto === produto.id)!}
            dias={dias}
            verificacoes={verificacoes.dados ?? null}
          />
        ) : (
          <VisaoGeral medicoes={medicoes} dias={dias} verificacoes={verificacoes.dados ?? null} abrir={(slug) => mudar("produto", slug)} />
        )}
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ Visão geral */

function EtiquetaConexao({ v, m }: { v: Verificacoes | null; m: MedicaoProduto }) {
  const estado = conexaoDo(v, m.produto);
  if (estado === "ok") return <Etiqueta tom="sucesso" ponto>Conectado</Etiqueta>;
  if (estado === "falha") return <Etiqueta tom="perigo">Desconectado</Etiqueta>;
  if (estado === "atencao") return <Etiqueta tom="ouro" ponto>Conectando</Etiqueta>;
  return <Etiqueta>Conexão não consultada</Etiqueta>;
}

function EtiquetaVerificacoes({ v, m }: { v: Verificacoes | null; m: MedicaoProduto }) {
  const numero = v?.numeros.find((n) => n.produto === m.produto);
  if (!numero) return null;
  const r = resumir(numero.itens);
  const tom = r.falhas ? "perigo" : r.atencao ? "ouro" : "neutra";
  return (
    <Link to="/verificacoes" className="no-underline hover:brightness-125">
      <Etiqueta tom={tom}>{textoResumo(r)}</Etiqueta>
    </Link>
  );
}

function FunilCompacto({ funil, produto }: { funil: Funil; produto: InfoProduto }) {
  return (
    <dl className="m-0 grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-5">
      {ETAPAS.map((e) => (
        <Link
          key={e.chave}
          to={`/leads?produto=${produto.slug}&status=${e.status}`}
          className="flex flex-col gap-0.5 rounded-axos no-underline hover:bg-destaque sm:p-1"
        >
          <dt className="text-xs font-medium text-suave">{e.rotulo}</dt>
          <dd className={`m-0 text-2xl font-semibold tabular-nums ${e.ouro ? "text-ouro" : "text-texto"}`}>{numero(funil[e.chave])}</dd>
          {e.base && <dd className="m-0 text-xs text-suave">{taxa(funil[e.chave], funil[e.base])} {e.sobre}</dd>}
        </Link>
      ))}
    </dl>
  );
}

function EnviosHoje({ m }: { m: MedicaoProduto }) {
  if (m.limiteHoje === null) return null;
  const pct = Math.min(100, (m.enviosHoje / m.limiteHoje) * 100);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap justify-between gap-2 text-sm">
        <span>
          <strong className="font-semibold tabular-nums">{m.enviosHoje}</strong>
          <span className="text-suave"> de {m.limiteHoje} envios hoje</span>
        </span>
        <span className="text-xs text-suave">Com o aquecimento do chip, o limite sobe 10 por semana</span>
      </div>
      <div
        role="progressbar"
        aria-label="Envios de hoje"
        aria-valuemin={0}
        aria-valuemax={m.limiteHoje}
        aria-valuenow={m.enviosHoje}
        className="h-2 overflow-hidden rounded-axos bg-destaque"
      >
        <div className="h-full rounded-axos bg-ouro" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function CartaoProduto({ m, v, abrir }: { m: MedicaoProduto; v: Verificacoes | null; abrir: () => void }) {
  const p = infoProduto(m.produto);
  return (
    <Cartao>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <h2 className="m-0 text-base font-semibold">{p.nome}</h2>
          <span className="text-xs text-suave">
            {p.perfil}
            {m.campanha && ` · instância ${m.campanha.instancia_evolution}`}
          </span>
        </div>
        <button type="button" onClick={abrir} className={classeBotao("secundario")}>
          Ver detalhes
          <ArrowRight size={16} strokeWidth={1.5} aria-hidden="true" />
        </button>
      </header>

      {m.campanha ? (
        <>
          <div className="flex flex-wrap gap-2">
            <EtiquetaConexao v={v} m={m} />
            {m.campanha.ativa ? <Etiqueta>Campanha ativa</Etiqueta> : <Etiqueta tom="ouro">Campanha pausada</Etiqueta>}
            <EtiquetaVerificacoes v={v} m={m} />
          </div>
          <FunilCompacto funil={m.funil} produto={p} />
          <EnviosHoje m={m} />
          <footer className="flex flex-wrap justify-between gap-3 border-t border-borda pt-3 text-sm">
            <Link to={`/conversas?produto=${p.slug}`} className="min-h-11 content-center no-underline hover:underline">
              <span className="text-suave">Precisa de você: </span>
              <strong className={`font-semibold ${m.precisaDeVoce.length ? "text-ouro" : "text-texto"}`}>{m.precisaDeVoce.length}</strong>
            </Link>
            <span className="min-h-11 content-center">
              <span className="text-suave">IA no mês: </span>
              <strong className="font-semibold tabular-nums">{reais(m.custoMes)}</strong>
            </span>
          </footer>
        </>
      ) : (
        <EstadoVazio
          titulo="Nenhuma campanha neste número"
          texto={`Crie a campanha do ${p.nome} para começar a prospectar.`}
          acao={<BotaoLink to="/campanhas" variante="principal">Criar campanha</BotaoLink>}
        />
      )}
    </Cartao>
  );
}

function Comparativo({ medicoes, dias }: { medicoes: TMedicoes; dias: number }) {
  const colunas: [keyof Funil | "custo", string][] = [
    ["enviados", "Enviados"],
    ["responderam", "Responderam"],
    ["qualificados", "Qualificados"],
    ["agendadas", "Agendadas"],
    ["optout", "Opt-out"],
    ["custo", "Custo de IA"],
  ];
  const valor = (funil: Funil, custo: number, chave: keyof Funil | "custo") => (chave === "custo" ? reais(custo) : numero(funil[chave]));
  const celula = "border-b border-borda px-2 py-3 text-right tabular-nums";
  return (
    <Cartao titulo={`Comparativo · últimos ${dias} dias`}>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] border-collapse text-sm">
          <thead>
            <tr className="text-xs text-suave">
              <th scope="col" className="border-b border-borda px-2 py-2 text-left font-medium">Produto</th>
              {colunas.map(([k, r]) => (
                <th key={k} scope="col" className="border-b border-borda px-2 py-2 text-right font-medium">{r}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {medicoes.produtos.map((m) => (
              <tr key={m.produto}>
                <th scope="row" className="border-b border-borda px-2 py-3 text-left font-medium">{infoProduto(m.produto).nome}</th>
                {colunas.map(([k]) => (
                  <td key={k} className={`${celula} ${k === "agendadas" ? "text-ouro" : ""}`}>{valor(m.funil, m.custoPeriodo, k)}</td>
                ))}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="font-semibold">
              <th scope="row" className="px-2 py-3 text-left">Total</th>
              {colunas.map(([k]) => (
                <td key={k} className={`px-2 py-3 text-right tabular-nums ${k === "agendadas" ? "text-ouro" : ""}`}>
                  {valor(medicoes.total, medicoes.total.custoPeriodo, k)}
                </td>
              ))}
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="m-0 text-xs text-suave">Custo de IA em reais. {textoCotacao()}</p>
    </Cartao>
  );
}

function VisaoGeral({ medicoes, dias, verificacoes, abrir }: {
  medicoes: TMedicoes;
  dias: number;
  verificacoes: Verificacoes | null;
  abrir: (slug: string) => void;
}) {
  return (
    <>
      <div className="grid gap-4 xl:grid-cols-2">
        {medicoes.produtos.map((m) => (
          <CartaoProduto key={m.produto} m={m} v={verificacoes} abrir={() => abrir(infoProduto(m.produto).slug)} />
        ))}
      </div>
      <Comparativo medicoes={medicoes} dias={dias} />
    </>
  );
}

/* ------------------------------------------------------------- Aba de um produto */

const SAUDE = ["conexao", "webhook", "campanha", "envios_hoje", "bloqueios", "numero_errado"];

function AbaProduto({ m, dias, verificacoes }: { m: MedicaoProduto; dias: number; verificacoes: Verificacoes | null }) {
  const p = infoProduto(m.produto);
  if (!m.campanha && m.funil.enviados === 0) {
    return (
      <EstadoVazio
        titulo="Nenhuma campanha rodando neste número"
        texto={`Crie a campanha do ${p.nome} e importe os leads para começar.`}
        acao={
          <BotaoLink to="/leads" variante="principal" icone={<Upload size={16} strokeWidth={1.5} aria-hidden="true" />}>
            Importar leads
          </BotaoLink>
        }
      />
    );
  }
  const saude = verificacoes?.numeros.find((n) => n.produto === m.produto)?.itens.filter((i) => SAUDE.includes(i.id)) ?? [];

  return (
    <>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        {ETAPAS.map((e) => (
          <Link
            key={e.chave}
            to={`/leads?produto=${p.slug}&status=${e.status}`}
            className="flex flex-col gap-1 rounded-axos border border-borda bg-cartao p-4 no-underline hover:bg-destaque"
          >
            <span className="text-xs font-medium text-suave">{e.rotulo}</span>
            <span className={`text-[32px] leading-tight font-semibold tabular-nums ${e.ouro ? "text-ouro" : "text-texto"}`}>
              {numero(m.funil[e.chave])}
            </span>
            <span className="text-xs text-suave">{e.base ? `${taxa(m.funil[e.chave], m.funil[e.base])} ${e.sobre}` : `nos últimos ${dias} dias`}</span>
          </Link>
        ))}
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-3">
        <Cartao titulo="Atividade por dia" className="lg:col-span-2">
          <GraficoAtividade dias={m.dias} />
        </Cartao>
        <Cartao titulo="Saúde do número" acao={<Link to="/verificacoes" className="text-xs font-semibold text-ouro">Ver todas</Link>}>
          {saude.length ? (
            <ul className="m-0 list-none p-0">
              {saude.map((i) => (
                <LinhaVerificacao key={i.id} item={i} compacta />
              ))}
            </ul>
          ) : (
            <p className="m-0 text-suave">As verificações ainda não chegaram. Confira se o backend está ligado.</p>
          )}
        </Cartao>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Cartao
          titulo={`Precisa de você (${m.precisaDeVoce.length})`}
          acao={<Link to={`/conversas?produto=${p.slug}`} className="text-xs font-semibold text-ouro">Abrir conversas</Link>}
        >
          {m.precisaDeVoce.length ? (
            <ul className="m-0 flex list-none flex-col p-0">
              {m.precisaDeVoce.slice(0, 5).map((c) => (
                <li key={c.id}>
                  <Link
                    to={`/conversas?produto=${p.slug}&conversa=${c.id}`}
                    className="flex min-h-11 items-center justify-between gap-3 border-b border-borda py-2 no-underline last:border-b-0 hover:bg-destaque"
                  >
                    <span className="flex flex-col">
                      <span className="font-semibold">{c.nome ?? "Sem nome"}</span>
                      <span className="text-xs text-suave">{c.empresa ?? "Empresa não informada"}</span>
                    </span>
                    {c.ultima_mensagem_em && <span className="text-xs text-suave">{haQuanto(c.ultima_mensagem_em)}</span>}
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="m-0 text-suave">Nenhuma conversa esperando você.</p>
          )}
        </Cartao>
        <Cartao titulo="Custo de IA">
          <dl className="m-0 grid grid-cols-2 gap-4">
            <div className="flex flex-col gap-0.5">
              <dt className="text-xs font-medium text-suave">Últimos {dias} dias</dt>
              <dd className="m-0 text-2xl font-semibold tabular-nums">{reais(m.custoPeriodo)}</dd>
            </div>
            <div className="flex flex-col gap-0.5">
              <dt className="text-xs font-medium text-suave">No mês</dt>
              <dd className="m-0 text-2xl font-semibold tabular-nums">{reais(m.custoMes)}</dd>
            </div>
            <div className="col-span-2 flex flex-col gap-0.5">
              <dt className="text-xs font-medium text-suave">Por lead abordado no período</dt>
              <dd className="m-0 tabular-nums">{m.funil.enviados ? reais(m.custoPeriodo / m.funil.enviados) : "–"}</dd>
            </div>
          </dl>
          <p className="m-0 text-xs text-suave">{textoCotacao()} A Anthropic cobra em dólar.</p>
        </Cartao>
      </div>
    </>
  );
}
