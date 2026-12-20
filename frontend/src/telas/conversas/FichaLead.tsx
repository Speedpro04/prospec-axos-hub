import { X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Botao } from "../../componentes/ui/Botao";
import {
  etapaDe,
  ROTULO_STATUS,
  SOBRE_ETAPA,
  STATUS_EM_ORDEM,
  textoEvento,
  type Evento,
  type LeadDaConversa,
  type StatusLead,
} from "../../dados/conversas";
import { diaCurto, diaDe, hora } from "../../lib/formato";
import { infoProduto } from "../../lib/produtos";
import { telefoneLegivel } from "../../lib/telefone";
import { EtiquetaEtapa } from "./Etiquetas";

interface Props {
  lead: LeadDaConversa;
  eventos: Evento[] | null;
  alterarStatus: (status: StatusLead) => Promise<boolean>;
  salvarObservacao: (texto: string) => Promise<boolean>;
  ocupado: boolean;
  /** só no painel por cima (tablet e celular) */
  fechar?: () => void;
}


function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2 border-b border-borda px-4 py-4">
      <h3 className="m-0 text-xs font-semibold tracking-[0.5px] text-suave uppercase">{titulo}</h3>
      {children}
    </section>
  );
}

function Linha({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div className="flex flex-col">
      <dt className="text-xs text-suave">{rotulo}</dt>
      <dd className="m-0 [overflow-wrap:anywhere]">{children}</dd>
    </div>
  );
}

function SeletorStatus({ lead, alterarStatus, ocupado }: Pick<Props, "lead" | "alterarStatus" | "ocupado">) {
  const [confirmarOptout, setConfirmarOptout] = useState(false);
  const travado = lead.status === "optout";
  return (
    <div className="flex flex-col gap-2">
      <label className="flex flex-col gap-1 text-xs text-suave">
        Status
        <select
          value={lead.status}
          disabled={travado || ocupado}
          onChange={(e) => {
            const novo = e.target.value as StatusLead;
            if (novo === "optout") setConfirmarOptout(true);
            else void alterarStatus(novo);
          }}
          className="min-h-11 rounded-axos border border-borda bg-fundo px-3 text-sm text-texto disabled:opacity-70"
        >
          {STATUS_EM_ORDEM.map((s) => (
            <option key={s} value={s}>
              {ROTULO_STATUS[s]}
            </option>
          ))}
          {!STATUS_EM_ORDEM.includes(lead.status) && <option value={lead.status}>{ROTULO_STATUS[lead.status]}</option>}
        </select>
      </label>
      {travado && <span className="text-xs text-suave">Opt-out não pode ser desfeito.</span>}
      {confirmarOptout && (
        <div className="flex flex-col gap-2 rounded-axos border border-borda p-3">
          <p className="m-0 text-sm">Registrar opt-out? O contato não recebe mais mensagens e isso não dá para desfazer.</p>
          <div className="flex gap-2">
            <Botao
              variante="principal"
              className="grow"
              onClick={() => {
                setConfirmarOptout(false);
                void alterarStatus("optout");
              }}
            >
              Registrar
            </Botao>
            <Botao className="grow" onClick={() => setConfirmarOptout(false)}>
              Cancelar
            </Botao>
          </div>
        </div>
      )}
    </div>
  );
}

