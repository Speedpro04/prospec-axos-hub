import { Etiqueta } from "../../componentes/ui/Etiqueta";
import { ROTULO_ETAPA, type Etapa, type Modo } from "../../dados/conversas";

export function EtiquetaModo({ modo }: { modo: Modo }) {
  if (modo === "humano") return <Etiqueta tom="ouro">VOCÊ</Etiqueta>;
  if (modo === "pausada") return <Etiqueta>PAUSADA</Etiqueta>;
  return <Etiqueta>IA</Etiqueta>;
}

/** Meio e final do funil ganham ponto; o final, em verde (perfil confirmado). */
export function EtiquetaEtapa({ etapa }: { etapa: Etapa }) {
  if (etapa === "final") return <Etiqueta tom="sucesso" ponto>{ROTULO_ETAPA.final}</Etiqueta>;
  if (etapa === "meio") return <Etiqueta ponto>{ROTULO_ETAPA.meio}</Etiqueta>;
  return <Etiqueta>{ROTULO_ETAPA[etapa]}</Etiqueta>;
}
