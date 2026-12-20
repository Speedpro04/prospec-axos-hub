import { Megaphone, Plus, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { BotaoLink } from "../../componentes/ui/Botao";
import { Cabecalho } from "../../componentes/ui/Cabecalho";
import { ErroCarga, Esqueleto, EstadoVazio } from "../../componentes/ui/Estados";
import { DIAS_SEMANA, diaDoTeto, limiteDoDia, textoJanela, type ResumoCampanha } from "../../dados/campanhas";
import { acoesCampanha, carregarCampanhas } from "../../dados/fonte";
import { diaCurto, diaDe, numero, taxa } from "../../lib/formato";
import { PRODUTOS } from "../../lib/produtos";
import { useCarga } from "../../lib/useCarga";
import { Interruptor } from "./Interruptor";

const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));
/** 1 = segunda ... 7 = domingo, como no banco. */
const diaIso = (dia: string) => new Date(`${dia}T12:00:00Z`).getUTCDay() || 7;
const leads = (n: number) => (n === 1 ? "1 lead" : `${numero(n)} leads`);

export function textoAquecimento(c: ResumoCampanha["campanha"], hoje: string): string {
  if (!c.aquecimento) return `Limite fixo de ${c.limite_diario} por dia.`;
  const ate = limiteDoDia(c, hoje);
  if (ate >= c.limite_diario) return `Aquecido: ${c.limite_diario} por dia.`;
  return `Aquecendo: hoje até ${ate} por dia, chega a ${c.limite_diario} em ${diaCurto(diaDoTeto(c)!)}.`;
}

function CartaoCampanha({ r, hoje, mudarAtiva }: { r: ResumoCampanha; hoje: string; mudarAtiva: (ativa: boolean) => Promise<string | null> }) {
  const { campanha: c, numeros: n } = r;
  const limite = limiteDoDia(c, hoje);
  const pct = Math.min(100, (n.enviadosHoje / Math.max(1, limite)) * 100);
  return (
    <article className={`flex flex-col gap-4 rounded-axos border bg-cartao p-5 ${c.ativa ? "border-borda" : "border-borda/70"}`}>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <h3 className="m-0 text-base font-semibold">
            <Link to={`/campanhas/${c.id}`} className="text-texto no-underline hover:underline">
              {c.nome}
            </Link>
          </h3>
          <span className="text-xs text-suave">
            Instância {c.instancia_evolution} · {textoJanela(c)}
          </span>
        </div>
        <Interruptor
          ativa={c.ativa}
          nome={c.nome}
          mudar={mudarAtiva}
          bloqueioAtivar={c.roteiro.trim() ? undefined : "Escreva o roteiro antes de ativar."}
        />
      </header>

      <dl className="m-0 grid grid-cols-3 gap-4">
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Hoje</dt>
          <dd className="m-0 text-sm">
            <strong className="text-lg font-semibold tabular-nums">{n.enviadosHoje}</strong>
            <span className="text-suave"> de {limite} envios</span>
          </dd>
          <dd className="m-0">
            <div
              role="progressbar"
              aria-label={`Envios de hoje: ${n.enviadosHoje} de ${limite}`}
              aria-valuemin={0}
              aria-valuemax={limite}
              aria-valuenow={n.enviadosHoje}
              className="h-1.5 overflow-hidden rounded-axos bg-destaque"
            >
              <div className="h-full rounded-axos bg-ouro" style={{ width: `${pct}%` }} />
            </div>
          </dd>
        </div>
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Na fila</dt>
          <dd className="m-0 text-lg font-semibold tabular-nums">{numero(n.naFila)}</dd>
          {n.novos > 0 && <dd className="m-0 text-xs text-suave">{numero(n.novos)} só cadastrados</dd>}
        </div>
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Resposta</dt>
          <dd className="m-0 text-lg font-semibold tabular-nums">{taxa(n.responderam, n.abordados)}</dd>
          <dd className="m-0 text-xs text-suave">
            {numero(n.responderam)} de {leads(n.abordados)}
          </dd>
        </div>
      </dl>

      <p className="m-0 text-xs text-suave">
        {textoAquecimento(c, hoje)}
        {!c.dias_semana.includes(diaIso(hoje)) && ` Hoje (${DIAS_SEMANA[diaIso(hoje) - 1].nome}) não é dia de envio.`}
      </p>
      {!c.ativa && n.naFila > 0 && (
        <p className="m-0 flex items-center gap-2 text-sm">
          <span aria-hidden="true" className="size-1.5 rounded-full bg-ouro" />
          {leads(n.naFila)} esperando: a campanha está pausada.
        </p>
      )}
      {!c.roteiro.trim() && (
        <p className="m-0 flex items-center gap-2 text-sm">
          <span aria-hidden="true" className="size-1.5 rounded-full bg-ouro" />
          Sem roteiro: escreva antes de ativar.
        </p>
      )}

      <footer className="flex flex-wrap gap-2 border-t border-borda pt-4">
        <BotaoLink to={`/campanhas/${c.id}`}>Editar</BotaoLink>
        <BotaoLink to={`/campanhas/${c.id}?aba=testar`} variante="fantasma">
          Testar roteiro
        </BotaoLink>
        <BotaoLink to={`/leads?campanha=${encodeURIComponent(c.id)}`} variante="fantasma">
          Ver leads
        </BotaoLink>
      </footer>
    </article>
  );
}

