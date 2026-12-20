import { useState, type ReactNode } from "react";
import { Botao } from "../../componentes/ui/Botao";
import { origemLegivel } from "../../dados/garimpo";
import { cidadeDe, type Lead } from "../../dados/leads";
import type { AcaoLote } from "../../lib/api";
import { infoProduto } from "../../lib/produtos";
import { telefoneLegivel } from "../../lib/telefone";
import { EtiquetaStatus } from "./EtiquetaStatus";

function Linha({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-suave">{rotulo}</dt>
      <dd className="m-0 break-words">{children || "—"}</dd>
    </div>
  );
}

/** Lead que ainda não tem conversa: dados e o atalho para pôr ou tirar da fila. */
export function FichaRapida({ lead, ocupado, executar }: { lead: Lead; ocupado: boolean; executar: (acao: AcaoLote) => Promise<boolean> }) {
  const [confirmando, setConfirmando] = useState(false);
  const cadastrado = new Date(lead.criado_em).toLocaleDateString("pt-BR");

  return (
    <div className="flex flex-col gap-5">
      <dl className="m-0 grid gap-4 sm:grid-cols-2">
        <Linha rotulo="Nome">{lead.nome}</Linha>
        <Linha rotulo="Telefone">{telefoneLegivel(lead.telefone)}</Linha>
        <Linha rotulo="Empresa">{lead.empresa}</Linha>
        <Linha rotulo="Cidade">{cidadeDe(lead)}</Linha>
        <Linha rotulo="Campanha">{[lead.produto && infoProduto(lead.produto).nome, lead.campanha].filter(Boolean).join(" · ")}</Linha>
        <Linha rotulo="Status">
          <EtiquetaStatus status={lead.status} />
        </Linha>
        <Linha rotulo="Cadastrado em">{`${cadastrado} · ${origemLegivel(lead.origem)}`}</Linha>
        <Linha rotulo="Observação">{lead.observacao}</Linha>
      </dl>

      <div className="flex flex-col gap-3 border-t border-borda pt-4">
        {lead.status === "novo" && !confirmando && (
          <>
            <p className="m-0 text-sm text-suave">Está só cadastrado. Na fila, a IA aborda no horário da campanha.</p>
            <Botao variante="principal" className="self-start" onClick={() => setConfirmando(true)}>
              Colocar na fila
            </Botao>
          </>
        )}
        {lead.status === "novo" && confirmando && (
          <>
            <p className="m-0 text-sm">Colocar na fila? A IA começa a abordar no horário da campanha, respeitando o limite diário e o modo de teste.</p>
            <div className="flex flex-wrap gap-2">
              <Botao variante="principal" disabled={ocupado} onClick={() => void executar("colocar_na_fila")}>
                {ocupado ? "Colocando" : "Confirmar"}
              </Botao>
              <Botao variante="fantasma" onClick={() => setConfirmando(false)}>
                Cancelar
              </Botao>
            </div>
          </>
        )}
        {lead.status === "na_fila" && (
          <>
            <p className="m-0 text-sm text-suave">Na fila: a IA manda a primeira mensagem no horário da campanha. A conversa aparece em Conversas.</p>
            <Botao className="self-start" disabled={ocupado} onClick={() => void executar("tirar_da_fila")}>
              {ocupado ? "Tirando" : "Tirar da fila"}
            </Botao>
          </>
        )}
        {lead.status !== "novo" && lead.status !== "na_fila" && (
          <p className="m-0 text-sm text-suave">Este lead ainda não tem conversa registrada.</p>
        )}
      </div>
    </div>
  );
}
