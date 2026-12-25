import { ArrowLeft, CircleQuestionMark, Ellipsis, ExternalLink, Flag, History, PanelRight, Paperclip, Send } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Botao } from "../../componentes/ui/Botao";
import { ErroCarga, Esqueleto } from "../../componentes/ui/Estados";
import {
  anexoDe,
  conversaAtual,
  etapaDe,
  iaDigitando,
  itensDoChat,
  nomeDoLead,
  type DetalheConversa,
  type ItemChat,
  type Mensagem,
  type ResumoConversa,
} from "../../dados/conversas";
import { diaCurto, diaDaSemana, diaDe, hora } from "../../lib/formato";
import { infoProduto } from "../../lib/produtos";
import { MODO_DEMO } from "../../lib/supabase";
import { EtiquetaEtapa, EtiquetaModo } from "./Etiquetas";

export interface Acoes {
  assumir: () => void;
  devolver: () => void;
  pausar: () => void;
  recomecar: () => void;
  marcarPerdido: () => void;
  registrarOptout: () => void;
  responder: (texto: string) => Promise<boolean>;
}

interface Props {
  conversa: ResumoConversa;
  detalhe: DetalheConversa | null;
  erroDetalhe: string | null;
  recarregarDetalhe: () => void;
  acoes: Acoes;
  ocupado: boolean;
  erroAcao: string | null;
  voltar: () => void;
  alternarFicha: () => void;
  fichaAberta: boolean;
}

const TRACO = 1.5;

function rotuloDia(dia: string): string {
  const hoje = diaDe(new Date());
  const ontem = diaDe(new Date(Date.now() - 86_400_000));
  if (dia === hoje) return "Hoje";
  if (dia === ontem) return "Ontem";
  return `${diaDaSemana(dia)} ${diaCurto(dia)}`;
}

function Balao({ m }: { m: Mensagem }) {
  if (m.autor === "sistema") {
    return <p className="m-0 self-center text-center text-xs text-suave">{m.texto}</p>;
  }
  const doLead = m.autor === "lead";
  const rotulo = m.autor === "ia" ? "IA" : m.autor === "humano" ? "Você" : null;
  const anexo = anexoDe(m.texto);
  return (
    <div className={`flex max-w-[85%] flex-col gap-1 sm:max-w-[75%] ${doLead ? "self-start" : "self-end"}`}>
      <div
        className={`rounded-axos border-2 px-3 py-2 text-base font-medium text-balao-texto whitespace-pre-wrap [overflow-wrap:anywhere] ${
          doLead
            ? "border-balao-contato bg-balao-contato"
            : m.autor === "humano"
              ? "border-ouro bg-balao-agente"
              : "border-balao-agente bg-balao-agente"
        }`}
      >
        {anexo ? (
          <span className="inline-flex items-center gap-2">
            <Paperclip size={14} strokeWidth={TRACO} aria-hidden="true" className="shrink-0" />
            {anexo}
          </span>
        ) : (
          m.texto
        )}
      </div>
      <span className={`flex gap-1.5 text-[11px] text-suave ${doLead ? "" : "justify-end"}`}>
        {rotulo && <span className={m.autor === "humano" ? "font-semibold text-ouro" : "font-semibold"}>{rotulo}</span>}
        <span>{hora(m.criado_em)}</span>
      </span>
    </div>
  );
}

function LinhaEvento({ item }: { item: Extract<ItemChat, { tipo: "evento" }> }) {
  const { texto, evento } = item;
  if (texto.duvida) {
    return (
      <div role="note" className="flex w-full max-w-[85%] items-start gap-2 self-center rounded-axos border border-ouro bg-cartao px-3 py-2">
        <CircleQuestionMark size={18} strokeWidth={TRACO} aria-hidden="true" className="mt-0.5 shrink-0 text-ouro" />
        <div className="flex min-w-0 flex-col gap-1">
          <p className="m-0 text-sm font-semibold text-ouro">Dúvida para você confirmar</p>
          <p className="m-0 text-base [overflow-wrap:anywhere]">{texto.duvida}</p>
          <p className="m-0 text-xs text-suave">
            A IA segue a conversa. Para responder ao contato, clique em Assumir. · {hora(evento.criado_em)}
          </p>
        </div>
      </div>
    );
  }
  const deEtapa = texto.etapa === "meio" || texto.etapa === "final";
  return (
    <p className={`m-0 flex items-center gap-2 self-center text-center text-xs ${deEtapa ? "font-semibold text-ouro" : "text-suave"}`}>
      {deEtapa && <Flag size={13} strokeWidth={TRACO} aria-hidden="true" />}
      <span>
        {texto.texto} · {hora(evento.criado_em)}
      </span>
    </p>
  );
}

