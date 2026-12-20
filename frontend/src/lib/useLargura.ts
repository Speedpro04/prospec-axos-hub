import { useEffect, useState } from "react";

/** true quando a janela tem pelo menos `px` de largura. */
export function useLargura(px: number): boolean {
  const consulta = `(min-width: ${px}px)`;
  const [casa, setCasa] = useState(() => window.matchMedia(consulta).matches);
  useEffect(() => {
    const mq = window.matchMedia(consulta);
    const mudar = () => setCasa(mq.matches);
    mudar();
    mq.addEventListener("change", mudar);
    return () => mq.removeEventListener("change", mudar);
  }, [consulta]);
  return casa;
}