export function Campanhas() {
  const lista = useCarga(carregarCampanhas, []);
  const [aviso, setAviso] = useState<{ texto: string; erro?: boolean } | null>(null);
  const hoje = diaDe(new Date());
  const todas = lista.dados;

  const mudarAtiva = (id: string, nome: string) => async (ativa: boolean) => {
    setAviso(null);
    try {
      await acoesCampanha.editar(id, { ativa });
      setAviso({ texto: ativa ? `${nome} ativada.` : `${nome} pausada. Nenhuma abordagem nova sai até ativar de novo.` });
      lista.recarregar();
      return null;
    } catch (e) {
      // ao ativar, o erro aparece na própria confirmação
      if (!ativa) setAviso({ texto: erroDe(e), erro: true });
      return erroDe(e);
    }
  };

  return (
    <>
      <Cabecalho
        titulo="Campanhas"
        direita={
          <BotaoLink to="/campanhas/nova" variante="principal" icone={<Plus size={16} strokeWidth={1.5} aria-hidden="true" />}>
            Nova campanha
          </BotaoLink>
        }
      />

      {aviso && (
        <div
          role={aviso.erro ? "alert" : "status"}
          className={`flex items-center justify-between gap-3 rounded-axos border bg-cartao py-1 pr-1 pl-4 text-sm ${aviso.erro ? "border-perigo" : "border-borda"}`}
        >
          <span>{aviso.texto}</span>
          <button
            type="button"
            onClick={() => setAviso(null)}
            aria-label="Fechar aviso"
            className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-axos text-suave hover:bg-destaque hover:text-texto"
          >
            <X size={16} strokeWidth={1.5} aria-hidden="true" />
          </button>
        </div>
      )}

      {lista.estado === "erro" && !todas ? (
        <ErroCarga mensagem={lista.erro} tentarDeNovo={lista.recarregar} />
      ) : !todas ? (
        <div role="status" aria-label="Carregando campanhas" className="grid gap-4 lg:grid-cols-2">
          <Esqueleto className="h-64" />
          <Esqueleto className="h-64" />
        </div>
      ) : todas.length === 0 ? (
        <EstadoVazio
          icone={<Megaphone size={28} strokeWidth={1.5} />}
          titulo="Nenhuma campanha ainda"
          texto="Cada campanha tem um produto, um número de WhatsApp, o roteiro da IA e as regras de envio. Ela nasce pausada."
          acao={
            <BotaoLink to="/campanhas/nova" variante="principal" icone={<Plus size={16} strokeWidth={1.5} aria-hidden="true" />}>
              Nova campanha
            </BotaoLink>
          }
        />
      ) : (
        PRODUTOS.map((p) => {
          const doProduto = todas.filter((r) => r.campanha.produto === p.id);
          return (
            <section key={p.id} aria-labelledby={`produto-${p.slug}`} className="flex flex-col gap-3">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 id={`produto-${p.slug}`} className="m-0 text-sm font-semibold">
                  {p.nome}
                </h2>
                <span className="text-xs text-suave">{p.perfil}</span>
              </div>
              {doProduto.length === 0 ? (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-axos border border-dashed border-borda p-5">
                  <span className="text-suave">Nenhuma campanha do {p.nome}.</span>
                  <BotaoLink to={`/campanhas/nova?produto=${p.slug}`}>Criar campanha</BotaoLink>
                </div>
              ) : (
                <div className="grid gap-4 lg:grid-cols-2">
                  {doProduto.map((r) => (
                    <CartaoCampanha key={r.campanha.id} r={r} hoje={hoje} mudarAtiva={mudarAtiva(r.campanha.id, r.campanha.nome)} />
                  ))}
                </div>
              )}
            </section>
          );
        })
      )}
    </>
  );
}

