/** Aba Testar: conversa de mentira com a IA, usando o roteiro que está na tela. Nada vai para o WhatsApp. */
import { Bot, Paperclip, RotateCcw, Send, User } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { classeCampo } from "../../componentes/CampoSenha";
import { Botao } from "../../componentes/ui/Botao";
import { textoAcao, type AcaoSimulada, type Formulario } from "../../dados/campanhas";
import { anexoDe } from "../../dados/conversas";
import { acoesCampanha } from "../../dados/fonte";
import { reais } from "../../lib/formato";

interface Fala {
  autor: "lead" | "ia" | "nota";
  texto: string;
  acoes?: AcaoSimulada[];
  /** arquivo que a IA "enviou" no teste (vai de volta ao backend para ela não repetir) */
  midiaId?: string;
}

const SUGESTOES = ["Quanto custa?", "Como funciona?", "Pode ser terça às 10h", "Não tenho interesse"];
const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function Simulador({ campanhaId, f, sujo }: { campanhaId: string; f: Formulario; sujo: boolean }) {
  const [lead, setLead] = useState({ nome: "Carlos", empresa: "Marina do Exemplo", cidade: "Ubatuba" });
  const [falas, setFalas] = useState<Fala[]>([]);
  const [texto, setTexto] = useState("");
  const [pensando, setPensando] = useState(false);
  const [parou, setParou] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [custo, setCusto] = useState(0);
  const log = useRef<HTMLDivElement>(null);
  const caixa = useRef<HTMLTextAreaElement>(null);

  // rola só a caixa da conversa (não a página), e só depois que ela começa
  useEffect(() => {
    if (log.current && (falas.length || pensando)) log.current.scrollTop = log.current.scrollHeight;
  }, [falas, pensando]);

  const pedir = async (historico: Fala[]) => {
    setPensando(true);
    setErro(null);
    try {
      const r = await acoesCampanha.simular(campanhaId, {
        lead,
        mensagens: historico
          .filter((x): x is Fala & { autor: "lead" | "ia" } => x.autor !== "nota")
          .map(({ autor, texto, midiaId }) => (midiaId ? { autor, texto, midia_id: midiaId } : { autor, texto })),
        rascunho: { nome_atendente: f.nome_atendente.trim(), site_url: f.site_url.trim() || null, objetivo: f.objetivo.trim(), roteiro: f.roteiro },
      });
      setCusto((c) => c + (r.custo_usd || 0));
      const novas: Fala[] = [];
      if (r.texto) novas.push({ autor: "ia", texto: r.texto, acoes: r.acoes });
      else if (r.acoes.length) novas.push({ autor: "nota", texto: "A IA não respondeu nada ao lead.", acoes: r.acoes });
      for (const m of r.midias ?? []) novas.push({ autor: "ia", texto: m.texto, midiaId: m.id });
      if (r.humano) {
        setParou("Na conversa de verdade a IA pararia aqui e te avisaria no WhatsApp para você assumir.");
      } else if (r.encerrado) {
        setParou("Conversa encerrada pela IA.");
      } else if (!r.texto) {
        setParou("A IA não conseguiu responder. Tente de novo ou ajuste o roteiro.");
      }
      setFalas([...historico, ...novas]);
    } catch (e) {
      setErro(erroDe(e));
      setFalas(historico);
    } finally {
      setPensando(false);
      caixa.current?.focus();
    }
  };

  const responder = (t: string) => {
    const limpo = t.trim();
    if (!limpo || pensando || parou) return;
    setTexto("");
    void pedir([...falas, { autor: "lead", texto: limpo }]);
  };

  const recomecar = () => {
    setFalas([]);
    setParou(null);
    setErro(null);
    setCusto(0);
  };

  const comecou = falas.length > 0;
  return (
    <div className="grid max-w-5xl gap-5 lg:grid-cols-[16rem_1fr]">
      <aside className="flex flex-col gap-4">
        <p className="m-0 text-sm text-suave">
          Nada sai pelo WhatsApp. O teste usa o roteiro como está na tela{sujo ? ", mesmo sem salvar" : ""}, e cada resposta da IA custa como uma de
          verdade (entra nas Medições).
        </p>
        <fieldset className="m-0 flex flex-col gap-3 rounded-axos border border-borda p-4" disabled={comecou}>
          <legend className="px-1 text-sm font-semibold">Lead de teste</legend>
          {(["nome", "empresa", "cidade"] as const).map((campo) => (
            <label key={campo} className="flex flex-col gap-1 text-xs font-medium text-suave">
              {campo === "nome" ? "Nome" : campo === "empresa" ? "Empresa" : "Cidade"}
              <input value={lead[campo]} maxLength={80} onChange={(e) => setLead({ ...lead, [campo]: e.target.value })} className={`${classeCampo} text-sm disabled:opacity-60`} />
            </label>
          ))}
          {comecou && <span className="text-xs text-suave">Para trocar o lead, recomece o teste.</span>}
        </fieldset>
        {comecou && (
          <div className="flex flex-col gap-2">
            <span className="text-xs text-suave">Custo deste teste: {reais(custo)}</span>
            <Botao onClick={recomecar} icone={<RotateCcw size={16} strokeWidth={1.5} aria-hidden="true" />}>
              Recomeçar
            </Botao>
          </div>
        )}
      </aside>

      <section aria-label="Conversa de teste" className="flex min-h-[28rem] flex-col rounded-axos border border-borda bg-fundo">
        <div ref={log} role="log" aria-live="polite" aria-busy={pensando} className="flex max-h-[min(36rem,70dvh)] flex-1 flex-col gap-3 overflow-y-auto p-4">
          {!comecou && !pensando && (
            <div className="m-auto flex max-w-sm flex-col items-center gap-3 text-center">
              <p className="m-0 text-sm text-suave">A IA escreve a primeira mensagem como escreveria para este lead. Depois você responde como se fosse ele.</p>
              <Botao variante="principal" onClick={() => void pedir([])} disabled={!f.roteiro.trim()}>
                Começar o teste
              </Botao>
              {!f.roteiro.trim() && <span className="text-xs text-suave">Escreva o roteiro antes de testar.</span>}
            </div>
          )}
          {falas.map((x, i) => (
            <div key={i} className={`flex flex-col gap-1.5 ${x.autor === "lead" ? "items-end" : "items-start"}`}>
              {x.autor !== "nota" && (
                <div className={`flex max-w-[85%] gap-2 ${x.autor === "lead" ? "flex-row-reverse" : ""}`}>
                  <span aria-hidden="true" className="mt-1 inline-flex size-7 shrink-0 items-center justify-center rounded-axos bg-destaque text-suave">
                    {x.autor === "lead" ? <User size={14} strokeWidth={1.5} /> : <Bot size={14} strokeWidth={1.5} />}
                  </span>
                  <p className={`m-0 rounded-axos px-3 py-2 text-sm whitespace-pre-wrap ${x.autor === "lead" ? "bg-destaque" : "border border-borda bg-cartao"}`}>
                    <span className="sr-only">{x.autor === "lead" ? "Lead: " : "IA: "}</span>
                    {x.midiaId ? (
                      <span className="inline-flex items-center gap-2">
                        <Paperclip size={14} strokeWidth={1.5} aria-hidden="true" className="shrink-0 text-ouro" />
                        {anexoDe(x.texto) ?? x.texto}
                      </span>
                    ) : (
                      x.texto
                    )}
                  </p>
                </div>
              )}
              {x.autor === "nota" && <p className="m-0 text-xs text-suave">{x.texto}</p>}
              {x.acoes?.map((a, j) => (
                <span key={j} className="ml-9 rounded-axos border border-ouro/50 px-2 py-1 text-xs">
                  {textoAcao(a)}
                </span>
              ))}
            </div>
          ))}
          {pensando && (
            <p role="status" className="m-0 text-sm text-suave">
              A IA está escrevendo...
            </p>
          )}
          {parou && <p className="m-0 rounded-axos bg-destaque px-3 py-2 text-sm">{parou}</p>}
          {erro && (
            <p role="alert" className="m-0 rounded-axos border border-perigo px-3 py-2 text-sm">
              {erro}
            </p>
          )}
        </div>

        {comecou && !parou && (
          <form
            className="flex flex-col gap-2 border-t border-borda p-3"
            onSubmit={(e) => {
              e.preventDefault();
              responder(texto);
            }}
          >
            <div className="flex flex-wrap gap-2">
              {SUGESTOES.map((s) => (
                <button
                  key={s}
                  type="button"
                  disabled={pensando}
                  onClick={() => responder(s)}
                  className="min-h-11 rounded-axos border border-borda px-3 text-xs text-suave hover:bg-destaque hover:text-texto disabled:opacity-50"
                >
                  {s}
                </button>
              ))}
            </div>
            <div className="flex items-end gap-2">
              <label htmlFor="resposta-lead" className="sr-only">
                Responder como o lead
              </label>
              <textarea
                id="resposta-lead"
                ref={caixa}
                rows={1}
                value={texto}
                maxLength={1000}
                placeholder="Responder como o lead"
                onChange={(e) => setTexto(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    responder(texto);
                  }
                }}
                className={`${classeCampo} min-h-11 resize-none py-2.5 text-sm`}
              />
              <Botao type="submit" variante="principal" disabled={pensando || !texto.trim()} aria-label="Enviar resposta do lead" icone={<Send size={16} strokeWidth={1.5} aria-hidden="true" />}>
                <span className="max-sm:sr-only">Enviar</span>
              </Botao>
            </div>
          </form>
        )}
      </section>
    </div>
  );
}
