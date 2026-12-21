import { Pickaxe } from "lucide-react";
import { ErroCarga, EstadoVazio, Esqueleto } from "../../componentes/ui/Estados";
import { Etiqueta } from "../../componentes/ui/Etiqueta";
import { nomeEstado, nomeFonte, situacaoRodada, textoDescartes, type RodadaGarimpo } from "../../dados/garimpo";
import { diaCurto, diaDe, hora, numero, reais } from "../../lib/formato";
import { infoProduto } from "../../lib/produtos";
import type { Carga } from "../../lib/useCarga";

const quando = (d: string) => `${diaCurto(diaDe(d))} ${hora(d)}`;

export function Historico({ carga }: { carga: Carga<RodadaGarimpo[]> & { recarregar: () => void } }) {
  if (carga.estado === "erro" && !carga.dados) return <ErroCarga mensagem={carga.erro} tentarDeNovo={carga.recarregar} />;
  if (!carga.dados) return <Esqueleto className="h-48" />;
  if (!carga.dados.length) {
    return (
      <EstadoVazio
        icone={<Pickaxe size={28} strokeWidth={1.5} />}
        titulo="Nenhuma rodada ainda"
        texto="Ligue o garimpo de um produto ou use Rodar agora. Cada rodada aparece aqui com o que encontrou e o que ficou de fora."
      />
    );
  }

  return (
    <div className="overflow-x-auto rounded-axos border border-borda bg-cartao">
      <table className="w-full min-w-[68rem] border-collapse text-sm">
        <caption className="sr-only">Rodadas recentes do garimpo, da mais nova para a mais antiga</caption>
        <thead>
          <tr className="border-b border-borda text-left text-xs text-suave">
            <th scope="col" className="px-4 py-3 font-medium">Quando</th>
            <th scope="col" className="px-4 py-3 font-medium">Produto</th>
            <th scope="col" className="px-4 py-3 font-medium">Estado</th>
            <th scope="col" className="px-4 py-3 text-right font-medium">Buscas no Google</th>
            <th scope="col" className="px-4 py-3 text-right font-medium">Encontradas</th>
            <th scope="col" className="px-4 py-3 text-right font-medium">Novos leads</th>
            <th scope="col" className="min-w-64 px-4 py-3 font-medium">Ficaram de fora</th>
            <th scope="col" className="px-4 py-3 text-right font-medium">IA</th>
            <th scope="col" className="px-4 py-3 font-medium">Situação</th>
          </tr>
        </thead>
        <tbody>
          {carga.dados.map((r) => {
            const s = situacaoRodada(r);
            return (
              <tr key={r.id} className="border-b border-borda align-top last:border-b-0">
                <td className="px-4 py-3 whitespace-nowrap tabular-nums">
                  {quando(r.iniciada_em)}
                  <span className="block text-xs text-suave">{r.origem === "painel" ? "Pelo painel" : "Automática"}</span>
                </td>
                <td className="px-4 py-3 whitespace-nowrap">{infoProduto(r.produto).nome}</td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {nomeEstado(r.uf)}
                  <span className="block text-xs text-suave">{nomeFonte(r.fonte)}</span>
                </td>
                <td className="px-4 py-3 text-right tabular-nums">
                  {r.fonte === "cnpj" ? (
                    <>
                      <span aria-hidden="true">-</span>
                      <span className="sr-only">Não usa o Google</span>
                    </>
                  ) : (
                    numero(r.buscas)
                  )}
                </td>
                <td className="px-4 py-3 text-right tabular-nums">{numero(r.encontradas)}</td>
                <td className="px-4 py-3 text-right font-semibold tabular-nums">{numero(r.novos)}</td>
                <td className="px-4 py-3 text-suave">{r.terminada_em ? textoDescartes(r) : "..."}</td>
                <td className="px-4 py-3 text-right whitespace-nowrap tabular-nums">{reais(r.custo_ia_usd)}</td>
                <td className="px-4 py-3">
                  <Etiqueta tom={s.tom} ponto={s.tom !== "neutra"}>
                    {s.rotulo}
                  </Etiqueta>
                  {r.erro && <span className="mt-1 block max-w-64 text-xs text-suave">{r.erro}</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
