import type { ReactNode } from "react";

interface Props {
  titulo?: ReactNode;
  acao?: ReactNode;
  className?: string;
  /** borda dourada (algo pede atenção) ou vermelha (algo falhou) */
  destaque?: "ouro" | "perigo";
  children: ReactNode;
}

const BORDA = { ouro: "border-ouro", perigo: "border-perigo" };

export function Cartao({ titulo, acao, className = "", destaque, children }: Props) {
  return (
    <section
      className={`flex flex-col gap-4 rounded-axos border bg-cartao p-5 ${destaque ? BORDA[destaque] : "border-borda"} ${className}`}
    >
      {(titulo || acao) && (
        <header className="flex flex-wrap items-center justify-between gap-3">
          {titulo && <h2 className="m-0 text-sm font-semibold">{titulo}</h2>}
          {acao}
        </header>
      )}
      {children}
    </section>
  );
}
