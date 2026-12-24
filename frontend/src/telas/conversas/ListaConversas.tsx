import { Search } from "lucide-react";
import { useState, type RefObject } from "react";
import { Botao } from "../../componentes/ui/Botao";
import { EstadoVazio, Esqueleto } from "../../componentes/ui/Estados";
import {
  anexoDe,
  contarEtapas,
  etapaDe,
  iaDigitando,
  nomeDoLead,
  ultimaAtual,
  type Aba,
  type Filtro,
  type FiltroEtapa,
  type ResumoConversa,
} from "../../dados/conversas";
import { haQuanto } from "../../lib/formato";
import { infoProduto, PRODUTOS, type Produto } from "../../lib/produtos";
import { naoLida } from "../../lib/vistas";
import { EtiquetaEtapa, EtiquetaModo } from "./Etiquetas";

const POR_PAGINA = 30;

const ABAS: { id: Aba; rotulo: string }[] = [
  { id: "todas", rotulo: "Todas" },
  { id: "voce", rotulo: "Você" },
  { id: "ia", rotulo: "IA" },
  { id: "encerradas", rotulo: "Encerradas" },
];

const ETAPAS: { id: FiltroEtapa; rotulo: string; titulo: string }[] = [
  { id: "todas", rotulo: "Todas", titulo: "Todas as etapas" },
  { id: "topo", rotulo: "Topo", titulo: "Topo do funil: abordado, ainda sem resposta" },
  { id: "meio", rotulo: "Meio", titulo: "Meio do funil: respondeu, em qualificação" },
  { id: "final", rotulo: "Final", titulo: "Final do funil: qualificado ou com call agendada" },
];

interface Props {
  todas: ResumoConversa[] | undefined;
  visiveis: ResumoConversa[];
  filtro: Filtro;
  mudarFiltro: (f: Partial<Filtro>) => void;
  selecionada: string | null;
  aoSelecionar: (id: string) => void;
  carregando: boolean;
  buscaRef: RefObject<HTMLInputElement | null>;
}

function trecho(c: ResumoConversa): string {
  if (iaDigitando(c)) return "IA digitando…";
  const u = ultimaAtual(c);
  if (!u) return c.ultima ? "Recomeçada, sem mensagens ainda" : "Sem mensagens ainda";
  const quem = u.autor === "ia" ? "IA: " : u.autor === "humano" ? "Você: " : "";
  return quem + (anexoDe(u.texto) ?? u.texto);
}

function ItemConversa({ c, ativa, aoSelecionar }: { c: ResumoConversa; ativa: boolean; aoSelecionar: () => void }) {
  const lida = !naoLida(c.id, c.ultima_entrada_em);
  const nome = nomeDoLead(c.lead);
  return (
    <li>
      <button
        type="button"
        onClick={aoSelecionar}
        aria-current={ativa ? "true" : undefined}
        className={`flex w-full flex-col gap-1.5 border-b border-borda px-4 py-3 text-left transition-colors ${
          ativa ? "bg-destaque shadow-[inset_3px_0_0_var(--axos-color-gold)]" : "hover:bg-destaque"
        }`}
      >
        <span className="flex items-center gap-2">
          {!lida && <span aria-label="Mensagem nova" className="size-2 shrink-0 rounded-full bg-ouro" />}
          <span className={`min-w-0 grow truncate ${lida ? "font-medium" : "font-semibold"}`}>{nome}</span>
          <span className="shrink-0 text-xs text-suave">{c.ultima_mensagem_em ? haQuanto(c.ultima_mensagem_em) : ""}</span>
        </span>
        <span className="truncate text-xs text-suave">
          {[c.lead.empresa, c.lead.produto ? infoProduto(c.lead.produto).nome : null].filter(Boolean).join(" · ")}
        </span>
        <span className={`line-clamp-1 text-[13px] ${lida ? "text-suave" : "text-texto"}`}>{trecho(c)}</span>
        <span className="flex flex-wrap gap-1.5">
          <EtiquetaModo modo={c.modo} />
          <EtiquetaEtapa etapa={etapaDe(c.lead.status)} />
        </span>
      </button>
    </li>
  );
}

