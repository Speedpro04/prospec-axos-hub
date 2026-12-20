/** Opt-out: quem pediu para não receber mais mensagens. Busca e exportação; não dá para tirar ninguém. */
import { Download, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { classeCampo } from "../../componentes/CampoSenha";
import { Botao } from "../../componentes/ui/Botao";
import { ErroCarga, Esqueleto } from "../../componentes/ui/Estados";
import { filtrarOptout, motivoLegivel, type Optout } from "../../dados/configuracoes";
import { baixarArquivo, escreverCsv } from "../../lib/csv";
import { diaDe, hora, numero } from "../../lib/formato";
import { telefoneLegivel } from "../../lib/telefone";
import type { Carga } from "../../lib/useCarga";

const POR_VEZ = 50;
const quando = (d: string) => {
  const [a, m, dia] = diaDe(d).split("-");
  return `${dia}/${m}/${a} ${hora(d)}`;
};

export function ListaOptout({ carga }: { carga: Carga<Optout[]> & { recarregar: () => void } }) {
  const [busca, setBusca] = useState("");
  const [mostrar, setMostrar] = useState(POR_VEZ);
  const todos = carga.dados;
  const filtrados = useMemo(() => (todos ? filtrarOptout(todos, busca) : []), [todos, busca]);

  const exportar = () => {
    const linhas = [["telefone", "motivo", "desde"], ...filtrados.map((o) => [o.telefone, motivoLegivel(o.motivo), quando(o.criado_em)])];
    baixarArquivo(`opt-out-${diaDe(new Date())}.csv`, escreverCsv(linhas));
  };

  if (carga.estado === "erro" && !todos) return <ErroCarga mensagem={carga.erro} tentarDeNovo={carga.recarregar} />;
  if (!todos) return <Esqueleto className="h-48" />;

  return (
    <div className="flex flex-col gap-4 rounded-axos border border-borda bg-cartao p-5">
      <p className="m-0 text-sm text-suave">
        Quem está aqui nunca mais recebe mensagem e não entra de novo pela importação. Não dá para tirar um número pelo painel: pedido de
        exclusão de dados (LGPD) é atendido direto no banco.
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-56 grow flex-col gap-1 text-xs font-medium text-suave sm:max-w-sm">
          Buscar por número ou motivo
          <span className="relative">
            <Search size={16} strokeWidth={1.5} aria-hidden="true" className="absolute top-1/2 left-3 -translate-y-1/2 text-suave" />
            <input
              type="search"
              value={busca}
              onChange={(e) => {
                setBusca(e.target.value);
                setMostrar(POR_VEZ);
              }}
              className={`${classeCampo} pl-9 text-sm`}
            />
          </span>
        </label>
        <Botao onClick={exportar} disabled={!filtrados.length} icone={<Download size={16} strokeWidth={1.5} aria-hidden="true" />}>
          Exportar CSV
        </Botao>
        <span role="status" className="text-sm text-suave sm:ml-auto">
          {busca.trim()
            ? `${numero(filtrados.length)} de ${numero(todos.length)}`
            : todos.length === 1
              ? "1 número em opt-out"
              : `${numero(todos.length)} números em opt-out`}
        </span>
      </div>

      {filtrados.length === 0 ? (
        <p className="m-0 py-6 text-center text-sm text-suave">{todos.length ? "Nenhum número com essa busca." : "Ninguém pediu para sair ainda."}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <caption className="sr-only">Telefones em opt-out</caption>
            <thead>
              <tr className="border-b border-borda text-left text-xs text-suave">
                <th scope="col" className="py-2 pr-4 font-medium">Telefone</th>
                <th scope="col" className="py-2 pr-4 font-medium">Motivo</th>
                <th scope="col" className="py-2 font-medium whitespace-nowrap">Desde</th>
              </tr>
            </thead>
            <tbody>
              {filtrados.slice(0, mostrar).map((o) => (
                <tr key={o.telefone} className="border-b border-borda/60 last:border-0">
                  <td className="py-2.5 pr-4 whitespace-nowrap tabular-nums">{telefoneLegivel(o.telefone)}</td>
                  <td className="py-2.5 pr-4">{motivoLegivel(o.motivo)}</td>
                  <td className="py-2.5 whitespace-nowrap text-suave tabular-nums">{quando(o.criado_em)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {filtrados.length > mostrar && (
        <Botao variante="fantasma" onClick={() => setMostrar((m) => m + POR_VEZ)} className="self-start">
          Mostrar mais ({numero(filtrados.length - mostrar)})
        </Botao>
      )}
    </div>
  );
}
