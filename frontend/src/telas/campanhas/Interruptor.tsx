import { useState } from "react";
import { Botao } from "../../componentes/ui/Botao";
import { Dialogo } from "../../componentes/ui/Dialogo";

interface Props {
  ativa: boolean;
  nome: string;
  /** devolve null se deu certo, ou a explicação do erro (mostrada dentro da confirmação) */
  mudar: (ativa: boolean) => Promise<string | null>;
  /** motivo para não deixar ativar agora (pausar sempre pode) */
  bloqueioAtivar?: string;
}

/** Liga e desliga a campanha. Ligar pede confirmação; pausar é na hora (é o freio). */
export function Interruptor({ ativa, nome, mudar, bloqueioAtivar }: Props) {
  const [confirmando, setConfirmando] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const aplicar = async (nova: boolean) => {
    setOcupado(true);
    setErro(null);
    const falha = await mudar(nova);
    setOcupado(false);
    if (falha === null) setConfirmando(false);
    else if (nova) setErro(falha);
  };
  const fechar = () => {
    setConfirmando(false);
    setErro(null);
  };

  const travado = ocupado || (!ativa && !!bloqueioAtivar);
  return (
    <>
      <button
        type="button"
        role="switch"
        aria-checked={ativa}
        aria-label={`Campanha ${nome}`}
        title={!ativa && bloqueioAtivar ? bloqueioAtivar : undefined}
        disabled={travado}
        onClick={() => (ativa ? void aplicar(false) : setConfirmando(true))}
        className="inline-flex min-h-11 items-center gap-2 rounded-axos px-2 text-sm disabled:cursor-not-allowed disabled:opacity-50 hover:bg-destaque"
      >
        <span
          aria-hidden="true"
          className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-axos border transition-colors ${
            ativa ? "border-sucesso bg-sucesso/25" : "border-borda bg-fundo"
          }`}
        >
          <span
            className={`absolute size-4 rounded-axos transition-transform ${ativa ? "translate-x-6 bg-sucesso" : "translate-x-1 bg-suave"}`}
          />
        </span>
        <span className={ativa ? "text-texto" : "text-suave"}>{ocupado ? (ativa ? "Pausando" : "Ativando") : ativa ? "Ativa" : "Pausada"}</span>
      </button>

      <Dialogo aberto={confirmando} fechar={fechar} titulo={`Ativar ${nome}?`}>
        <div className="flex flex-col gap-4">
          <p className="m-0">
            Com leads na fila, a IA começa a abordar no horário da campanha, respeitando o limite do dia. No modo de teste, só os números
            liberados recebem mensagem.
          </p>
          {erro && (
            <p role="alert" className="m-0 rounded-axos border border-perigo px-3 py-2 text-sm">
              {erro}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={() => void aplicar(true)} disabled={ocupado}>
              {ocupado ? "Ativando" : "Ativar campanha"}
            </Botao>
            <Botao variante="fantasma" onClick={fechar}>
              {erro ? "Fechar" : "Cancelar"}
            </Botao>
          </div>
        </div>
      </Dialogo>
    </>
  );
}
