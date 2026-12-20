import { Eye, EyeOff } from "lucide-react";
import { useState, type ReactNode } from "react";

export const classeCampo =
  "min-h-11 w-full rounded-axos border border-borda bg-fundo px-3 text-texto placeholder:text-suave";

interface Props {
  rotulo: string;
  valor: string;
  aoMudar: (v: string) => void;
  autoComplete: "current-password" | "new-password";
  ajuda?: string;
}

/** Campo de senha com o botão de mostrar e esconder. */
export function CampoSenha({ rotulo, valor, aoMudar, autoComplete, ajuda }: Props) {
  const [visivel, setVisivel] = useState(false);
  return (
    <label className="flex flex-col gap-1.5 text-sm font-medium">
      {rotulo}
      <span className="relative flex">
        <input
          type={visivel ? "text" : "password"}
          autoComplete={autoComplete}
          required
          value={valor}
          onChange={(e) => aoMudar(e.target.value)}
          className={`${classeCampo} pr-12`}
        />
        <button
          type="button"
          onClick={() => setVisivel((v) => !v)}
          aria-label={visivel ? "Esconder senha" : "Mostrar senha"}
          aria-pressed={visivel}
          className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-suave hover:text-texto"
        >
          {visivel ? <EyeOff size={18} strokeWidth={1.5} aria-hidden="true" /> : <Eye size={18} strokeWidth={1.5} aria-hidden="true" />}
        </button>
      </span>
      {ajuda && <span className="text-xs font-normal text-suave">{ajuda}</span>}
    </label>
  );
}

export function MensagemErro({ texto }: { texto: string }) {
  return (
    <p role="alert" className="m-0 flex items-start gap-2 text-sm">
      <span aria-hidden="true" className="mt-1.5 size-2 shrink-0 rounded-full bg-perigo" />
      {texto}
    </p>
  );
}

/** Moldura das telas de acesso (login e senha nova). */
export function TelaAcesso({ children, rodape }: { children: ReactNode; rodape?: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 px-4 py-12">
      <main className="flex w-full max-w-[400px] flex-col gap-6 rounded-axos border border-borda bg-cartao px-8 py-10">
        {children}
      </main>
      {rodape && <p className="m-0 max-w-[400px] text-center text-xs text-suave">{rodape}</p>}
    </div>
  );
}