function Mensagens({ detalhe, digitando, reiniciadaEm }: { detalhe: DetalheConversa; digitando: boolean; reiniciadaEm: string | null }) {
  // Recomeçada: a tela fica limpa e a conversa de antes só abre no botão (Marcos, 24/12/2026)
  const [verAnterior, setVerAnterior] = useState(false);
  const { atual, anteriores } = conversaAtual(detalhe, reiniciadaEm);
  const atuais = itensDoChat(atual);
  const itens = verAnterior ? itensDoChat(detalhe) : atuais;
  const fim = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    fim.current?.scrollIntoView({ block: "end" });
  }, [atuais.length, digitando]); // abrir a conversa anterior não rola a tela

  return (
    <div className="flex flex-col gap-3 px-4 py-4">
      {anteriores > 0 && (
        <Botao
          className="self-center"
          aria-expanded={verAnterior}
          onClick={() => setVerAnterior((v) => !v)}
          icone={<History size={16} strokeWidth={TRACO} aria-hidden="true" />}
        >
          {verAnterior ? "Ocultar conversa anterior" : `Ver conversa anterior (${anteriores} ${anteriores === 1 ? "mensagem" : "mensagens"})`}
        </Botao>
      )}
      {itens.length === 0 && <p className="m-0 self-center text-sm text-suave">Nenhuma mensagem nesta conversa ainda.</p>}
      {itens.map((item) =>
        item.tipo === "dia" ? (
          <p key={item.chave} className="m-0 flex items-center gap-3 text-xs font-medium text-suave">
            <span aria-hidden="true" className="h-px grow bg-borda" />
            {rotuloDia(item.dia)}
            <span aria-hidden="true" className="h-px grow bg-borda" />
          </p>
        ) : item.tipo === "mensagem" ? (
          <Balao key={item.chave} m={item.mensagem} />
        ) : (
          <LinhaEvento key={item.chave} item={item} />
        ),
      )}
      {digitando && (
        <p role="status" className="m-0 self-end text-xs text-suave">
          IA digitando…
        </p>
      )}
      <div ref={fim} />
    </div>
  );
}

