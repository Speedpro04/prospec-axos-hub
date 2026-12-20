import { AlertTriangle, Inbox, RotateCw } from "lucide-react";
import type { ReactNode } from "react";
import { Botao } from "./Botao";

export function EstadoVazio({ titulo, texto, acao, icone }: { titulo: string; texto?: string; acao?: ReactNode; icone?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-axos border border-dashed border-borda px-6 py-12 text-center">
      <span className="text-suave" aria-hidden="true">
        {icone ?? <Inbox size={28} strokeWidth={1.5} />}
      </span>
      <p className="m-0 font-semibold">{titulo}</p>
      {texto && <p className="m-0 max-w-md text-suave">{texto}</p>}
      {acao}
    </div>
  );
}

export function ErroCarga({ mensagem, tentarDeNovo }: { mensagem: string; tentarDeNovo: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-axos border border-perigo bg-cartao p-5">
      <p className="m-0 flex items-center gap-2 font-semibold">
        <AlertTriangle size={18} strokeWidth={1.5} className="text-perigo" aria-hidden="true" />
        Não deu para carregar
      </p>
      <p className="m-0 text-suave">{mensagem}</p>
      <Botao onClick={tentarDeNovo} icone={<RotateCw size={16} strokeWidth={1.5} aria-hidden="true" />}>
        Tentar de novo
      </Botao>
    </div>
  );
}

export function Esqueleto({ className = "" }: { className?: string }) {
  return <div aria-hidden="true" className={`animate-pulse rounded-axos bg-destaque ${className}`} />;
}

export function CarregandoTela({ rotulo }: { rotulo: string }) {
  return (
    <div role="status" aria-label={rotulo} className="flex flex-col gap-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <Esqueleto className="h-64" />
        <Esqueleto className="h-64" />
      </div>
      <Esqueleto className="h-40" />
    </div>
  );
}