export function ListaConversas({ todas, visiveis, filtro, mudarFiltro, selecionada, aoSelecionar, carregando, buscaRef }: Props) {
  const [limite, setLimite] = useState(POR_PAGINA);
  const contagem = contarEtapas(todas ?? [], filtro);
  const filtrando = filtro.busca.trim() !== "" || filtro.aba !== "todas" || filtro.etapa !== "todas" || filtro.produto !== "todos";
  const mudar = (f: Partial<Filtro>) => {
    setLimite(POR_PAGINA);
    mudarFiltro(f);
  };

  return (
    <div className="flex min-h-0 flex-col max-lg:overflow-y-auto">
      <div className="flex flex-col gap-3 border-b border-borda p-4">
        <label className="relative flex">
          <span className="sr-only">Buscar conversas</span>
          <Search size={16} strokeWidth={1.5} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-suave" />
          <input
            ref={buscaRef}
            type="search"
            value={filtro.busca}
            onChange={(e) => mudar({ busca: e.target.value })}
            placeholder="Nome, empresa ou telefone"
            className="min-h-11 w-full rounded-axos border border-borda bg-fundo pr-3 pl-9 text-texto placeholder:text-suave"
          />
        </label>

        <label className="flex flex-col gap-1 text-xs font-medium text-suave">
          Produto
          <select
            value={filtro.produto}
            onChange={(e) => mudar({ produto: e.target.value as Produto | "todos" })}
            className="min-h-11 rounded-axos border border-borda bg-fundo px-3 text-sm text-texto"
          >
            <option value="todos">Os dois produtos</option>
            {PRODUTOS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
        </label>

        <div role="group" aria-label="Situação da conversa" className="flex gap-1 rounded-axos bg-fundo p-1">
          {ABAS.map((a) => (
            <button
              key={a.id}
              type="button"
              aria-pressed={filtro.aba === a.id}
              onClick={() => mudar({ aba: a.id })}
              className={`min-h-11 grow basis-auto rounded-axos px-2 text-xs whitespace-nowrap ${
                filtro.aba === a.id ? "bg-destaque font-semibold text-texto" : "font-medium text-suave hover:text-texto"
              }`}
            >
              {a.rotulo}
            </button>
          ))}
        </div>

        {filtro.aba !== "encerradas" && (
          <div role="group" aria-label="Etapa do funil" className="flex flex-col gap-1">
            <span className="text-xs font-medium text-suave">Etapa do funil</span>
            <div className="grid grid-cols-4 gap-1">
              {ETAPAS.map((e) => {
                const ativa = filtro.etapa === e.id;
                return (
                  <button
                    key={e.id}
                    type="button"
                    title={e.titulo}
                    aria-pressed={ativa}
                    onClick={() => mudar({ etapa: e.id })}
                    className={`flex min-h-11 flex-col items-center justify-center rounded-axos border text-xs leading-tight ${
                      ativa ? "border-ouro font-semibold text-texto" : "border-borda font-medium text-suave hover:text-texto"
                    }`}
                  >
                    {e.rotulo}
                    <span className={`tabular-nums ${ativa ? "text-ouro" : ""}`}>{contagem[e.id]}</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      <div className="grow lg:min-h-0 lg:overflow-y-auto">
        {!todas && carregando ? (
          <div role="status" aria-label="Carregando conversas" className="flex flex-col gap-3 p-4">
            {[0, 1, 2, 3, 4].map((i) => (
              <Esqueleto key={i} className="h-20" />
            ))}
          </div>
        ) : todas && todas.length === 0 ? (
          <div className="p-4">
            <EstadoVazio titulo="Nenhuma conversa ainda" texto="As conversas aparecem aqui quando o agente começar a abordar os leads." />
          </div>
        ) : visiveis.length === 0 ? (
          <div className="p-4">
            <EstadoVazio
              titulo="Nenhuma conversa neste filtro"
              acao={
                filtrando && (
                  <Botao onClick={() => mudar({ busca: "", aba: "todas", etapa: "todas", produto: "todos" })}>Limpar filtros</Botao>
                )
              }
            />
          </div>
        ) : (
          <>
            <ul aria-label="Conversas" className="m-0 list-none p-0">
              {visiveis.slice(0, limite).map((c) => (
                <ItemConversa key={c.id} c={c} ativa={c.id === selecionada} aoSelecionar={() => aoSelecionar(c.id)} />
              ))}
            </ul>
            {visiveis.length > limite && (
              <div className="p-4">
                <Botao className="w-full" onClick={() => setLimite((l) => l + POR_PAGINA)}>
                  Mostrar mais {Math.min(POR_PAGINA, visiveis.length - limite)}
                </Botao>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
