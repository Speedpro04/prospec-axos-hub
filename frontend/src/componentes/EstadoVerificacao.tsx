import { CircleCheck, CircleX, Info, TriangleAlert } from "lucide-react";
import { Link } from "react-router";
import type { EstadoItem, ItemVerificacao } from "../dados/verificacoes";

export const ESTADOS: Record<EstadoItem, { Icone: typeof Info; cor: string; rotulo: string }> = {
  ok: { Icone: CircleCheck, cor: "text-sucesso", rotulo: "Em ordem" },
  atencao: { Icone: TriangleAlert, cor: "text-ouro", rotulo: "Pede atenção" },
  falha: { Icone: CircleX, cor: "text-perigo", rotulo: "Com falha" },
  info: { Icone: Info, cor: "text-suave", rotulo: "Informação" },
};

/** Uma linha de checagem: ícone + título + detalhe + estado por extenso (nunca só a cor). */
export function LinhaVerificacao({ item, compacta = false }: { item: ItemVerificacao; compacta?: boolean }) {
  const { Icone, cor, rotulo } = ESTADOS[item.estado];
  return (
    <li className="flex gap-3 border-b border-borda py-3 last:border-b-0">
      <Icone size={18} strokeWidth={1.5} aria-hidden="true" className={`mt-0.5 shrink-0 ${cor}`} />
      <div className="flex min-w-0 grow flex-col gap-0.5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-3">
          <span className="font-semibold">{item.titulo}</span>
          {!compacta && <span className={`text-xs font-medium ${item.estado === "falha" ? "text-texto" : cor}`}>{rotulo}</span>}
        </div>
        <span className="text-suave">
          {compacta && <span className="sr-only">{rotulo}. </span>}
          {item.detalhe}
        </span>
        {item.acao && !compacta && (
          <Link to={item.acao.destino} className="min-h-11 content-center self-start text-sm font-semibold text-ouro hover:underline">
            {item.acao.rotulo}
          </Link>
        )}
      </div>
    </li>
  );
}
