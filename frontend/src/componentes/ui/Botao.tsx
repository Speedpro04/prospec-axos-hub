import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link, type LinkProps } from "react-router";

type Variante = "principal" | "secundario" | "fantasma";

const VARIANTES: Record<Variante, string> = {
  principal: "bg-ouro text-navy font-semibold hover:brightness-110",
  secundario: "border border-borda text-texto hover:bg-destaque",
  fantasma: "text-suave hover:text-texto hover:bg-destaque",
};

export function classeBotao(variante: Variante = "secundario", extra = ""): string {
  return [
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-axos px-4 text-sm font-medium",
    "transition-colors disabled:cursor-not-allowed disabled:opacity-50",
    VARIANTES[variante],
    extra,
  ].join(" ");
}

interface PropsBotao extends ButtonHTMLAttributes<HTMLButtonElement> {
  variante?: Variante;
  icone?: ReactNode;
}

export function Botao({ variante, icone, className = "", children, type = "button", ...resto }: PropsBotao) {
  return (
    <button type={type} className={classeBotao(variante, className)} {...resto}>
      {icone}
      {children}
    </button>
  );
}

interface PropsBotaoLink extends LinkProps {
  variante?: Variante;
  icone?: ReactNode;
}

export function BotaoLink({ variante, icone, className = "", children, ...resto }: PropsBotaoLink) {
  return (
    <Link className={classeBotao(variante, className)} {...resto}>
      {icone}
      {children}
    </Link>
  );
}
