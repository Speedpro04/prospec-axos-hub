import { Plus, X } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { classeCampo } from "../../componentes/CampoSenha";
import { formatarCnae, procurarAtividades, type Atividade } from "../../dados/garimpo";

const TRACO = 1.5;

interface Props {
  id: string;
  selecionados: string[];
  atividades: Atividade[] | null; // null = carregando
  erroCarga: string | null;
  max: number;
  mudar: (codigos: string[]) => void;
  erro?: string;
  ajuda: ReactNode;
}

/** Escolha das atividades (CNAE): as escolhidas em lista, e uma busca por código ou nome para incluir mais. */
export function SeletorCnae({ id, selecionados, atividades, erroCarga, max, mudar, erro, ajuda }: Props) {
  const [busca, setBusca] = useState("");
  const descricao = useMemo(() => new Map((atividades ?? []).map((a) => [a.codigo, a.descricao])), [atividades]);
  const achadas = useMemo(
    () => procurarAtividades(atividades ?? [], busca, 30).filter((a) => !selecionados.includes(a.codigo)).slice(0, 8),
    [atividades, busca, selecionados],
  );
  const cheio = selecionados.length >= max;
  const procurando = busca.trim().length >= 2;

  const incluir = (codigo: string) => {
    if (cheio || selecionados.includes(codigo)) return;
    mudar([...selecionados, codigo]);
    setBusca("");
  };

  return (
    <div className="flex flex-col gap-2">
      <span id={`${id}-rotulo`} className="text-sm font-medium">
        Atividades (CNAE)
      </span>
      {selecionados.length > 0 ? (
        <ul aria-labelledby={`${id}-rotulo`} className="m-0 flex list-none flex-col gap-1.5 p-0">
          {selecionados.map((codigo) => {
            const nome = descricao.get(codigo) ?? (atividades ? "Atividade fora da tabela" : "Carregando o nome");
            return (
              <li key={codigo} className="flex items-center gap-3 rounded-axos border border-borda bg-fundo py-1 pr-1 pl-3">
                <span className="shrink-0 text-sm font-medium tabular-nums">{formatarCnae(codigo)}</span>
                <span className="min-w-0 flex-1 text-sm text-suave">{nome}</span>
                <button
                  type="button"
                  onClick={() => mudar(selecionados.filter((c) => c !== codigo))}
                  aria-label={`Tirar ${formatarCnae(codigo)}, ${nome}`}
                  className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-axos text-suave hover:bg-destaque hover:text-texto"
                >
                  <X size={16} strokeWidth={TRACO} aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="m-0 rounded-axos border border-dashed border-borda px-3 py-2 text-sm text-suave">Nenhuma atividade escolhida.</p>
      )}

      <label htmlFor={`${id}-busca`} className="text-xs font-medium text-suave">
        Incluir atividade
      </label>
      <input
        id={`${id}-busca`}
        type="search"
        value={busca}
        disabled={cheio || (!atividades && !erroCarga)}
        onChange={(e) => setBusca(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && achadas[0]) {
            e.preventDefault();
            incluir(achadas[0].codigo);
          }
        }}
        placeholder={cheio ? `Já são ${max}, o máximo` : atividades ? "Código ou nome, como 7120 ou embarcações" : "Carregando as atividades"}
        aria-invalid={erro ? true : undefined}
        aria-describedby={`${id}-ajuda ${id}-contagem`}
        autoComplete="off"
        className={`${classeCampo} ${erro ? "border-perigo" : ""}`}
      />
      <span id={`${id}-contagem`} aria-live="polite" className="sr-only">
        {procurando ? `${achadas.length} ${achadas.length === 1 ? "atividade encontrada" : "atividades encontradas"}` : ""}
      </span>
      {procurando && (
        <ul className="m-0 flex list-none flex-col gap-1 p-0" aria-label="Atividades encontradas">
          {achadas.length === 0 ? (
            <li className="px-3 py-2 text-sm text-suave">Nenhuma atividade com esse código ou nome.</li>
          ) : (
            achadas.map((a) => (
              <li key={a.codigo}>
                <button
                  type="button"
                  onClick={() => incluir(a.codigo)}
                  className="flex min-h-11 w-full items-center gap-3 rounded-axos border border-borda px-3 py-1.5 text-left text-sm hover:bg-destaque"
                >
                  <Plus size={16} strokeWidth={TRACO} aria-hidden="true" className="shrink-0 text-suave" />
                  <span className="shrink-0 font-medium tabular-nums">{formatarCnae(a.codigo)}</span>
                  <span className="min-w-0 flex-1 text-suave">{a.descricao}</span>
                </button>
              </li>
            ))
          )}
        </ul>
      )}
      <p id={`${id}-ajuda`} className="m-0 text-xs text-suave">
        {erroCarga ? <span className="text-perigo">Não deu para carregar a tabela de atividades: {erroCarga}</span> : erro ? <span className="text-perigo">{erro}</span> : ajuda}
      </p>
    </div>
  );
}