function Menu({ conversa, acoes, ocupado }: { conversa: ResumoConversa; acoes: Acoes; ocupado: boolean }) {
  const [aberto, setAberto] = useState(false);
  const [confirmar, setConfirmar] = useState<null | "optout" | "recomecar">(null);
  const caixa = useRef<HTMLDivElement>(null);
  const status = conversa.lead.status;
  const digitos = conversa.lead.telefone.replace(/\D/g, "");

  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => !caixa.current?.contains(e.target as Node) && fechar();
    const esc = (e: globalThis.KeyboardEvent) => e.key === "Escape" && fechar();
    document.addEventListener("mousedown", fora);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", fora);
      document.removeEventListener("keydown", esc);
    };
  }, [aberto]);

  function fechar() {
    setAberto(false);
    setConfirmar(null);
  }
  const fazer = (fn: () => void) => () => {
    fechar();
    fn();
  };
  const classeItem = "flex min-h-11 w-full items-center gap-2 rounded-axos px-3 text-left text-sm hover:bg-destaque disabled:opacity-50";

  return (
    <div ref={caixa} className="relative">
      <button
        type="button"
        aria-label="Mais ações"
        aria-haspopup="menu"
        aria-expanded={aberto}
        onClick={() => (aberto ? fechar() : setAberto(true))}
        className="flex size-11 items-center justify-center rounded-axos border border-borda text-suave hover:text-texto"
      >
        <Ellipsis size={18} strokeWidth={TRACO} aria-hidden="true" />
      </button>
      {aberto && (
        <div role="menu" className="absolute top-12 right-0 z-30 flex w-64 flex-col gap-1 rounded-axos border border-borda bg-cartao p-1 shadow-lg">
          {confirmar === "optout" ? (
            <div className="flex flex-col gap-2 p-2">
              <p className="m-0 text-sm">Registrar opt-out? O contato não recebe mais mensagens e isso não dá para desfazer.</p>
              <div className="flex gap-2">
                <Botao variante="principal" className="grow" onClick={fazer(acoes.registrarOptout)}>
                  Registrar
                </Botao>
                <Botao className="grow" onClick={() => setConfirmar(null)}>
                  Cancelar
                </Botao>
              </div>
            </div>
          ) : confirmar === "recomecar" ? (
            <div className="flex flex-col gap-2 p-2">
              <p className="m-0 text-sm">
                Recomeçar com a IA? Ela esquece esta conversa e começa do zero, perguntando o nome. A tela fica limpa,
                mas nada é apagado: as mensagens ficam em “Ver conversa anterior”. Se havia call agendada, ela sai da agenda.
              </p>
              <div className="flex gap-2">
                <Botao variante="principal" className="grow" onClick={fazer(acoes.recomecar)}>
                  Recomeçar
                </Botao>
                <Botao className="grow" onClick={() => setConfirmar(null)}>
                  Cancelar
                </Botao>
              </div>
            </div>
          ) : (
            <>
              {conversa.modo !== "pausada" && status !== "optout" && (
                <button type="button" role="menuitem" disabled={ocupado} className={classeItem} onClick={fazer(acoes.pausar)}>
                  Pausar
                </button>
              )}
              {status !== "perdido" && status !== "optout" && (
                <button type="button" role="menuitem" disabled={ocupado} className={classeItem} onClick={fazer(acoes.marcarPerdido)}>
                  Marcar como perdido
                </button>
              )}
              {status !== "perdido" && status !== "optout" && (
                <button type="button" role="menuitem" disabled={ocupado} className={classeItem} onClick={() => setConfirmar("recomecar")}>
                  Recomeçar com a IA
                </button>
              )}
              {status !== "optout" && (
                <button type="button" role="menuitem" disabled={ocupado} className={classeItem} onClick={() => setConfirmar("optout")}>
                  Registrar opt-out
                </button>
              )}
              <a role="menuitem" href={`https://wa.me/${digitos}`} target="_blank" rel="noopener noreferrer" className={`${classeItem} text-texto no-underline`}>
                Ver no WhatsApp
                <ExternalLink size={14} strokeWidth={TRACO} aria-hidden="true" className="text-suave" />
              </a>
            </>
          )}
        </div>
      )}
    </div>
  );
}

function Escrever({ conversa, acoes, ocupado }: { conversa: ResumoConversa; acoes: Acoes; ocupado: boolean }) {
  const [texto, setTexto] = useState("");
  const campo = useRef<HTMLTextAreaElement>(null);
  const status = conversa.lead.status;

  useEffect(() => {
    setTexto("");
  }, [conversa.id]);

  const bloqueio = (aviso: string, botoes?: ReactNode) => (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-borda bg-cartao px-4 py-3">
      <p className="m-0 text-sm text-suave">{aviso}</p>
      {botoes && <div className="flex flex-wrap gap-2">{botoes}</div>}
    </div>
  );
  const assumir = (
    <Botao variante="principal" disabled={ocupado} onClick={acoes.assumir}>
      Assumir
    </Botao>
  );

  if (status === "optout") return bloqueio("Este contato pediu para não receber mensagens. Nada pode ser enviado.");
  if (conversa.modo === "ia") {
    return bloqueio(status === "perdido" ? "Contato fora do perfil. A IA encerrou a conversa." : "A IA está conduzindo. Assuma para escrever.", assumir);
  }
  if (conversa.modo === "pausada") {
    return bloqueio(
      "Conversa pausada: ninguém responde até você retomar.",
      <>
        {assumir}
        {status !== "perdido" && (
          <Botao disabled={ocupado} onClick={acoes.devolver}>
            Devolver à IA
          </Botao>
        )}
      </>,
    );
  }

  const enviar = async () => {
    if (!texto.trim() || ocupado) return;
    if (await acoes.responder(texto)) {
      setTexto("");
      campo.current?.focus();
    }
  };
  const teclas = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void enviar();
    }
  };

  return (
    <div className="flex flex-col gap-1.5 border-t border-borda bg-cartao px-4 py-3">
      <div className="flex items-end gap-2">
        <label className="flex grow">
          <span className="sr-only">Mensagem para {nomeDoLead(conversa.lead)}</span>
          <textarea
            ref={campo}
            rows={Math.min(5, Math.max(1, texto.split("\n").length))}
            maxLength={4000}
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={teclas}
            placeholder="Escreva como Marcos"
            className="min-h-11 w-full resize-none rounded-axos border border-borda bg-fundo px-3 py-2.5 text-texto placeholder:text-suave"
          />
        </label>
        <Botao variante="principal" disabled={ocupado || !texto.trim()} onClick={() => void enviar()} icone={<Send size={16} strokeWidth={TRACO} aria-hidden="true" />}>
          Enviar
        </Botao>
      </div>
      <span className="text-[11px] text-suave">
        Enter envia, Shift+Enter quebra a linha.{MODO_DEMO && " Demonstração: nada sai pelo WhatsApp."}
      </span>
    </div>
  );
}

