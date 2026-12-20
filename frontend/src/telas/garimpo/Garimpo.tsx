import { Play, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { classeCampo } from "../../componentes/CampoSenha";
import { Botao, BotaoLink } from "../../componentes/ui/Botao";
import { Cabecalho } from "../../componentes/ui/Cabecalho";
import { Cartao } from "../../componentes/ui/Cartao";
import { Dialogo } from "../../componentes/ui/Dialogo";
import { ErroCarga, Esqueleto } from "../../componentes/ui/Estados";
import { Etiqueta } from "../../componentes/ui/Etiqueta";
import { acoesGarimpo, carregarCampanhasDeLeads, carregarConfigGarimpo, carregarRodadas, carregarServidorGarimpo } from "../../dados/fonte";
import {
  ESTADOS,
  LITORAL,
  MAX_BUSCAS_DIA,
  MAX_TERMOS,
  diasDeTeto,
  formDe,
  mudancasGarimpo,
  nomeEstado,
  proximoEstado,
  termosDe,
  validarGarimpo,
  type ConfigGarimpo,
  type FormGarimpo,
  type ServidorGarimpo,
} from "../../dados/garimpo";
import type { CampanhaLeads } from "../../dados/leads";
import { numero } from "../../lib/formato";
import { PRODUTOS, type Produto } from "../../lib/produtos";
import { useAvisoAoSair } from "../../lib/useAvisoAoSair";
import { useCarga, type Carga } from "../../lib/useCarga";
import { Chave } from "../campanhas/CamposCampanha";
import { Historico } from "./Historico";

const TRACO = 1.5;
const MEIA_HORA = 30 * 60_000;
const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));
const classeSelect = "min-h-11 w-full rounded-axos border border-borda bg-fundo px-3 text-sm text-texto";

