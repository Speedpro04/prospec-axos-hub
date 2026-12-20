import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";

interface Props {
  aberto: boolean;
  fechar: () => void;
  titulo: ReactNode;
  children: ReactNode;
  /** classe de largura máxima */
  largura?: string;
  /** clicar fora fecha (desligado em assistentes, para não perder o que foi feito) */
  fecharFora?: boolean;
}

/** Janela modal com o <dialog> nativo: prende o foco, fecha no Esc e devolve o foco ao fechar. */
export function Dialogo({ aberto, fechar, titulo, children, largura = "max-w-lg", fecharFora = true }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const idTitulo = useId();

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (aberto && !d.open) d.showModal();
    if (!aberto && d.open) d.close();
  }, [aberto]);

  return (
    <dialog
      ref={ref}
      aria-labelledby={idTitulo}
      onClose={fechar}
      onClick={(e) => fecharFora && e.target === e.currentTarget && fechar()}
      className={`m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] ${largura} overflow-hidden rounded-axos border border-borda bg-cartao p-0 text-texto backdrop:bg-fundo/80`}
    >
      {aberto && (
        <div className="flex max-h-[calc(100dvh-2rem)] flex-col">
          <header className="flex items-center justify-between gap-3 border-b border-borda py-2 pr-2 pl-5">
            <h2 id={idTitulo} className="m-0 text-base font-semibold">
              {titulo}
            </h2>
            <button
              type="button"
              onClick={fechar}
              aria-label="Fechar"
              className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-axos text-suave hover:bg-destaque hover:text-texto"
            >
              <X size={18} strokeWidth={1.5} aria-hidden="true" />
            </button>
          </header>
          <div className="overflow-y-auto p-5">{children}</div>
        </div>
      )}
    </dialog>
  );
}
