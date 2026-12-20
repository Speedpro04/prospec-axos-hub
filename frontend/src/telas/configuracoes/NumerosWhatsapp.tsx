/** Seção WhatsApp: um cartão por número (instância), o botão Reconectar e o modo de teste. */
import { RefreshCw, Smartphone } from "lucide-react";
import { useCallback, useState } from "react";
import { Botao, BotaoLink } from "../../componentes/ui/Botao";
import { Dialogo } from "../../componentes/ui/Dialogo";
import { ErroCarga, Esqueleto } from "../../componentes/ui/Estados";
import { Etiqueta } from "../../componentes/ui/Etiqueta";
import { useVerificacoes } from "../../estado/verificacoes";
import { textoEstado, type NumeroWhatsapp, type Servidor } from "../../dados/configuracoes";
import { PRODUTOS, infoProduto } from "../../lib/produtos";
import { telefoneLegivel } from "../../lib/telefone";
import type { Carga } from "../../lib/useCarga";
import { ReconectarNumero } from "./ReconectarNumero";

type ComRecarga<T> = Carga<T> & { recarregar: () => void };

function CartaoNumero({ n, reconectar }: { n: NumeroWhatsapp; reconectar: () => void }) {
  const estado = textoEstado(n.estado);
  const esperado = infoProduto(n.produto).perfil;
  return (
    <article className="flex flex-col gap-4 rounded-axos border border-borda bg-cartao p-5">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="m-0 text-base font-semibold">{infoProduto(n.produto).nome}</h3>
        <Etiqueta tom={estado.tom} ponto>
          {estado.rotulo}
        </Etiqueta>
      </header>
      <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
        <dt className="text-suave">Número</dt>
        <dd className="m-0 tabular-nums">{n.numero ? telefoneLegivel(n.numero) : "–"}</dd>
        <dt className="text-suave">Perfil</dt>
        <dd className="m-0">
          {n.perfil ?? "–"}
          {n.perfil && n.perfil !== esperado && <span className="block text-xs text-suave">O combinado é "{esperado}".</span>}
        </dd>
        <dt className="text-suave">Instância</dt>
        <dd className="m-0 break-all">{n.instancia}</dd>
        <dt className="text-suave">Campanhas</dt>
        <dd className="m-0">
          {n.campanhas.join(", ")}
          {!n.ativa && <span className="block text-xs text-suave">Nenhuma ativa agora.</span>}
        </dd>
      </dl>
      {n.erro && <p className="m-0 text-sm text-perigo">{n.erro}</p>}
      {n.estado === "close" && n.ativa && (
        <p className="m-0 flex items-start gap-2 text-sm">
          <span aria-hidden="true" className="mt-1.5 size-1.5 shrink-0 rounded-full bg-ouro" />
          Desconectado, este número não envia nada. Reconecte para as campanhas voltarem a abordar.
        </p>
      )}
      {n.estado !== "open" && n.estado !== "erro" && (
        <div className="border-t border-borda pt-4">
          <Botao variante="principal" onClick={reconectar} icone={<Smartphone size={16} strokeWidth={1.5} aria-hidden="true" />}>
            Reconectar
          </Botao>
        </div>
      )}
    </article>
  );
}

export function NumerosWhatsapp({ numeros, servidor }: { numeros: ComRecarga<NumeroWhatsapp[]>; servidor: ComRecarga<Servidor> }) {
  const [reconectando, setReconectando] = useState<NumeroWhatsapp | null>(null);
  const verificacoes = useVerificacoes();
  const recarregarNumeros = numeros.recarregar;
  const recarregarVerificacoes = verificacoes.recarregar;
  // conectou: atualiza os cartões e o menu (que lê a conexão das Verificações)
  const conectou = useCallback(() => {
    recarregarNumeros();
    recarregarVerificacoes();
  }, [recarregarNumeros, recarregarVerificacoes]);
  const lista = numeros.dados;
  const s = servidor.dados;

  return (
    <>
      {s && (
        <p className={`m-0 rounded-axos border px-4 py-3 text-sm ${s.modo_teste ? "border-ouro/60 bg-destaque" : "border-borda"}`}>
          {s.modo_teste ? (
            <>
              <strong className="font-semibold">Modo de teste ligado:</strong>{" "}
              {s.numeros_permitidos.length ? (
                <>
                  só saem mensagens para {s.numeros_permitidos.length === 1 ? "o número" : "os números"}{" "}
                  {s.numeros_permitidos.map((n, i) => (
                    <span key={n}>
                      {i > 0 && ", "}
                      <span className="whitespace-nowrap tabular-nums">{telefoneLegivel(n)}</span>
                    </span>
                  ))}
                  .
                </>
              ) : (
                "nenhum número está liberado, então nada sai."
              )}{" "}
              Quem define é o servidor (NUMEROS_PERMITIDOS); não muda por aqui.
            </>
          ) : (
            <>
              <strong className="font-semibold">Modo de teste desligado:</strong> as campanhas ativas abordam os leads reais da fila.
            </>
          )}
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm text-suave">Um número por produto. A instância de cada campanha é escolhida na própria campanha.</span>
        <Botao variante="fantasma" onClick={numeros.recarregar} disabled={numeros.estado === "carregando"} icone={<RefreshCw size={16} strokeWidth={1.5} aria-hidden="true" />}>
          {numeros.estado === "carregando" && lista ? "Conferindo" : "Conferir de novo"}
        </Botao>
      </div>

      {numeros.estado === "erro" && !lista ? (
        <ErroCarga mensagem={numeros.erro} tentarDeNovo={numeros.recarregar} />
      ) : !lista ? (
        <div role="status" aria-label="Conferindo os números" className="grid gap-4 lg:grid-cols-2">
          <Esqueleto className="h-56" />
          <Esqueleto className="h-56" />
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {PRODUTOS.map((p) => {
            const doProduto = lista.filter((n) => n.produto === p.id);
            if (!doProduto.length) {
              return (
                <div key={p.id} className="flex flex-col items-start gap-3 rounded-axos border border-dashed border-borda p-5">
                  <h3 className="m-0 text-base font-semibold">{p.nome}</h3>
                  <p className="m-0 text-sm text-suave">Nenhuma campanha do {p.nome} usa um número ainda.</p>
                  <BotaoLink to={`/campanhas/nova?produto=${p.slug}`}>Criar campanha</BotaoLink>
                </div>
              );
            }
            return doProduto.map((n) => <CartaoNumero key={n.instancia} n={n} reconectar={() => setReconectando(n)} />);
          })}
        </div>
      )}

      <Dialogo
        aberto={reconectando !== null}
        fechar={() => setReconectando(null)}
        titulo={reconectando ? `Reconectar o número do ${infoProduto(reconectando.produto).nome}` : ""}
        fecharFora={false}
      >
        {reconectando && (
          <ReconectarNumero
            instancia={reconectando.instancia}
            produto={reconectando.produto}
            conectou={conectou}
            fechar={() => setReconectando(null)}
          />
        )}
      </Dialogo>
    </>
  );
}
