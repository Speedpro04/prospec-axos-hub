import { Search, Upload, Users, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { classeCampo } from "../../componentes/CampoSenha";
import { Botao } from "../../componentes/ui/Botao";
import { Cabecalho } from "../../componentes/ui/Cabecalho";
import { Dialogo } from "../../componentes/ui/Dialogo";
import { ErroCarga, Esqueleto, EstadoVazio } from "../../componentes/ui/Estados";
import { ROTULO_STATUS, type StatusLead } from "../../dados/conversas";
import { acoesLeads, assinarConversas, carregarCampanhasDeLeads, carregarLeads } from "../../dados/fonte";
import {
  cidadesDe,
  exportarLinhas,
  FILTRO_INICIAL,
  filtrarLeads,
  ORDEM_INICIAL,
  ordenarLeads,
  POR_PAGINA,
  STATUS_DO_FUNIL,
  type Coluna,
  type FiltroLeads,
  type Lead,
  type Ordem,
} from "../../dados/leads";
import type { AcaoLote, ResultadoLote } from "../../lib/api";
import { baixarArquivo, escreverCsv } from "../../lib/csv";
import { numero } from "../../lib/formato";
import { PRODUTOS, produtoPorSlug, type Produto } from "../../lib/produtos";
import { useCarga } from "../../lib/useCarga";
import { useLargura } from "../../lib/useLargura";
import { BarraSelecao } from "./BarraSelecao";
import { FichaRapida } from "./FichaRapida";
import { ImportarLeads } from "./ImportarLeads";
import { TabelaLeads } from "./TabelaLeads";

const classeSelect = "min-h-11 w-full rounded-axos border border-borda bg-fundo px-3 text-sm text-texto";
const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));
const leads = (n: number) => (n === 1 ? "1 lead" : `${numero(n)} leads`);

const FEITO: Record<AcaoLote, (n: number) => string> = {
  mover: (n) => `${leads(n)} ${n === 1 ? "mudou" : "mudaram"} de campanha.`,
  colocar_na_fila: (n) => `${leads(n)} ${n === 1 ? "entrou" : "entraram"} na fila.`,
  tirar_da_fila: (n) => `${leads(n)} ${n === 1 ? "saiu" : "saíram"} da fila.`,
};
const FICOU: Record<AcaoLote, (n: number) => string> = {
  mover: (n) => (n === 1 ? "já foi abordado" : "já foram abordados"),
  colocar_na_fila: (n) => (n === 1 ? "não estava como novo" : "não estavam como novos"),
  tirar_da_fila: (n) => (n === 1 ? "não estava na fila" : "não estavam na fila"),
};

function textoLote(acao: AcaoLote, r: ResultadoLote): string {
  const ficou = r.ignorados ? ` ${leads(r.ignorados)} ${r.ignorados === 1 ? "ficou" : "ficaram"} de fora porque ${FICOU[acao](r.ignorados)}.` : "";
  return FEITO[acao](r.alterados) + ficou;
}

function lerFiltro(params: URLSearchParams): FiltroLeads {
  const status = params.get("status") as StatusLead | null;
  return {
    busca: params.get("busca") ?? "",
    status: status && STATUS_DO_FUNIL.includes(status) ? status : "todos",
    campanha: params.get("campanha") ?? "todas",
    cidade: params.get("cidade") ?? "todas",
    produto: produtoPorSlug(params.get("produto"))?.id ?? "todos",
  };
}

