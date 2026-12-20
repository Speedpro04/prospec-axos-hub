import type { ReactNode } from "react";

export function Cabecalho({ titulo, sobre, direita }: { titulo: string; sobre?: ReactNode; direita?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="flex flex-col gap-1">
        {sobre && <span className="text-xs font-medium text-suave">{sobre}</span>}
        <h1 className="m-0 text-xl font-semibold">{titulo}</h1>
      </div>
      {direita && <div className="flex flex-wrap items-center gap-3">{direita}</div>}
    </header>
  );
}
