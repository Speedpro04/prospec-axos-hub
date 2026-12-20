import { Etiqueta } from "../../componentes/ui/Etiqueta";
import { ROTULO_STATUS, type StatusLead } from "../../dados/conversas";
import { TOM_DO_STATUS } from "../../dados/leads";

/** Neutros em contorno, respondeu e qualificado em texto claro, agendado em verde, perdido e opt-out em vermelho discreto. */
export function EtiquetaStatus({ status }: { status: StatusLead }) {
  const tom = TOM_DO_STATUS[status];
  return (
    <Etiqueta tom={tom} ponto={tom === "sucesso"}>
      {ROTULO_STATUS[status]}
    </Etiqueta>
  );
}
