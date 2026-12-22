import { MessagesSquare } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { ErroCarga, EstadoVazio } from "../../componentes/ui/Estados";
import { filtrar, type Aba, type Filtro, type FiltroEtapa, type StatusLead } from "../../dados/conversas";
import { acoesConversa, assinarConversas, carregarConversas, carregarDetalhe } from "../../dados/fonte";
import { infoProduto, produtoPorSlug } from "../../lib/produtos";
import { useCarga } from "../../lib/useCarga";
import { useLargura } from "../../lib/useLargura";
import { marcarVista } from "../../lib/vistas";
import { Chat, type Acoes } from "./Chat";
import { FichaLead } from "./FichaLead";
import { ListaConversas } from "./ListaConversas";

const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function Conversas() {
  const [params, setParams] = useSearchParams();
  const produto = produtoPorSlug(params.get("produto"))?.id ?? "todos";
  const selecionadaId = params.get("conversa");
  const [aba, setAba] = useState<Aba>("todas");
  const [etapa, setEtapa] = useState<FiltroEtapa>("todas");
  const [busca, setBusca] = useState("");
  const filtro: Filtro = { aba, etapa, produto, busca };

  const telaLarga = useLargura(1024);
  const cabeFicha = useLargura(1400);
  const [fichaEscolhida, setFichaEscolhida] = useState<boolean | null>(null);
  const fichaAberta = fichaEscolhida ?? cabeFicha;
  const buscaRef = useRef<HTMLInputElement>(null);

  const lista = useCarga(carregarConversas, []);
  const todas = lista.dados;
  const visiveis = useMemo(
    () => (todas ? filtrar(todas, { aba, etapa, produto, busca }) : []),
    [todas, aba, etapa, produto, busca],
  );
  const selecionada = todas?.find((c) => c.id === selecionadaId) ?? null;

  const detalhe = useCarga(async () => {
    if (!selecionada) return null;
    return { id: selecionada.id, dados: await carregarDetalhe(selecionada.id, selecionada.lead.id) };
  }, [selecionada?.id]);
  const detalheAtual = detalhe.dados && detalhe.dados.id === selecionada?.id ? detalhe.dados.dados : null;

  // --- seleção e filtros na URL (produto e conversa vêm também de links das Medições) ---
  const mudarParametro = useCallback(
    (nome: string, valor: string | null, substituir = true) =>
      setParams(
        (atual) => {
          const novo = new URLSearchParams(atual);
          if (valor) novo.set(nome, valor);
          else novo.delete(nome);
          return novo;
        },
        { replace: substituir },
      ),
    [setParams],
  );
  const selecionar = useCallback(
    (id: string | null) => mudarParametro("conversa", id, telaLarga), // no celular, "voltar" do aparelho volta para a lista
    [mudarParametro, telaLarga],
  );
  const mudarFiltro = (f: Partial<Filtro>) => {
    if (f.aba) setAba(f.aba);
    if (f.etapa) setEtapa(f.etapa);
    if (f.busca !== undefined) setBusca(f.busca);
    if (f.produto) mudarParametro("produto", f.produto === "todos" ? null : infoProduto(f.produto).slug);
  };

  // --- "não lida": abrir a conversa marca como vista ---
  const [, setVistas] = useState(0);
  useEffect(() => {
    if (!selecionada) return;
    marcarVista(selecionada.id, selecionada.ultima_entrada_em);
    setVistas((v) => v + 1);
  }, [selecionada?.id, selecionada?.ultima_entrada_em]); // eslint-disable-line react-hooks/exhaustive-deps

  // --- tempo real ---
  const selecionadaRef = useRef(selecionada);
  selecionadaRef.current = selecionada;
  const recarregarLista = lista.recarregar;
  const recarregarDetalhe = detalhe.recarregar;
  useEffect(() => {
    let espera: ReturnType<typeof setTimeout> | undefined;
    const desligar = assinarConversas((m) => {
      clearTimeout(espera);
      espera = setTimeout(recarregarLista, 400);
      const s = selecionadaRef.current;
      if (!s) return;
      const daAberta =
        (m.tabela === "mensagens" && m.linha.conversa_id === s.id) ||
        (m.tabela === "conversas" && m.linha.id === s.id) ||
        (m.tabela === "leads" && m.linha.id === s.lead.id);
      if (daAberta) recarregarDetalhe();
    });
    return () => {
      clearTimeout(espera);
      desligar();
    };
  }, [recarregarLista, recarregarDetalhe]);

  // --- ações ---
  const [ocupado, setOcupado] = useState(false);
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  useEffect(() => setErroAcao(null), [selecionada?.id]);

  const executar = useCallback(
    async (fn: () => Promise<void>): Promise<boolean> => {
      setOcupado(true);
      setErroAcao(null);
      try {
        await fn();
        return true;
      } catch (e) {
        setErroAcao(erroDe(e));
        return false;
      } finally {
        setOcupado(false);
        recarregarLista();
        recarregarDetalhe();
      }
    },
    [recarregarLista, recarregarDetalhe],
  );

  const acoes: Acoes | null = selecionada
    ? {
        assumir: () => void executar(() => acoesConversa.assumir(selecionada.id)),
        devolver: () => void executar(() => acoesConversa.devolver(selecionada.id)),
        pausar: () => void executar(() => acoesConversa.pausar(selecionada.id)),
        recomecar: () => void executar(() => acoesConversa.recomecar(selecionada.id)),
        marcarPerdido: () => void executar(() => acoesConversa.alterarLead(selecionada.lead.id, { status: "perdido" })),
        registrarOptout: () => void executar(() => acoesConversa.alterarLead(selecionada.lead.id, { status: "optout" })),
        responder: (texto) => executar(() => acoesConversa.responder(selecionada.id, texto)),
      }
    : null;

  const leadId = selecionada?.lead.id;
  const alterarStatus = useCallback(
    (status: StatusLead) => (leadId ? executar(() => acoesConversa.alterarLead(leadId, { status })) : Promise.resolve(false)),
    [leadId, executar],
  );
  const salvarObservacao = useCallback(
    async (texto: string) => {
      if (!leadId) return false;
      try {
        await acoesConversa.alterarLead(leadId, { observacao: texto });
        recarregarLista();
        return true;
      } catch {
        return false;
      }
    },
    [leadId, recarregarLista],
  );

  // --- atalhos de teclado (PAINEL.md, seção 8) ---
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const alvo = e.target as HTMLElement | null;
      if (alvo?.closest("input, textarea, select, [contenteditable='true']")) return;
      if (e.key === "/") {
        e.preventDefault();
        buscaRef.current?.focus();
      } else if (e.key === "j" || e.key === "k") {
        const i = visiveis.findIndex((c) => c.id === selecionadaId);
        const proxima = e.key === "j" ? visiveis[Math.min(visiveis.length - 1, i + 1)] : visiveis[Math.max(0, i - 1)];
        if (proxima) selecionar(proxima.id);
      } else if (e.key === "a" && acoes && selecionada && selecionada.modo !== "humano" && selecionada.lead.status !== "optout") {
        acoes.assumir();
      } else if (e.key === "Escape" && fichaAberta && !cabeFicha) {
        setFichaEscolhida(false);
      }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  });

  const ficha = (fecharFicha?: () => void) =>
    selecionada ? (
      <FichaLead
        lead={selecionada.lead}
        eventos={detalheAtual?.eventos ?? null}
        alterarStatus={alterarStatus}
        salvarObservacao={salvarObservacao}
        ocupado={ocupado}
        fechar={fecharFicha}
      />
    ) : null;
  const fichaEmColuna = cabeFicha && fichaAberta && !!selecionada;
  const colunas = fichaEmColuna
    ? "lg:grid-cols-[300px_minmax(0,1fr)] min-[87.5rem]:grid-cols-[320px_minmax(0,1fr)_300px]"
    : "lg:grid-cols-[300px_minmax(0,1fr)] min-[87.5rem]:grid-cols-[320px_minmax(0,1fr)]";

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <header className={`flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 ${selecionada ? "max-lg:hidden" : ""}`}>
        <h1 className="m-0 text-xl font-semibold">Conversas</h1>
        <span className="text-xs text-suave">Meio do funil: respondeu. Final do funil: qualificado ou com call agendada.</span>
      </header>

      {lista.estado === "erro" && !todas ? (
        <ErroCarga mensagem={lista.erro} tentarDeNovo={lista.recarregar} />
      ) : (
        <div className={`grid min-h-0 flex-1 grid-rows-1 overflow-hidden rounded-axos border border-borda bg-cartao ${colunas}`}>
          <div className={`flex min-h-0 flex-col border-borda lg:border-r ${selecionada ? "max-lg:hidden" : ""}`}>
            <ListaConversas
              todas={todas}
              visiveis={visiveis}
              filtro={filtro}
              mudarFiltro={mudarFiltro}
              selecionada={selecionadaId}
              aoSelecionar={selecionar}
              carregando={lista.estado === "carregando"}
              buscaRef={buscaRef}
            />
          </div>

          <div className={`min-h-0 ${selecionada ? "" : "max-lg:hidden"}`}>
            {selecionada && acoes ? (
              <Chat
                conversa={selecionada}
                detalhe={detalheAtual}
                erroDetalhe={detalhe.estado === "erro" ? detalhe.erro : null}
                recarregarDetalhe={detalhe.recarregar}
                acoes={acoes}
                ocupado={ocupado}
                erroAcao={erroAcao}
                voltar={() => selecionar(null)}
                alternarFicha={() => setFichaEscolhida(!fichaAberta)}
                fichaAberta={fichaAberta}
              />
            ) : (
              <div className="flex h-full items-center justify-center bg-fundo p-6">
                <EstadoVazio
                  icone={<MessagesSquare size={28} strokeWidth={1.5} />}
                  titulo="Escolha uma conversa na lista"
                  texto="Atalhos: / busca, J e K passam de conversa, A assume a conversa aberta."
                />
              </div>
            )}
          </div>

          {fichaEmColuna && <div className="min-h-0 border-l border-borda">{ficha()}</div>}
        </div>
      )}

      {!cabeFicha && fichaAberta && selecionada && (
        <div className="fixed inset-0 z-40 flex justify-end">
          <button type="button" aria-label="Fechar a ficha" className="grow bg-fundo/80" onClick={() => setFichaEscolhida(false)} />
          <div className="h-full w-[min(360px,100%)] border-l border-borda shadow-xl">{ficha(() => setFichaEscolhida(false))}</div>
        </div>
      )}
    </div>
  );
}
