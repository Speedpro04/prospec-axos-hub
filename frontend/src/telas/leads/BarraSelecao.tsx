import { ArrowRightLeft, Download, ListPlus, ListX, X } from "lucide-react";
import { useState } from "react";
import { Botao } from "../../componentes/ui/Botao";
import { STATUS_MOVIVEIS, type CampanhaLeads, type Lead } from "../../dados/leads";
import type { AcaoLote } from "../../lib/api";
import { infoProduto } from "../../lib/produtos";

interface Props {
  selecionados: Lead[];
  campanhas: CampanhaLeads[];
  ocupado: boolean;
  executar: (acao: AcaoLote, campanhaId?: string) => Promise<boolean>;
  exportar: () => void;
  limpar: () => void;
}

const icone = (I: typeof X) => <I size={16} strokeWidth={1.5} aria-hidden="true" />;
const leads = (n: number) => (n === 1 ? "1 lead" : `${n} leads`);

export function BarraSelecao({ selecionados, campanhas, ocupado, executar, exportar, limpar }: Props) {
  const [pendente, setPendente] = useState<"mover" | "fila" | null>(null);
  const [destino, setDestino] = useState("");
  const moviveis = selecionados.filter((l) => STATUS_MOVIVEIS.includes(l.status)).length;
  const naFila = selecionados.filter((l) => l.status === "na_fila").length;
  const novos = selecionados.filter((l) => l.status === "novo").length;

  const rodar = async (acao: AcaoLote, campanhaId?: string) => {
    if (await executar(acao, campanhaId)) setPendente(null);
  };

  return (
    <section aria-label="Ações nos leads selecionados" className="flex flex-col gap-3 rounded-axos border border-ouro bg-cartao p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="mr-2 text-sm font-semibold">Selecionados ({selecionados.length})</span>
        <Botao onClick={() => setPendente(pendente === "mover" ? null : "mover")} aria-expanded={pendente === "mover"} icone={icone(ArrowRightLeft)}>
          Mover de campanha
        </Botao>
        <Botao onClick={() => setPendente(pendente === "fila" ? null : "fila")} aria-expanded={pendente === "fila"} disabled={!novos} icone={icone(ListPlus)}>
          Colocar na fila{novos ? ` (${novos})` : ""}
        </Botao>
        <Botao onClick={() => rodar("tirar_da_fila")} disabled={!naFila || ocupado} icone={icone(ListX)}>
          Tirar da fila{naFila ? ` (${naFila})` : ""}
        </Botao>
        <Botao onClick={exportar} icone={icone(Download)}>
          Exportar CSV
        </Botao>
        <Botao variante="fantasma" onClick={limpar} icone={icone(X)}>
          Limpar seleção
        </Botao>
      </div>

      {pendente === "mover" && (
        <form
          className="flex flex-col gap-3 border-t border-borda pt-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (destino) void rodar("mover", destino);
          }}
        >
          <p className="m-0 text-sm text-suave">
            Só lead novo ou na fila muda de campanha: {moviveis} de {selecionados.length}. Quem já foi abordado continua no número do
            produto em que a conversa começou.
          </p>
          <div className="flex flex-wrap items-end gap-2">
            <label className="flex min-w-64 flex-col gap-1 text-xs font-medium text-suave">
              Campanha de destino
              <select
                value={destino}
                onChange={(e) => setDestino(e.target.value)}
                required
                className="min-h-11 rounded-axos border border-borda bg-fundo px-3 text-sm text-texto"
              >
                <option value="">Escolha a campanha</option>
                {campanhas.map((c) => (
                  <option key={c.id} value={c.id}>
                    {infoProduto(c.produto).nome} · {c.nome}
                    {c.ativa ? "" : " (pausada)"}
                  </option>
                ))}
              </select>
            </label>
            <Botao type="submit" variante="principal" disabled={!destino || !moviveis || ocupado}>
              {ocupado ? "Movendo" : `Mover ${leads(moviveis)}`}
            </Botao>
            <Botao variante="fantasma" onClick={() => setPendente(null)}>
              Cancelar
            </Botao>
          </div>
        </form>
      )}

      {pendente === "fila" && (
        <div className="flex flex-col gap-3 border-t border-borda pt-3">
          <p className="m-0 text-sm">
            Colocar {leads(novos)} na fila? A IA começa a abordar no horário da campanha, respeitando o limite diário e o modo de teste.
          </p>
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={() => rodar("colocar_na_fila")} disabled={ocupado}>
              {ocupado ? "Colocando" : "Colocar na fila"}
            </Botao>
            <Botao variante="fantasma" onClick={() => setPendente(null)}>
              Cancelar
            </Botao>
          </div>
        </div>
      )}
    </section>
  );
}