export function Leads() {
  const [params, setParams] = useSearchParams();
  const navegar = useNavigate();
  const filtro = lerFiltro(params);
  const [ordem, setOrdem] = useState<Ordem>(ORDEM_INICIAL);
  const [pagina, setPagina] = useState(1);
  const [selecionados, setSelecionados] = useState<Set<string>>(new Set());
  const [aviso, setAviso] = useState<{ texto: string; erro?: boolean } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [fichaId, setFichaId] = useState<string | null>(null);
  const [importando, setImportando] = useState(false);
  const telaLarga = useLargura(1024);

  const lista = useCarga(carregarLeads, []);
  const campanhas = useCarga(carregarCampanhasDeLeads, []);
  const todos = lista.dados;
  const recarregar = lista.recarregar;

  // lead mudou no banco (IA, worker, outra aba): recarrega sem piscar a tela
  const espera = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => {
    const parar = assinarConversas((m) => {
      if (m.tabela !== "leads") return;
      clearTimeout(espera.current);
      espera.current = setTimeout(recarregar, 800);
    });
    return () => {
      parar();
      clearTimeout(espera.current);
    };
  }, [recarregar]);

  const filtrados = useMemo(
    () => (todos ? ordenarLeads(filtrarLeads(todos, filtro), ordem) : []),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [todos, ordem, filtro.busca, filtro.status, filtro.campanha, filtro.cidade, filtro.produto],
  );
  const paginas = Math.max(1, Math.ceil(filtrados.length / POR_PAGINA));
  const paginaAtual = Math.min(pagina, paginas);
  const daPagina = filtrados.slice((paginaAtual - 1) * POR_PAGINA, paginaAtual * POR_PAGINA);
  const cidades = useMemo(() => (todos ? cidadesDe(todos) : []), [todos]);
  const listaCampanhas = campanhas.dados ?? [];
  const campanhasDoProduto = listaCampanhas.filter((c) => filtro.produto === "todos" || c.produto === filtro.produto);
  const escolhidos = useMemo(() => (todos ?? []).filter((l) => selecionados.has(l.id)), [todos, selecionados]);
  const ficha = todos?.find((l) => l.id === fichaId) ?? null;
  const filtrando = JSON.stringify(filtro) !== JSON.stringify(FILTRO_INICIAL);

  const mudarFiltro = (mudanca: Partial<FiltroLeads>) => {
    const novo = { ...filtro, ...mudanca };
    // campanha de outro produto não combina com o produto escolhido
    if (mudanca.produto && novo.campanha !== "todas") {
      const c = listaCampanhas.find((x) => x.id === novo.campanha);
      if (c && mudanca.produto !== "todos" && c.produto !== mudanca.produto) novo.campanha = "todas";
    }
    const p = new URLSearchParams();
    if (novo.busca) p.set("busca", novo.busca);
    if (novo.produto !== "todos") p.set("produto", PRODUTOS.find((x) => x.id === novo.produto)!.slug);
    if (novo.status !== "todos") p.set("status", novo.status);
    if (novo.campanha !== "todas") p.set("campanha", novo.campanha);
    if (novo.cidade !== "todas") p.set("cidade", novo.cidade);
    setParams(p, { replace: true });
    setPagina(1);
    setSelecionados(new Set());
    setAviso(null);
  };

  const ordenar = (coluna: Coluna) =>
    setOrdem((o) => (o.coluna === coluna ? { coluna, crescente: !o.crescente } : { coluna, crescente: coluna !== "ultimo" && coluna !== "score" }));

  const alternar = (id: string) =>
    setSelecionados((s) => {
      const novo = new Set(s);
      if (novo.has(id)) novo.delete(id);
      else novo.add(id);
      return novo;
    });

  const alternarPagina = (marcar: boolean) =>
    setSelecionados((s) => {
      const novo = new Set(s);
      for (const l of daPagina) {
        if (marcar) novo.add(l.id);
        else novo.delete(l.id);
      }
      return novo;
    });

  const abrir = (l: Lead) => (l.conversa_id ? navegar(`/conversas?conversa=${encodeURIComponent(l.conversa_id)}`) : setFichaId(l.id));

  const executar = useCallback(
    async (ids: string[], acao: AcaoLote, campanhaId?: string): Promise<boolean> => {
      setOcupado(true);
      setAviso(null);
      try {
        const r = await acoesLeads.emLote(ids, acao, campanhaId);
        setAviso({ texto: textoLote(acao, r) });
        setSelecionados(new Set());
        recarregar();
        return true;
      } catch (e) {
        setAviso({ texto: erroDe(e), erro: true });
        return false;
      } finally {
        setOcupado(false);
      }
    },
    [recarregar],
  );

  const exportar = () => {
    const dia = new Date().toLocaleDateString("sv-SE", { timeZone: "America/Sao_Paulo" });
    baixarArquivo(`leads-${dia}.csv`, escreverCsv(exportarLinhas(escolhidos)));
  };

  const aoImportar = (campanhaId: string, naFila: boolean) => {
    setImportando(false);
    mudarFiltro({ ...FILTRO_INICIAL, campanha: campanhaId, status: naFila ? "na_fila" : "novo" });
    recarregar();
  };

  const vazioTotal = todos && todos.length === 0;

  return (
    <>
      <Cabecalho
        titulo="Leads"
        direita={
          <Botao variante="principal" onClick={() => setImportando(true)} icone={<Upload size={16} strokeWidth={1.5} aria-hidden="true" />}>
            Importar CSV
          </Botao>
        }
      />

      {!vazioTotal && (
        <section aria-label="Filtros" className="flex flex-wrap items-end gap-3">
          <label className="relative flex min-w-56 grow basis-64 flex-col gap-1 text-xs font-medium text-suave">
            Buscar
            <Search size={16} strokeWidth={1.5} aria-hidden="true" className="pointer-events-none absolute bottom-3.5 left-3 text-suave" />
            <input
              type="search"
              value={filtro.busca}
              onChange={(e) => mudarFiltro({ busca: e.target.value })}
              placeholder="Nome, empresa, cidade ou telefone"
              className={`${classeCampo} pl-9 text-sm`}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-suave max-md:grow max-md:basis-36">
            Produto
            <select value={filtro.produto} onChange={(e) => mudarFiltro({ produto: e.target.value as Produto | "todos" })} className={classeSelect}>
              <option value="todos">Os dois produtos</option>
              {PRODUTOS.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nome}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-suave max-md:grow max-md:basis-36">
            Status
            <select value={filtro.status} onChange={(e) => mudarFiltro({ status: e.target.value as StatusLead | "todos" })} className={classeSelect}>
              <option value="todos">Todos</option>
              {STATUS_DO_FUNIL.map((s) => (
                <option key={s} value={s}>
                  {ROTULO_STATUS[s]}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-suave max-md:grow max-md:basis-36">
            Campanha
            <select value={filtro.campanha} onChange={(e) => mudarFiltro({ campanha: e.target.value })} className={`${classeSelect} md:max-w-64`}>
              <option value="todas">Todas</option>
              {campanhasDoProduto.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nome}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-suave max-md:grow max-md:basis-36">
            Cidade
            <select value={filtro.cidade} onChange={(e) => mudarFiltro({ cidade: e.target.value })} className={`${classeSelect} md:max-w-56`}>
              <option value="todas">Todas</option>
              {cidades.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
          {filtrando && (
            <Botao variante="fantasma" onClick={() => mudarFiltro(FILTRO_INICIAL)}>
              Limpar filtros
            </Botao>
          )}
        </section>
      )}

      {lista.estado === "erro" && !todos ? (
        <ErroCarga mensagem={lista.erro} tentarDeNovo={recarregar} />
      ) : !todos ? (
        <div role="status" aria-label="Carregando leads" className="flex flex-col gap-2">
          {Array.from({ length: 6 }, (_, i) => (
            <Esqueleto key={i} className="h-14" />
          ))}
        </div>
      ) : vazioTotal ? (
        <EstadoVazio
          icone={<Users size={28} strokeWidth={1.5} />}
          titulo="Nenhum lead ainda"
          texto="Importe uma planilha CSV com nome e telefone. O sistema confere telefone, repetidos e opt-out antes de gravar."
          acao={
            <Botao variante="principal" onClick={() => setImportando(true)} icone={<Upload size={16} strokeWidth={1.5} aria-hidden="true" />}>
              Importar CSV
            </Botao>
          }
        />
      ) : filtrados.length === 0 ? (
        <EstadoVazio
          icone={<Search size={28} strokeWidth={1.5} />}
          titulo="Nenhum lead com esses filtros"
          acao={<Botao onClick={() => mudarFiltro(FILTRO_INICIAL)}>Limpar filtros</Botao>}
        />
      ) : (
        <section aria-label="Lista de leads" className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-suave">
            <span>
              {leads(filtrados.length)}
              {paginas > 1 && ` · mostrando ${numero((paginaAtual - 1) * POR_PAGINA + 1)} a ${numero(Math.min(paginaAtual * POR_PAGINA, filtrados.length))}`}
            </span>
            {daPagina.every((l) => selecionados.has(l.id)) && filtrados.length > daPagina.length && selecionados.size < filtrados.length && (
              <button
                type="button"
                onClick={() => setSelecionados(new Set(filtrados.map((l) => l.id)))}
                className="min-h-11 rounded-axos px-2 text-ouro hover:underline"
              >
                Selecionar os {leads(filtrados.length)} filtrados
              </button>
            )}
          </div>

          <div className="overflow-x-auto rounded-axos border border-borda bg-cartao">
            <TabelaLeads
              leads={daPagina}
              selecionados={selecionados}
              alternar={alternar}
              alternarPagina={alternarPagina}
              ordem={ordem}
              ordenar={ordenar}
              abrir={abrir}
              telaLarga={telaLarga}
            />
          </div>

          {paginas > 1 && (
            <nav aria-label="Páginas" className="flex items-center justify-between gap-3">
              <Botao onClick={() => setPagina(paginaAtual - 1)} disabled={paginaAtual === 1}>
                Anterior
              </Botao>
              <span className="text-sm text-suave">
                Página {paginaAtual} de {paginas}
              </span>
              <Botao onClick={() => setPagina(paginaAtual + 1)} disabled={paginaAtual === paginas}>
                Próxima
              </Botao>
            </nav>
          )}
        </section>
      )}

      {/* presa no pé da tela: aparecer não empurra as linhas (o próximo clique não cai no lead errado),
          e o resultado da ação aparece onde o Marcos clicou */}
      <div aria-live="polite" className="sticky bottom-3 z-10 flex flex-col gap-2 empty:hidden max-md:bottom-17">
        {aviso && (
          <div
            role={aviso.erro ? "alert" : undefined}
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
        {escolhidos.length > 0 && (
          <BarraSelecao
            selecionados={escolhidos}
            campanhas={listaCampanhas}
            ocupado={ocupado}
            executar={(acao, campanhaId) => executar([...selecionados], acao, campanhaId)}
            exportar={exportar}
            limpar={() => setSelecionados(new Set())}
          />
        )}
      </div>

      <Dialogo aberto={!!ficha} fechar={() => setFichaId(null)} titulo={ficha ? ficha.nome?.trim() || "Lead sem nome" : ""}>
        {ficha && (
          <FichaRapida
            lead={ficha}
            ocupado={ocupado}
            executar={async (acao) => {
              const ok = await executar([ficha.id], acao);
              if (ok) setFichaId(null);
              return ok;
            }}
          />
        )}
      </Dialogo>

      <Dialogo aberto={importando} fechar={() => setImportando(false)} titulo="Importar leads" largura="max-w-3xl" fecharFora={false}>
        <ImportarLeads
          campanhas={listaCampanhas}
          campanhaInicial={filtro.campanha !== "todas" ? filtro.campanha : undefined}
          produtoInicial={filtro.produto !== "todos" ? filtro.produto : undefined}
          concluir={aoImportar}
        />
      </Dialogo>
    </>
  );
}
