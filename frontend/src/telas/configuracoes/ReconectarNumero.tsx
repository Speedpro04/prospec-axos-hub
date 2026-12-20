/** QR code para reconectar um número na Evolution. Consulta o estado a cada 3 s até conectar. */
import { CircleCheck } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Botao } from "../../componentes/ui/Botao";
import type { QrConexao } from "../../dados/configuracoes";
import { acoesConfiguracoes } from "../../dados/fonte";
import { infoProduto, type Produto } from "../../lib/produtos";

const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function ReconectarNumero({ instancia, produto, conectou, fechar }: { instancia: string; produto: Produto; conectou: () => void; fechar: () => void }) {
  const [qr, setQr] = useState<QrConexao | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [pedindo, setPedindo] = useState(false);
  const [restam, setRestam] = useState(0);
  const [conectado, setConectado] = useState(false);
  const vivo = useRef(true);
  const nome = infoProduto(produto).nome;

  const pedir = useCallback(async () => {
    setPedindo(true);
    setErro(null);
    try {
      const r = await acoesConfiguracoes.conectar(instancia);
      if (!vivo.current) return;
      setQr(r);
      setRestam(r.validade_seg);
    } catch (e) {
      if (vivo.current) setErro(erroDe(e));
    } finally {
      if (vivo.current) setPedindo(false);
    }
  }, [instancia]);

  useEffect(() => {
    vivo.current = true;
    void pedir();
    return () => {
      vivo.current = false;
    };
  }, [pedir]);

  // contagem do QR e consulta do estado
  useEffect(() => {
    if (!qr || conectado) return;
    const relogio = setInterval(() => setRestam((s) => Math.max(0, s - 1)), 1000);
    const consulta = setInterval(async () => {
      try {
        const r = await acoesConfiguracoes.estadoNumero(instancia);
        if (vivo.current && r.estado === "open") {
          setConectado(true);
          conectou();
        }
      } catch {
        // sem resposta agora: tenta na próxima volta
      }
    }, 3000);
    return () => {
      clearInterval(relogio);
      clearInterval(consulta);
    };
  }, [qr, conectado, instancia, conectou]);

  if (conectado) {
    return (
      <div className="flex flex-col items-start gap-4">
        <p role="status" className="m-0 flex items-center gap-2">
          <CircleCheck size={20} strokeWidth={1.5} aria-hidden="true" className="text-sucesso" />
          Número do {nome} conectado. As campanhas dele voltam a enviar no horário.
        </p>
        <Botao variante="principal" onClick={fechar}>
          Fechar
        </Botao>
      </div>
    );
  }

  const vencido = qr !== null && restam === 0;
  return (
    <div className="flex flex-col gap-4">
      <ol className="m-0 flex flex-col gap-1 pl-5 text-sm">
        <li>No celular com o chip do {nome}, abra o WhatsApp.</li>
        <li>Toque em Mais opções (ou Configurações) e depois em Dispositivos conectados.</li>
        <li>Toque em Conectar dispositivo e aponte a câmera para o QR code.</li>
      </ol>

      <div className="flex flex-col items-center gap-3">
        {qr?.qr && !vencido ? (
          <img src={qr.qr} alt={`QR code para conectar o número do ${nome}`} width={240} height={240} className="size-60 rounded-axos bg-white p-2" />
        ) : (
          <div role="status" className="flex size-60 items-center justify-center rounded-axos border border-dashed border-borda p-4 text-center text-sm text-suave">
            {pedindo ? "Pedindo o QR code à Evolution..." : vencido ? "Este QR code venceu." : erro ? "Sem QR code." : ""}
          </div>
        )}
        {qr && !vencido && <span className="text-xs text-suave tabular-nums">Vale por mais {restam} s. A tela confere sozinha quando conectar.</span>}
        {qr?.codigo && !vencido && (
          <span className="text-xs text-suave">
            Ou, em Conectar com número de telefone, use o código <strong className="font-semibold text-texto tracking-wider">{qr.codigo}</strong>
          </span>
        )}
      </div>

      {erro && (
        <p role="alert" className="m-0 rounded-axos border border-perigo px-3 py-2 text-sm">
          {erro}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {(vencido || erro) && (
          <Botao variante="principal" onClick={() => void pedir()} disabled={pedindo}>
            Gerar outro QR code
          </Botao>
        )}
        <Botao variante="fantasma" onClick={fechar}>
          Fechar
        </Botao>
      </div>
    </div>
  );
}
