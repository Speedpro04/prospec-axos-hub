import { X } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { classeCampo } from "../../componentes/CampoSenha";
import { Botao } from "../../componentes/ui/Botao";
import { Cabecalho } from "../../componentes/ui/Cabecalho";
import { Dialogo } from "../../componentes/ui/Dialogo";
import { ErroCarga, Esqueleto } from "../../componentes/ui/Estados";
import {
  TIPOS_AVISO,
  TETO_MAXIMO,
  avisoBloqueado,
  formDe,
  mudancasConfig,
  textoParaReais,
  validarConfig,
  type Configuracoes as Config,
  type FormConfig,
  type Servidor,
} from "../../dados/configuracoes";
import { acoesConfiguracoes, carregarConfiguracoes, carregarCustoMes, carregarNumeros, carregarOptout, carregarServidor } from "../../dados/fonte";
import { COTACAO_DOLAR, diaDe, reais, textoCotacao } from "../../lib/formato";
import { normalizarTelefone, telefoneLegivel } from "../../lib/telefone";
import { useAvisoAoSair } from "../../lib/useAvisoAoSair";
import { useCarga, type Carga } from "../../lib/useCarga";
import { Chave } from "../campanhas/CamposCampanha";
import { Conta } from "./Conta";
import { ListaOptout } from "./ListaOptout";
import { NumerosWhatsapp } from "./NumerosWhatsapp";

const SECOES = [
  { id: "whatsapp", rotulo: "WhatsApp" },
  { id: "avisos", rotulo: "Avisos" },
  { id: "limites", rotulo: "Limites" },
  { id: "ia", rotulo: "IA" },
  { id: "optout", rotulo: "Opt-out" },
  { id: "conta", rotulo: "Conta" },
];

const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));

function Secao({ id, titulo, sobre, children }: { id: string; titulo: string; sobre?: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`titulo-${id}`} className="flex scroll-mt-6 flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h2 id={`titulo-${id}`} className="m-0 text-base font-semibold">
          {titulo}
        </h2>
        {sobre && <p className="m-0 text-sm text-suave">{sobre}</p>}
      </div>
      {children}
    </section>
  );
}

function Nota({ children }: { children: ReactNode }) {
  return (
    <p className="m-0 flex items-start gap-2 text-sm">
      <span aria-hidden="true" className="mt-1.5 size-1.5 shrink-0 rounded-full bg-ouro" />
      <span>{children}</span>
    </p>
  );
}

export function Configuracoes() {
  const config = useCarga(carregarConfiguracoes, []);
  const servidor = useCarga(carregarServidor, []);
  const numeros = useCarga(carregarNumeros, []);
  const optout = useCarga(carregarOptout, []);
  const custo = useCarga(carregarCustoMes, []);

  return (
    <>
      <Cabecalho titulo="Configurações" />
      <nav aria-label="Partes das configurações" className="flex flex-wrap gap-2">
        {SECOES.map((s) => (
          <a key={s.id} href={`#${s.id}`} className="inline-flex min-h-11 items-center rounded-axos border border-borda px-3 text-sm text-suave no-underline hover:bg-destaque hover:text-texto">
            {s.rotulo}
          </a>
        ))}
      </nav>

      <Secao id="whatsapp" titulo="WhatsApp">
        <NumerosWhatsapp numeros={numeros} servidor={servidor} />
      </Secao>

      {config.estado === "erro" && !config.dados ? (
        <ErroCarga mensagem={config.erro} tentarDeNovo={config.recarregar} />
      ) : !config.dados ? (
        <div role="status" aria-label="Carregando configurações" className="flex flex-col gap-4">
          <Esqueleto className="h-64" />
          <Esqueleto className="h-40" />
        </div>
      ) : (
        <Formulario key={config.dados.atualizado_em ?? "padrao"} inicial={config.dados} servidor={servidor} custo={custo} />
      )}

      <Secao id="optout" titulo="Opt-out" sobre="Telefones que pediram para não receber mais mensagens.">
        <ListaOptout carga={optout} />
      </Secao>

      <Secao id="conta" titulo="Conta">
        <Conta />
      </Secao>
    </>
  );
}

