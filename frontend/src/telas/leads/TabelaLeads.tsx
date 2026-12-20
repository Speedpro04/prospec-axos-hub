import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import { useEffect, useRef } from "react";
import { cidadeDe, type Coluna, type Lead, type Ordem } from "../../dados/leads";
import { haQuanto } from "../../lib/formato";
import { infoProduto } from "../../lib/produtos";
import { telefoneLegivel } from "../../lib/telefone";
import { EtiquetaStatus } from "./EtiquetaStatus";

interface Props {
  leads: Lead[];
  selecionados: Set<string>;
  alternar: (id: string) => void;
  alternarPagina: (marcar: boolean) => void;
  ordem: Ordem;
  ordenar: (coluna: Coluna) => void;
  abrir: (lead: Lead) => void;
  telaLarga: boolean;
}

const COLUNAS: { coluna: Coluna; rotulo: string; classe?: string }[] = [
  { coluna: "nome", rotulo: "Nome" },
  { coluna: "empresa", rotulo: "Empresa" },
  { coluna: "cidade", rotulo: "Cidade" },
  { coluna: "status", rotulo: "Status" },
  { coluna: "score", rotulo: "Score", classe: "text-right" },
  { coluna: "ultimo", rotulo: "Último contato", classe: "text-right" },
];

const nomeDe = (l: Lead) => l.nome?.trim() || telefoneLegivel(l.telefone);
const quando = (l: Lead) => (l.ultimo ? haQuanto(l.ultimo) : "—");

function Marcador({ marcado, aoMudar, rotulo, misto = false }: { marcado: boolean; aoMudar: () => void; rotulo: string; misto?: boolean }) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = misto;
  }, [misto]);
  // o rótulo inteiro é o alvo de toque (44px), não só a caixinha
  return (
    <label className="flex min-h-11 min-w-11 cursor-pointer items-center justify-center" onClick={(e) => e.stopPropagation()}>
      <input ref={ref} type="checkbox" checked={marcado} onChange={aoMudar} aria-label={rotulo} className="size-4 cursor-pointer accent-ouro" />
    </label>
  );
}

export function TabelaLeads({ leads, selecionados, alternar, alternarPagina, ordem, ordenar, abrir, telaLarga }: Props) {
  const marcadosNaPagina = leads.filter((l) => selecionados.has(l.id)).length;
  const todosMarcados = leads.length > 0 && marcadosNaPagina === leads.length;

  if (!telaLarga) {
    return (
      <ul className="m-0 flex list-none flex-col divide-y divide-borda p-0">
        {leads.map((l) => (
          <li key={l.id} className="flex items-stretch gap-1">
            <Marcador marcado={selecionados.has(l.id)} aoMudar={() => alternar(l.id)} rotulo={`Selecionar ${nomeDe(l)}`} />
            <button
              type="button"
              onClick={() => abrir(l)}
              className="flex min-w-0 grow flex-col gap-1 py-3 pr-4 text-left hover:bg-destaque"
            >
              <span className="flex items-baseline justify-between gap-3">
                <span className="truncate font-medium">{nomeDe(l)}</span>
                <span className="shrink-0 text-xs text-suave">{quando(l)}</span>
              </span>
              <span className="truncate text-xs text-suave">
                {[l.empresa, cidadeDe(l)].filter(Boolean).join(" · ") || telefoneLegivel(l.telefone)}
              </span>
              <span className="flex flex-wrap items-center gap-2">
                <EtiquetaStatus status={l.status} />
                {l.score !== null && <span className="text-xs text-suave">score {l.score}</span>}
              </span>
            </button>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <table className="w-full border-collapse text-sm">
      <caption className="sr-only">Leads. Clique no nome para abrir a conversa ou a ficha.</caption>
      <thead>
        <tr className="border-b border-borda text-left text-xs text-suave">
          <th scope="col" className="w-11 px-1">
            <Marcador
              marcado={todosMarcados}
              misto={marcadosNaPagina > 0 && !todosMarcados}
              aoMudar={() => alternarPagina(!todosMarcados)}
              rotulo="Selecionar todos desta página"
            />
          </th>
          {COLUNAS.map((c) => {
            const ativa = ordem.coluna === c.coluna;
            const Icone = !ativa ? ChevronsUpDown : ordem.crescente ? ArrowUp : ArrowDown;
            return (
              <th
                key={c.coluna}
                scope="col"
                aria-sort={ativa ? (ordem.crescente ? "ascending" : "descending") : "none"}
                className={`px-2 font-medium ${c.classe ?? ""}`}
              >
                <button
                  type="button"
                  onClick={() => ordenar(c.coluna)}
                  className={`inline-flex min-h-11 items-center gap-1 rounded-axos px-1 hover:text-texto ${ativa ? "text-texto" : ""}`}
                >
                  {c.rotulo}
                  <Icone size={14} strokeWidth={1.5} aria-hidden="true" className={ativa ? "text-ouro" : ""} />
                </button>
              </th>
            );
          })}
        </tr>
      </thead>
      <tbody>
        {leads.map((l) => {
          const marcado = selecionados.has(l.id);
          return (
            <tr
              key={l.id}
              onClick={() => abrir(l)}
              className={`cursor-pointer border-b border-borda last:border-b-0 hover:bg-destaque ${marcado ? "bg-destaque" : ""}`}
            >
              <td className="px-1">
                <Marcador marcado={marcado} aoMudar={() => alternar(l.id)} rotulo={`Selecionar ${nomeDe(l)}`} />
              </td>
              <td className="max-w-56 px-3 py-2">
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    abrir(l);
                  }}
                  className="block max-w-full truncate text-left font-medium hover:underline"
                >
                  {nomeDe(l)}
                </button>
                <span className="block text-xs text-suave">{telefoneLegivel(l.telefone)}</span>
              </td>
              <td className="max-w-56 px-3 py-2">
                <span className="block truncate">{l.empresa ?? "—"}</span>
                <span className="block truncate text-xs text-suave">
                  {l.produto ? infoProduto(l.produto).nome : ""}
                  {l.campanha ? ` · ${l.campanha}` : ""}
                </span>
              </td>
              <td className="px-3 py-2 whitespace-nowrap">{cidadeDe(l) || "—"}</td>
              <td className="px-3 py-2">
                <EtiquetaStatus status={l.status} />
              </td>
              <td className="px-3 py-2 text-right tabular-nums">{l.score ?? "—"}</td>
              <td className="px-3 py-2 text-right whitespace-nowrap text-suave" title={l.ultimo ? new Date(l.ultimo).toLocaleString("pt-BR") : undefined}>
                {quando(l)}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
