import type { ReactNode } from "react";

type Tom = "neutra" | "clara" | "sucesso" | "perigo" | "ouro";

// O vermelho não tem contraste AA como texto no grafite: a etiqueta de perigo usa texto claro e ponto vermelho.
const TONS: Record<Tom, string> = {
  neutra: "border-borda text-suave",
  clara: "border-borda text-texto",
  sucesso: "border-sucesso text-sucesso",
  perigo: "border-perigo text-texto",
  ouro: "border-ouro text-ouro",
};

const PONTO: Record<Tom, string> = {
  neutra: "bg-suave",
  clara: "bg-texto",
  sucesso: "bg-sucesso",
  perigo: "bg-perigo",
  ouro: "bg-ouro",
};

export function Etiqueta({ tom = "neutra", ponto = false, children }: { tom?: Tom; ponto?: boolean; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-axos border px-2 py-0.5 text-xs font-medium ${TONS[tom]}`}>
      {(ponto || tom === "perigo") && <span aria-hidden="true" className={`size-1.5 rounded-full ${PONTO[tom]}`} />}
      {children}
    </span>
  );
}