export function Garimpo() {
  const navigate = useNavigate();
  const configs = useCarga(carregarConfigGarimpo, []);
  const campanhas = useCarga(carregarCampanhasDeLeads, []);
  const servidor = useCarga(carregarServidorGarimpo, []);
  const rodadas = useCarga(carregarRodadas, []);
  const [sujos, setSujos] = useState<Partial<Record<Produto, boolean>>>({});
  const sujo = Object.values(sujos).some(Boolean);
  const saida = useAvisoAoSair(sujo);
  const recarregarServidor = servidor.recarregar;
  const recarregarRodadas = rodadas.recarregar;

  // Enquanto uma rodada corre, servidor e histórico se atualizam a cada 5 segundos.
  const agora = Date.now();
  const rodando =
    Object.values(servidor.dados?.produtos ?? {}).some((p) => p?.rodando) ||
    (rodadas.dados ?? []).some((r) => !r.terminada_em && agora - new Date(r.iniciada_em).getTime() < MEIA_HORA);
  useEffect(() => {
    if (!rodando) return;
    const t = setInterval(() => {
      recarregarServidor();
      recarregarRodadas();
    }, 5000);
    return () => clearInterval(t);
  }, [rodando, recarregarServidor, recarregarRodadas]);

  const marcarSujo = useCallback((produto: Produto, valor: boolean) => setSujos((s) => (s[produto] === valor ? s : { ...s, [produto]: valor })), []);
  const ultimaUf = (produto: Produto) => (rodadas.dados ?? []).find((r) => r.produto === produto)?.uf ?? null;

  const carregando = !configs.dados || !campanhas.dados;
  const erro = configs.estado === "erro" ? configs.erro : campanhas.estado === "erro" ? campanhas.erro : null;

  return (
    <>
      <Cabecalho
        titulo="Garimpo"
        direita={
          <BotaoLink to="/leads?status=novo" variante="secundario">
            Ver leads novos
          </BotaoLink>
        }
      />
      <p className="m-0 max-w-3xl text-suave">
        Procura empresas no Google Maps, um estado por dia em rodízio, para cada produto. A IA confere se a empresa tem o perfil e o número é conferido no
        WhatsApp. Quem passa entra em Leads como <strong className="font-semibold text-texto">Novo</strong>, para você revisar e colocar na fila. Nada é enviado
        pelo garimpo.
      </p>

      <ResumoServidor servidor={servidor} configs={configs.dados} />

      {erro && !configs.dados ? (
        <ErroCarga mensagem={erro} tentarDeNovo={() => (configs.estado === "erro" ? configs.recarregar() : campanhas.recarregar())} />
      ) : carregando ? (
        <div role="status" aria-label="Carregando o garimpo" className="grid gap-4 xl:grid-cols-2">
          <Esqueleto className="h-[36rem]" />
          <Esqueleto className="h-[36rem]" />
        </div>
      ) : (
        <div className="grid items-start gap-4 xl:grid-cols-2">
          {PRODUTOS.map((p) => {
            const config = configs.dados!.find((c) => c.produto === p.id);
            if (!config) return null;
            return (
              <CartaoProduto
                key={p.id}
                nome={p.nome}
                inicial={config}
                campanhas={campanhas.dados!.filter((c) => c.produto === p.id)}
                servidor={servidor.dados ?? null}
                ultimaUf={ultimaUf(p.id)}
                marcarSujo={marcarSujo}
                aoMudar={() => {
                  configs.recarregar();
                  recarregarServidor();
                  recarregarRodadas();
                }}
              />
            );
          })}
        </div>
      )}

      <section aria-labelledby="titulo-historico" className="flex flex-col gap-3">
        <h2 id="titulo-historico" className="m-0 text-base font-semibold">
          Rodadas recentes
        </h2>
        <Historico carga={rodadas} />
      </section>

      <Dialogo aberto={saida.destino !== null} fechar={saida.cancelar} titulo="Sair sem salvar?">
        <div className="flex flex-col gap-4">
          <p className="m-0">As mudanças no garimpo ainda não foram salvas. Se sair agora, elas se perdem.</p>
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={saida.cancelar}>
              Continuar editando
            </Botao>
            <Botao
              variante="fantasma"
              onClick={() => {
                const destino = saida.destino!;
                saida.cancelar();
                setSujos({});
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

function ResumoServidor({ servidor, configs }: { servidor: Carga<ServidorGarimpo> & { recarregar: () => void }; configs?: ConfigGarimpo[] }) {
  const s = servidor.dados;
  if (servidor.estado === "erro" && !s) {
    return (
      <Cartao destaque="perigo">
        <p className="m-0 font-semibold">Não deu para falar com o backend</p>
        <p className="m-0 text-sm text-suave">{servidor.erro} Sem ele, dá para ver e editar o garimpo, mas não dá para rodar.</p>
        <div>
          <Botao onClick={servidor.recarregar}>Tentar de novo</Botao>
        </div>
      </Cartao>
    );
  }
  if (!s) return <Esqueleto className="h-28" />;
  const usado = Math.min(s.buscas_mes, s.teto_mes);
  const dias = configs ? diasDeTeto(configs, s.teto_mes - s.buscas_mes) : null;
  const hoje = new Date();
  const restantes = new Date(hoje.getFullYear(), hoje.getMonth() + 1, 0).getDate() - hoje.getDate() + 1;

  return (
    <Cartao destaque={s.chave_google ? undefined : "ouro"}>
      {!s.chave_google && (
        <div className="flex flex-col gap-1">
          <p className="m-0 font-semibold">Falta a chave do Google</p>
          <p className="m-0 text-sm text-suave">
            Coloque a GOOGLE_PLACES_API_KEY no backend/.env (ou nas variáveis do EasyPanel) e reinicie o backend. A chave vem do Google Cloud, com a Places API
            (New) ligada. Sem ela, o garimpo não roda.
          </p>
        </div>
      )}
      <dl className="m-0 grid gap-4 sm:grid-cols-3">
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Buscas no Google este mês</dt>
          <dd className="m-0 text-lg font-semibold tabular-nums">
            {numero(s.buscas_mes)} <span className="text-sm font-normal text-suave">de {numero(s.teto_mes)}</span>
          </dd>
          <dd className="m-0">
            <div
              role="progressbar"
              aria-label={`Buscas do mês: ${s.buscas_mes} de ${s.teto_mes}`}
              aria-valuemin={0}
              aria-valuemax={s.teto_mes}
              aria-valuenow={usado}
              className="h-2 overflow-hidden rounded-axos bg-destaque"
            >
              <div className={`h-full rounded-axos ${usado >= s.teto_mes ? "bg-perigo" : "bg-ouro"}`} style={{ width: `${(usado / Math.max(1, s.teto_mes)) * 100}%` }} />
            </div>
          </dd>
        </div>
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Rodada automática</dt>
          <dd className="m-0">Todo dia, a partir das {s.hora}h</dd>
          <dd className="m-0 text-xs text-suave">Uma rodada por produto ligado, no próximo estado da lista.</dd>
        </div>
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Teto do mês</dt>
          <dd className="m-0">{dias === null ? "Nenhum produto ligado" : dias >= restantes ? "Dá até o fim do mês" : `Acaba em cerca de ${dias} ${dias === 1 ? "dia" : "dias"}`}</dd>
          <dd className="m-0 text-xs text-suave">Definido no servidor (GARIMPO_TETO_BUSCAS_MES). Segura o gasto com o Google.</dd>
        </div>
      </dl>
    </Cartao>
  );
}

interface PropsCartao {
  nome: string;
  inicial: ConfigGarimpo;
  campanhas: CampanhaLeads[];
  servidor: ServidorGarimpo | null;
  ultimaUf: string | null;
  marcarSujo: (produto: Produto, sujo: boolean) => void;
  aoMudar: () => void;
}

function CartaoProduto({ nome, inicial, campanhas, servidor, ultimaUf, marcarSujo, aoMudar }: PropsCartao) {
  const produto = inicial.produto;
  const [original, setOriginal] = useState(inicial);
  const [f, setF] = useState<FormGarimpo>(() => formDe(inicial));
  const [tentou, setTentou] = useState(false);
  const [ocupado, setOcupado] = useState<"salvando" | "rodando" | null>(null);
  const [aviso, setAviso] = useState<{ texto: string; erro?: boolean } | null>(null);

  const diferenca = useMemo(() => mudancasGarimpo(original, f), [original, f]);
  const todosErros = useMemo(() => validarGarimpo(f), [f]);
  const erros = tentou ? todosErros : {};
  const sujo = Object.keys(diferenca).length > 0;
  useEffect(() => marcarSujo(produto, sujo), [marcarSujo, produto, sujo]);

  const info = servidor?.produtos[produto];
  const rodandoAgora = !!info?.rodando || ocupado === "rodando";
  const proximo = proximoEstado(f.estados, ultimaUf);
  const termos = termosDe(f.termos);
  const id = (campo: string) => `${produto}-${campo}`;

  const mudar = (m: Partial<FormGarimpo>) => {
    setAviso(null);
    setF((atual) => ({ ...atual, ...m }));
  };
  const alternarEstado = (uf: string) => {
    setAviso(null);
    setF((atual) => ({ ...atual, estados: atual.estados.includes(uf) ? atual.estados.filter((e) => e !== uf) : [...atual.estados, uf].sort() }));
  };

  const salvar = async () => {
    setTentou(true);
    if (Object.keys(todosErros).length) {
      setAviso({ texto: "Falta corrigir os campos marcados.", erro: true });
      return;
    }
    setOcupado("salvando");
    setAviso(null);
    try {
      const salva = await acoesGarimpo.editar(produto, diferenca);
      setOriginal(salva);
      setF(formDe(salva));
      setTentou(false);
      setAviso({ texto: salva.ativo ? `Salvo. A próxima rodada automática é a partir das ${servidor?.hora ?? 7}h.` : "Salvo. A rodada automática está desligada." });
      aoMudar();
    } catch (e) {
      setAviso({ texto: erroDe(e), erro: true });
    } finally {
      setOcupado(null);
    }
  };

  const rodar = async () => {
    setOcupado("rodando");
    setAviso(null);
    try {
      const r = await acoesGarimpo.rodar(produto);
      setAviso({ texto: `A rodada começou em ${nomeEstado(r.uf)}, com até ${r.limite} ${r.limite === 1 ? "busca" : "buscas"}. O resultado aparece em Rodadas recentes.` });
      aoMudar();
    } catch (e) {
      setAviso({ texto: erroDe(e), erro: true });
    } finally {
      setOcupado(null);
    }
  };

  const semCampanha = campanhas.length === 0;
  const motivoSemRodar = !servidor
    ? "Sem o backend, não dá para rodar."
    : !servidor.chave_google
      ? "Falta a chave do Google no servidor."
      : sujo
        ? "Salve antes de rodar."
        : rodandoAgora
          ? "Rodando agora."
          : info && info.buscas_hoje >= original.buscas_por_dia
            ? "As buscas de hoje acabaram. Amanhã tem mais, ou aumente as buscas por dia."
            : null;

  return (
    <section aria-labelledby={id("titulo")} className="flex flex-col gap-5 rounded-axos border border-borda bg-cartao p-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h2 id={id("titulo")} className="m-0 text-base font-semibold">
          {nome}
        </h2>
        {rodandoAgora ? (
          <Etiqueta tom="ouro" ponto>
            Rodando
          </Etiqueta>
        ) : original.ativo ? (
          <Etiqueta tom="sucesso" ponto>
            Ligado
          </Etiqueta>
        ) : (
          <Etiqueta>Desligado</Etiqueta>
        )}
      </header>

      <Chave
        id={id("ativo")}
        marcado={f.ativo}
        mudar={(v) => mudar({ ativo: v })}
        rotulo="Rodar todo dia"
        ajuda={`Uma rodada por dia a partir das ${servidor?.hora ?? 7}h. Desligado, ainda dá para rodar quando quiser.`}
      />

      <div className="flex flex-col gap-1.5">
        <label htmlFor={id("campanha")} className="text-sm font-medium">
          Campanha que recebe os leads
        </label>
        <select
          id={id("campanha")}
          value={f.campanha_id}
          onChange={(e) => mudar({ campanha_id: e.target.value })}
          aria-invalid={erros.campanha ? true : undefined}
          aria-describedby={id("campanha-ajuda")}
          className={`${classeSelect} ${erros.campanha ? "border-perigo" : ""}`}
        >
          <option value="">{semCampanha ? "Nenhuma campanha deste produto" : "Escolha uma campanha"}</option>
          {campanhas.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nome}
              {c.ativa ? "" : " (pausada)"}
            </option>
          ))}
        </select>
        <p id={id("campanha-ajuda")} className="m-0 text-xs text-suave">
          {erros.campanha ? (
            <span className="text-perigo">{erros.campanha}</span>
          ) : semCampanha ? (
            "Crie uma campanha deste produto em Campanhas."
          ) : (
            "Os leads entram como Novo nessa campanha. O WhatsApp é conferido no número dela."
          )}
        </p>
      </div>

      <fieldset className="m-0 flex flex-col gap-2 border-0 p-0" aria-describedby={id("estados-ajuda")}>
        <legend className="mb-1 p-0 text-sm font-medium">Estados</legend>
        <div className="-mt-1 flex flex-wrap gap-1">
            <Botao variante="fantasma" className="px-3" onClick={() => mudar({ estados: ESTADOS.map((e) => e.uf) })}>
              Todos
            </Botao>
            <Botao variante="fantasma" className="px-3" onClick={() => mudar({ estados: [...LITORAL] })}>
              Litoral
            </Botao>
            <Botao variante="fantasma" className="px-3" onClick={() => mudar({ estados: [] })} disabled={!f.estados.length}>
              Limpar
            </Botao>
        </div>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(2.75rem,1fr))] gap-1.5">
          {ESTADOS.map((e) => {
            const marcado = f.estados.includes(e.uf);
            return (
              <button
                key={e.uf}
                type="button"
                aria-pressed={marcado}
                aria-label={e.nome}
                title={e.nome}
                onClick={() => alternarEstado(e.uf)}
                className={`inline-flex min-h-11 items-center justify-center rounded-axos border text-sm font-medium tabular-nums transition-colors ${
                  marcado ? "border-ouro bg-destaque text-texto" : "border-borda text-suave hover:bg-destaque hover:text-texto"
                } ${e.uf === proximo ? "ring-1 ring-ouro ring-offset-2 ring-offset-cartao" : ""}`}
              >
                {e.uf}
              </button>
            );
          })}
        </div>
        <p id={id("estados-ajuda")} className="m-0 text-xs text-suave">
          {erros.estados ? (
            <span className="text-perigo">{erros.estados}</span>
          ) : proximo ? (
            `${f.estados.length} ${f.estados.length === 1 ? "estado" : "estados"}. Próximo da fila: ${nomeEstado(proximo)} (marcado com o contorno).`
          ) : (
            "Nenhum estado escolhido."
          )}
        </p>
      </fieldset>

      <div className="flex flex-col gap-1.5">
        <label htmlFor={id("termos")} className="text-sm font-medium">
          Termos de busca
        </label>
        <textarea
          id={id("termos")}
          value={f.termos}
          rows={4}
          maxLength={700}
          onChange={(e) => mudar({ termos: e.target.value })}
          aria-invalid={erros.termos ? true : undefined}
          aria-describedby={id("termos-ajuda")}
          className={`${classeCampo} min-h-28 py-2 ${erros.termos ? "border-perigo" : ""}`}
        />
        <p id={id("termos-ajuda")} className="m-0 text-xs text-suave">
          {erros.termos ? (
            <span className="text-perigo">{erros.termos}</span>
          ) : (
            `Um por linha, até ${MAX_TERMOS} (${termos.length} agora). Cada um vira uma busca como "${termos[0] ?? "marina"} em ${nomeEstado(proximo) || "São Paulo"}".`
          )}
        </p>
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor={id("buscas")} className="text-sm font-medium">
          Buscas por dia
        </label>
        <input
          id={id("buscas")}
          type="number"
          inputMode="numeric"
          min={1}
          max={MAX_BUSCAS_DIA}
          value={Number.isNaN(f.buscas) ? "" : f.buscas}
          onChange={(e) => mudar({ buscas: e.target.value === "" ? Number.NaN : Number(e.target.value) })}
          aria-invalid={erros.buscas ? true : undefined}
          aria-describedby={id("buscas-ajuda")}
          className={`${classeCampo} max-w-40 tabular-nums ${erros.buscas ? "border-perigo" : ""}`}
        />
        <p id={id("buscas-ajuda")} className="m-0 text-xs text-suave">
          {erros.buscas ? (
            <span className="text-perigo">{erros.buscas}</span>
          ) : (
            `Cada busca traz até 20 empresas (até 3 buscas por termo). Usadas hoje: ${info?.buscas_hoje ?? 0}.`
          )}
        </p>
      </div>

      {aviso && (
        <div
          role={aviso.erro ? "alert" : "status"}
          className={`flex items-center justify-between gap-3 rounded-axos border py-1 pr-1 pl-4 text-sm ${aviso.erro ? "border-perigo" : "border-borda bg-destaque"}`}
        >
          <span>{aviso.texto}</span>
          <button
            type="button"
            onClick={() => setAviso(null)}
            aria-label="Fechar aviso"
            className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-axos text-suave hover:bg-destaque hover:text-texto"
          >
            <X size={16} strokeWidth={TRACO} aria-hidden="true" />
          </button>
        </div>
      )}

      <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-borda pt-4">
        <div className="flex flex-col gap-1">
          <Botao
            onClick={() => void rodar()}
            disabled={!!motivoSemRodar || ocupado !== null}
            aria-describedby={motivoSemRodar ? id("rodar-motivo") : undefined}
            icone={<Play size={16} strokeWidth={TRACO} aria-hidden="true" />}
          >
            {ocupado === "rodando" ? "Começando" : "Rodar agora"}
          </Botao>
          {motivoSemRodar && (
            <span id={id("rodar-motivo")} className="text-xs text-suave">
              {motivoSemRodar}
            </span>
          )}
        </div>
        {sujo && (
          <div className="flex flex-wrap gap-2">
            <Botao
              variante="fantasma"
              disabled={ocupado !== null}
              onClick={() => {
                setF(formDe(original));
                setTentou(false);
                setAviso(null);
              }}
            >
              Descartar
            </Botao>
            <Botao variante="principal" onClick={() => void salvar()} disabled={ocupado !== null}>
              {ocupado === "salvando" ? "Salvando" : "Salvar"}
            </Botao>
          </div>
        )}
      </footer>
    </section>
  );
}