function Formulario({ inicial, servidor, custo }: { inicial: Config; servidor: Carga<Servidor>; custo: Carga<number> }) {
  const navigate = useNavigate();
  const [original, setOriginal] = useState(inicial);
  const [f, setF] = useState<FormConfig>(() => formDe(inicial));
  const [tentou, setTentou] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [aviso, setAviso] = useState<{ texto: string; erro?: boolean } | null>(null);

  const diferenca = useMemo(() => mudancasConfig(original, f, COTACAO_DOLAR), [original, f]);
  const todosErros = useMemo(() => validarConfig(f), [f]);
  const erros = tentou ? todosErros : {};
  const sujo = Object.keys(todosErros).length > 0 ? JSON.stringify(f) !== JSON.stringify(formDe(original)) : Object.keys(diferenca).length > 0;
  const saida = useAvisoAoSair(sujo && !salvando);
  const s = servidor.dados ?? null;

  const mudar = (m: Partial<FormConfig>) => {
    setAviso(null); // o aviso era sobre a versão anterior; os campos errados seguem marcados
    setF((atual) => ({ ...atual, ...m }));
  };

  const salvar = async () => {
    setTentou(true);
    if (Object.keys(todosErros).length) {
      setAviso({ texto: "Falta corrigir os campos marcados.", erro: true });
      setTimeout(() => document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus(), 0);
      return;
    }
    setSalvando(true);
    setAviso(null);
    try {
      const salva = await acoesConfiguracoes.editar(diferenca);
      setOriginal(salva);
      setF(formDe(salva));
      setTentou(false);
      setAviso({ texto: "Salvo. Os avisos e o teto valem a partir de agora." });
    } catch (e) {
      setAviso({ texto: erroDe(e), erro: true });
    } finally {
      setSalvando(false);
    }
  };

  const numeroDigitado = f.numero_aviso.trim() ? normalizarTelefone(f.numero_aviso) : null;
  const bloqueado = avisoBloqueado(numeroDigitado, s);
  const alertaValor = textoParaReais(f.alerta_reais);
  const gastoReais = custo.dados !== undefined ? custo.dados * COTACAO_DOLAR : null;
  const mes = diaDe(new Date()).slice(0, 7);
  const avisadoNoMes = original.alerta_gasto_avisado_em?.slice(0, 7) === mes;

  return (
    <>
      <Secao id="avisos" titulo="Avisos" sobre="O que chega no seu WhatsApp pessoal. Os avisos saem do número da campanha.">
        <div className="flex flex-col gap-5 rounded-axos border border-borda bg-cartao p-5">
          <div className="flex max-w-md flex-col gap-1.5">
            <label htmlFor="numero-aviso" className="text-sm font-medium">
              Seu número para os avisos
            </label>
            <input
              id="numero-aviso"
              type="tel"
              inputMode="tel"
              autoComplete="off"
              value={f.numero_aviso}
              maxLength={30}
              placeholder="(11) 98888-7777"
              onChange={(e) => mudar({ numero_aviso: e.target.value })}
              aria-invalid={erros.numero_aviso ? true : undefined}
              aria-describedby="numero-aviso-ajuda"
              className={`${classeCampo} ${erros.numero_aviso ? "border-perigo" : ""}`}
            />
            <p id="numero-aviso-ajuda" className="m-0 text-xs text-suave">
              {erros.numero_aviso ? (
                <span className="text-perigo">{erros.numero_aviso}</span>
              ) : !f.numero_aviso.trim() && s?.numero_aviso_servidor ? (
                `Sem número aqui, vale o do servidor: ${telefoneLegivel(s.numero_aviso_servidor)}.`
              ) : !f.numero_aviso.trim() ? (
                "Sem número, nenhum aviso é enviado."
              ) : (
                "Não use o número de um chip de prospecção."
              )}
            </p>
          </div>
          {bloqueado && (
            <Nota>Com o modo de teste ligado, este número só recebe os avisos se estiver entre os números liberados do servidor.</Nota>
          )}
          <fieldset className="m-0 flex flex-col gap-3 border-0 p-0">
            <legend className="mb-1 p-0 text-sm font-medium">Avisar quando</legend>
            {TIPOS_AVISO.map((t) => (
              <Chave
                key={t.chave}
                id={t.chave}
                marcado={f.avisos[t.chave]}
                mudar={(v) => mudar({ avisos: { ...f.avisos, [t.chave]: v } })}
                rotulo={t.rotulo}
                ajuda={t.texto}
              />
            ))}
          </fieldset>
        </div>
      </Secao>

      <Secao id="limites" titulo="Limites" sobre="Freios que valem para todas as campanhas.">
        <div className="flex flex-col gap-5 rounded-axos border border-borda bg-cartao p-5">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="teto" className="text-sm font-medium">
              Teto de abordagens novas por dia, somando os dois números
            </label>
            <input
              id="teto"
              type="number"
              inputMode="numeric"
              min={1}
              max={TETO_MAXIMO}
              value={Number.isNaN(f.teto) ? "" : f.teto}
              onChange={(e) => mudar({ teto: e.target.value === "" ? Number.NaN : Number(e.target.value) })}
              aria-invalid={erros.teto ? true : undefined}
              aria-describedby="teto-ajuda"
              className={`${classeCampo} max-w-40 tabular-nums ${erros.teto ? "border-perigo" : ""}`}
            />
            <p id="teto-ajuda" className="m-0 text-xs text-suave">
              {erros.teto ? (
                <span className="text-perigo">{erros.teto}</span>
              ) : (
                `Até ${TETO_MAXIMO}. Cada campanha continua com o próprio limite e o aquecimento; respostas e lembretes não contam.`
              )}
            </p>
          </div>
          <div className="flex flex-col gap-2">
            <span className="text-sm font-medium">Pausas automáticas</span>
            <ul className="m-0 flex flex-col gap-2 pl-0 text-sm">
              <li className="list-none">
                <strong className="font-semibold">Baixa resposta (sempre ligada):</strong> a campanha pausa sozinha se menos de 3% responderem depois de 50 abordagens.
              </li>
              <li className="list-none">
                <strong className="font-semibold">Número desconectado (sempre ligada):</strong> as campanhas daquele número param até reconectar.
              </li>
              <li className="list-none text-suave">
                <strong className="font-semibold text-texto">Bloqueio e denúncia:</strong> ainda não dá para medir, porque a Evolution não avisa quando alguém bloqueia. Acompanhe a taxa de resposta em Verificações.
              </li>
            </ul>
          </div>
        </div>
      </Secao>

      <Secao id="ia" titulo="IA">
        <div className="flex flex-col gap-5 rounded-axos border border-borda bg-cartao p-5">
          <dl className="m-0 grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <dt className="text-xs font-medium text-suave">Modelo</dt>
              <dd className="m-0">{s?.modelo ?? "claude-haiku-5-5"}</dd>
              <dd className="m-0 text-xs text-suave">Definido no servidor.</dd>
            </div>
            <div className="flex flex-col gap-1">
              <dt className="text-xs font-medium text-suave">Gasto deste mês</dt>
              <dd className="m-0 text-lg font-semibold tabular-nums">{gastoReais === null ? (custo.estado === "erro" ? "Sem dados" : "...") : reais(custo.dados!)}</dd>
              <dd className="m-0 text-xs text-suave">{textoCotacao()}</dd>
            </div>
          </dl>
          <Chave id="com-alerta" marcado={f.com_alerta} mudar={(v) => mudar({ com_alerta: v })} rotulo="Alerta de gasto" ajuda="O aviso chega no seu WhatsApp uma vez por mês. Nada é pausado." />
          {f.com_alerta && (
            <div className="flex flex-col gap-1.5">
              <label htmlFor="alerta" className="text-sm font-medium">
                Avisar quando o gasto do mês passar de (R$)
              </label>
              <input
                id="alerta"
                inputMode="decimal"
                value={f.alerta_reais}
                maxLength={12}
                onChange={(e) => mudar({ alerta_reais: e.target.value })}
                aria-invalid={erros.alerta_reais ? true : undefined}
                aria-describedby="alerta-ajuda"
                className={`${classeCampo} max-w-40 tabular-nums ${erros.alerta_reais ? "border-perigo" : ""}`}
              />
              <p id="alerta-ajuda" className="m-0 text-xs text-suave">
                {erros.alerta_reais ? <span className="text-perigo">{erros.alerta_reais}</span> : avisadoNoMes ? "O aviso deste mês já foi enviado." : "Por exemplo 50 ou 49,90."}
              </p>
              {gastoReais !== null && alertaValor > 0 && (
                <div
                  role="progressbar"
                  aria-label={`Gasto do mês: ${reais(custo.dados!)} de R$ ${f.alerta_reais}`}
                  aria-valuemin={0}
                  aria-valuemax={alertaValor}
                  aria-valuenow={Math.round(gastoReais * 100) / 100}
                  className="mt-1 h-2 max-w-md overflow-hidden rounded-axos bg-destaque"
                >
                  <div className={`h-full rounded-axos ${gastoReais >= alertaValor ? "bg-perigo" : "bg-ouro"}`} style={{ width: `${Math.min(100, (gastoReais / alertaValor) * 100)}%` }} />
                </div>
              )}
            </div>
          )}
        </div>
      </Secao>

      {(sujo || aviso) && (
        <div className="sticky bottom-3 z-10 flex flex-col gap-2 max-md:bottom-17">
          {aviso && (
            <div
              role={aviso.erro ? "alert" : "status"}
              className={`flex items-center justify-between gap-3 rounded-axos border bg-cartao py-1 pr-1 pl-4 text-sm shadow-lg ${aviso.erro ? "border-perigo" : "border-borda"}`}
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
          {sujo && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-axos border border-borda bg-destaque p-3 shadow-lg">
              <span className="text-sm">Mudanças não salvas em Avisos, Limites ou IA.</span>
              <div className="flex flex-wrap gap-2">
                <Botao
                  variante="fantasma"
                  disabled={salvando}
                  onClick={() => {
                    setF(formDe(original));
                    setTentou(false);
                    setAviso(null);
                  }}
                >
                  Descartar
                </Botao>
                <Botao variante="principal" onClick={() => void salvar()} disabled={salvando}>
                  {salvando ? "Salvando" : "Salvar"}
                </Botao>
              </div>
            </div>
          )}
        </div>
      )}

      <Dialogo aberto={saida.destino !== null} fechar={saida.cancelar} titulo="Sair sem salvar?">
        <div className="flex flex-col gap-4">
          <p className="m-0">As mudanças em Avisos, Limites ou IA ainda não foram salvas. Se sair agora, elas se perdem.</p>
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={saida.cancelar}>
              Continuar editando
            </Botao>
            <Botao
              variante="fantasma"
              onClick={() => {
                const destino = saida.destino!;
                saida.cancelar();
                setF(formDe(original));
                setTimeout(() => navigate(destino), 0);
              }}
            >
              Sair sem salvar
            </Botao>
          </div>
        </div>
      </Dialogo>
    </>
  );
}