export function Chat({ conversa, detalhe, erroDetalhe, recarregarDetalhe, acoes, ocupado, erroAcao, voltar, alternarFicha, fichaAberta }: Props) {
  const { lead } = conversa;
  const local = [lead.cidade, lead.uf].filter(Boolean).join("/");
  const encerrada = etapaDe(lead.status) === "encerrada";

  return (
    <section aria-label={`Conversa com ${nomeDoLead(lead)}`} className="flex h-full min-h-0 flex-col">
      <header className="flex flex-wrap items-center gap-3 border-b border-borda bg-cartao px-4 py-3">
        <button
          type="button"
          onClick={voltar}
          aria-label="Voltar para a lista"
          className="-ml-2 flex size-11 items-center justify-center rounded-axos text-suave hover:text-texto lg:hidden"
        >
          <ArrowLeft size={18} strokeWidth={TRACO} aria-hidden="true" />
        </button>
        <div className="flex min-w-0 grow flex-col gap-1">
          <h2 className="m-0 truncate text-base font-semibold">
            {nomeDoLead(lead)}
            {lead.empresa && <span className="font-normal text-suave"> · {lead.empresa}</span>}
          </h2>
          <span className="flex flex-wrap items-center gap-1.5 text-xs text-suave">
            {[local, lead.produto ? infoProduto(lead.produto).nome : null].filter(Boolean).join(" · ")}
            <EtiquetaModo modo={conversa.modo} />
            <EtiquetaEtapa etapa={etapaDe(lead.status)} />
          </span>
        </div>
        <div className="flex items-center gap-2">
          {conversa.modo !== "humano" && lead.status !== "optout" && (
            <Botao variante="principal" disabled={ocupado} onClick={acoes.assumir} title="Atalho: tecla A">
              Assumir
            </Botao>
          )}
          {conversa.modo !== "ia" && !encerrada && (
            <Botao disabled={ocupado} onClick={acoes.devolver}>
              Devolver à IA
            </Botao>
          )}
          <Menu conversa={conversa} acoes={acoes} ocupado={ocupado} />
          <button
            type="button"
            onClick={alternarFicha}
            aria-label={fichaAberta ? "Fechar a ficha do lead" : "Abrir a ficha do lead"}
            aria-pressed={fichaAberta}
            title="Ficha do lead"
            className={`flex size-11 items-center justify-center rounded-axos border ${fichaAberta ? "border-ouro text-ouro" : "border-borda text-suave hover:text-texto"}`}
          >
            <PanelRight size={18} strokeWidth={TRACO} aria-hidden="true" />
          </button>
        </div>
      </header>

      <div className="min-h-0 grow overflow-y-auto bg-fundo">
        {erroDetalhe ? (
          <div className="p-4">
            <ErroCarga mensagem={erroDetalhe} tentarDeNovo={recarregarDetalhe} />
          </div>
        ) : !detalhe ? (
          <div role="status" aria-label="Carregando mensagens" className="flex flex-col gap-3 p-4">
            <Esqueleto className="h-12 w-2/3" />
            <Esqueleto className="h-12 w-1/2 self-end" />
            <Esqueleto className="h-12 w-3/5" />
          </div>
        ) : (
          <Mensagens
            key={`${conversa.id} ${conversa.reiniciada_em ?? ""}`}
            detalhe={detalhe}
            digitando={iaDigitando(conversa)}
            reiniciadaEm={conversa.reiniciada_em}
          />
        )}
      </div>

      {erroAcao && (
        <p role="alert" className="m-0 flex items-start gap-2 border-t border-borda bg-cartao px-4 py-2 text-sm">
          <span aria-hidden="true" className="mt-1.5 size-2 shrink-0 rounded-full bg-perigo" />
          {erroAcao}
        </p>
      )}
      <Escrever conversa={conversa} acoes={acoes} ocupado={ocupado} />
    </section>
  );
}
