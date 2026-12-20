import { Hammer } from "lucide-react";
import { Cabecalho } from "../componentes/ui/Cabecalho";
import { EstadoVazio } from "../componentes/ui/Estados";

export function EmConstrucao({ titulo, oQueVem }: { titulo: string; oQueVem: string }) {
  return (
    <>
      <Cabecalho titulo={titulo} />
      <EstadoVazio
        icone={<Hammer size={28} strokeWidth={1.5} />}
        titulo="Esta tela entra na próxima etapa do painel"
        texto={oQueVem}
      />
    </>
  );
}