function Observacao({ lead, salvarObservacao }: Pick<Props, "lead" | "salvarObservacao">) {
  const [texto, setTexto] = useState(lead.observacao ?? "");
  const [estado, setEstado] = useState<"" | "salvando" | "salvo" | "erro">("");
  const ultimoSalvo = useRef(lead.observacao ?? "");

  // trocou de lead: começa do texto dele
  useEffect(() => {
    setTexto(lead.observacao ?? "");
    ultimoSalvo.current = lead.observacao ?? "";
    setEstado("");
  }, [lead.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // salva sozinho 1 segundo depois de parar de digitar
  useEffect(() => {
    if (texto === ultimoSalvo.current) return;
    const id = setTimeout(async () => {
      setEstado("salvando");
      const ok = await salvarObservacao(texto);
      if (ok) ultimoSalvo.current = texto;
      setEstado(ok ? "salvo" : "erro");
    }, 1000);
    return () => clearTimeout(id);
  }, [texto, salvarObservacao]);

  const aviso = { "": "", salvando: "Salvando…", salvo: "Salvo", erro: "Não consegui salvar. Continue digitando para tentar de novo." }[estado];
  return (
    <label className="flex flex-col gap-1 text-xs text-suave">
      Sua observação
      <textarea
        value={texto}
        maxLength={2000}
        rows={3}
        onChange={(e) => setTexto(e.target.value)}
        placeholder="Algo para lembrar sobre este contato"
        className="w-full resize-y rounded-axos border border-borda bg-fundo px-3 py-2 text-sm text-texto placeholder:text-suave"
      />
      <span role="status" className="min-h-4">
        {aviso}
      </span>
    </label>
  );
}

export function FichaLead({ lead, eventos, alterarStatus, salvarObservacao, ocupado, fechar }: Props) {
  const etapa = etapaDe(lead.status);
  const respostas = Object.entries(lead.qualificacao);
  const historico = (eventos ?? [])
    .map((e) => ({ e, t: textoEvento(e, "ficha") }))
    .filter((x) => x.t)
    .reverse();

  return (
    <aside aria-label="Ficha do lead" className="flex h-full min-h-0 flex-col bg-cartao">
      <header className="flex items-center justify-between gap-2 border-b border-borda px-4 py-3">
        <h2 className="m-0 text-sm font-semibold">Ficha do lead</h2>
        {fechar && (
          <button
            type="button"
            onClick={fechar}
            aria-label="Fechar a ficha"
            className="flex size-11 items-center justify-center rounded-axos text-suave hover:text-texto"
          >
            <X size={18} strokeWidth={1.5} aria-hidden="true" />
          </button>
        )}
      </header>
      <div className="min-h-0 grow overflow-y-auto">
        <Secao titulo="Lead">
          <dl className="m-0 flex flex-col gap-2">
            <Linha rotulo="Nome">{lead.nome ?? "Sem nome"}</Linha>
            {lead.empresa && <Linha rotulo="Empresa">{lead.empresa}</Linha>}
            <Linha rotulo="Telefone">{telefoneLegivel(lead.telefone)}</Linha>
            {(lead.cidade || lead.uf) && <Linha rotulo="Cidade">{[lead.cidade, lead.uf].filter(Boolean).join("/")}</Linha>}
            <Linha rotulo="Campanha">
              {[lead.produto ? infoProduto(lead.produto).nome : null, lead.campanha].filter(Boolean).join(" · ") || "Sem campanha"}
            </Linha>
            <Linha rotulo="Origem">{lead.origem === "csv" ? "Planilha" : lead.origem}</Linha>
          </dl>
        </Secao>

        <Secao titulo="Funil">
          <div className="flex flex-col gap-1">
            <span>
              <EtiquetaEtapa etapa={etapa} />
            </span>
            <span className="text-xs text-suave">{SOBRE_ETAPA[etapa]}</span>
          </div>
          <SeletorStatus lead={lead} alterarStatus={alterarStatus} ocupado={ocupado} />
          <Linha rotulo="Score">{lead.score ?? "Ainda sem score"}</Linha>
        </Secao>

        <Secao titulo="Qualificação">
          {respostas.length === 0 && !lead.resumo ? (
            <p className="m-0 text-sm text-suave">A IA ainda não registrou respostas de qualificação.</p>
          ) : (
            <>
              {lead.resumo && <p className="m-0 text-sm">{lead.resumo}</p>}
              {respostas.length > 0 && (
                <dl className="m-0 flex flex-col gap-2">
                  {respostas.map(([pergunta, resposta]) => (
                    <Linha key={pergunta} rotulo={pergunta}>
                      {resposta || "–"}
                    </Linha>
                  ))}
                </dl>
              )}
            </>
          )}
        </Secao>

        <Secao titulo="Observação">
          <Observacao lead={lead} salvarObservacao={salvarObservacao} />
        </Secao>

        <Secao titulo="Histórico">
          {!eventos ? (
            <p className="m-0 text-sm text-suave">Carregando…</p>
          ) : historico.length === 0 ? (
            <p className="m-0 text-sm text-suave">Nada registrado ainda.</p>
          ) : (
            <ol className="m-0 flex list-none flex-col gap-2 p-0">
              {historico.map(({ e, t }) => (
                <li key={e.id} className="flex gap-3 text-sm">
                  <span className="w-20 shrink-0 text-xs text-suave tabular-nums">
                    {diaCurto(diaDe(e.criado_em))} {hora(e.criado_em)}
                  </span>
                  <span className={t!.etapa === "meio" || t!.etapa === "final" ? "font-semibold text-ouro" : ""}>{t!.texto}</span>
                </li>
              ))}
            </ol>
          )}
        </Secao>
      </div>
    </aside>
  );
}
