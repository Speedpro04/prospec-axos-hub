import { Play, RefreshCw, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { classeCampo } from "../../componentes/CampoSenha";
import { Botao, BotaoLink } from "../../componentes/ui/Botao";
import { Cabecalho } from "../../componentes/ui/Cabecalho";
import { Cartao } from "../../componentes/ui/Cartao";
import { Dialogo } from "../../componentes/ui/Dialogo";
import { ErroCarga, Esqueleto } from "../../componentes/ui/Estados";
import { Etiqueta } from "../../componentes/ui/Etiqueta";
import { acoesGarimpo, carregarCampanhasDeLeads, carregarCnaes, carregarConfigGarimpo, carregarRodadas, carregarServidorGarimpo } from "../../dados/fonte";
import {
  EMPRESAS_DIA,
  ESTADOS,
  LITORAL,
  MAX_BUSCAS_DIA,
  MAX_CNAES,
  MAX_PALAVRAS,
  MAX_TERMOS,
  diasDeTeto,
  formDe,
  mesLegivel,
  mudancasGarimpo,
  nomeEstado,
  palavrasDe,
  proximoEstado,
  termosDe,
  textoEtapa,
  validarGarimpo,
  type Atividade,
  type BaseCnpj,
  type ConfigGarimpo,
  type FonteGarimpo,
  type FormGarimpo,
  type ServidorGarimpo,
} from "../../dados/garimpo";
import type { CampanhaLeads } from "../../dados/leads";
import { diaCurto, diaDe, hora, numero } from "../../lib/formato";
import { PRODUTOS, type Produto } from "../../lib/produtos";
import { useAvisoAoSair } from "../../lib/useAvisoAoSair";
import { useCarga, type Carga } from "../../lib/useCarga";
import { Chave } from "../campanhas/CamposCampanha";
import { Historico } from "./Historico";
import { SeletorCnae } from "./SeletorCnae";

const TRACO = 1.5;
const MEIA_HORA = 30 * 60_000;
const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));
const classeSelect = "min-h-11 w-full rounded-axos border border-borda bg-fundo px-3 text-sm text-texto";
const quando = (d: string) => `${diaCurto(diaDe(d))} às ${hora(d)}`;

const FONTES: { id: FonteGarimpo; nome: string; ajuda: string }[] = [
  { id: "cnpj", nome: "Receita Federal (CNPJ)", ajuda: "Sem custo. Empresas ativas com telefone, escolhidas pela atividade." },
  { id: "google_maps", nome: "Google Maps", ajuda: "Busca por termo. Usa a chave e o teto de buscas do Google." },
];

export function Garimpo() {
  const navigate = useNavigate();
  const configs = useCarga(carregarConfigGarimpo, []);
  const campanhas = useCarga(carregarCampanhasDeLeads, []);
  const servidor = useCarga(carregarServidorGarimpo, []);
  const rodadas = useCarga(carregarRodadas, []);
  const atividades = useCarga(carregarCnaes, []);
  const [sujos, setSujos] = useState<Partial<Record<Produto, boolean>>>({});
  const sujo = Object.values(sujos).some(Boolean);
  const saida = useAvisoAoSair(sujo);
  const recarregarServidor = servidor.recarregar;
  const recarregarRodadas = rodadas.recarregar;

  // Enquanto uma rodada ou a atualização da base corre, servidor e histórico se atualizam a cada 5 segundos.
  const agora = Date.now();
  const rodando =
    !!servidor.dados?.cnpj?.atualizando ||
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
        Procura empresas no cadastro de CNPJ da Receita Federal ou no Google Maps, um estado por dia em rodízio, para cada produto. A IA confere se a empresa
        tem o perfil e o número é conferido no WhatsApp. Quem passa entra em Leads como <strong className="font-semibold text-texto">Novo</strong>, para você
        revisar e colocar na fila. Nada é enviado pelo garimpo.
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
                atividades={atividades.dados ?? null}
                erroAtividades={atividades.estado === "erro" ? atividades.erro : null}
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
        <p className="m-0 text-sm text-suave">{servidor.erro} Sem ele, dá para ver e editar o garimpo, mas não dá para rodar nem atualizar a base.</p>
        <div>
          <Botao onClick={servidor.recarregar}>Tentar de novo</Botao>
        </div>
      </Cartao>
    );
  }
  if (!s) return <Esqueleto className="h-28" />;
  const usaGoogle = (configs ?? []).some((c) => c.fonte === "google_maps");
  return (
    <div className={`grid items-start gap-4 ${usaGoogle && s.cnpj ? "xl:grid-cols-2" : ""}`}>
      {s.cnpj && <ResumoReceita base={s.cnpj} hora={s.hora} aoAtualizar={servidor.recarregar} />}
      {usaGoogle && <ResumoGoogle s={s} configs={configs ?? []} />}
    </div>
  );
}

function ResumoReceita({ base, hora: horaRodada, aoAtualizar }: { base: BaseCnpj; hora: number; aoAtualizar: () => void }) {
  const [confirmar, setConfirmar] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const a = base.atualizando;
  const mesNovo = base.publicado && base.referencia && base.publicado > base.referencia ? base.publicado : null;

  const atualizar = async () => {
    setOcupado(true);
    setErro(null);
    try {
      await acoesGarimpo.atualizarBase();
      setConfirmar(false);
      aoAtualizar();
    } catch (e) {
      setErro(erroDe(e));
    } finally {
      setOcupado(false);
    }
  };

  return (
    <Cartao destaque={!base.referencia && !a ? "ouro" : undefined}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="m-0 text-base font-semibold">Base da Receita Federal</h2>
          <p className="m-0 text-sm text-suave">Dados abertos de CNPJ, guardados no banco só com as empresas que servem aos produtos. Sem custo por busca.</p>
        </div>
        <Botao
          onClick={() => setConfirmar(true)}
          disabled={!!a}
          icone={<RefreshCw size={16} strokeWidth={TRACO} aria-hidden="true" />}
        >
          {a ? "Atualizando" : "Atualizar a base"}
        </Botao>
      </div>

      <dl className="m-0 grid gap-4 sm:grid-cols-3">
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Mês da base</dt>
          <dd className="m-0 text-lg font-semibold">{base.referencia ? mesLegivel(base.referencia) : "Ainda não baixada"}</dd>
          {mesNovo && (
            <dd className="m-0">
              <Etiqueta tom="ouro" ponto>
                Já saiu {mesLegivel(mesNovo)}
              </Etiqueta>
            </dd>
          )}
        </div>
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Empresas na base</dt>
          <dd className="m-0 text-lg font-semibold tabular-nums">{numero(base.empresas)}</dd>
          <dd className="m-0 text-xs text-suave">{base.atualizada_em ? `Atualizada em ${quando(base.atualizada_em)}.` : "Ativas, com telefone, das atividades escolhidas."}</dd>
        </div>
        <div className="flex flex-col gap-1">
          <dt className="text-xs font-medium text-suave">Rodada automática</dt>
          <dd className="m-0">Todo dia, a partir das {horaRodada}h</dd>
          <dd className="m-0 text-xs text-suave">
            {base.automatico
              ? "A base se atualiza sozinha quando a Receita publica um mês novo, por volta do meio do mês."
              : "Neste servidor a base não se atualiza sozinha (GARIMPO_CNPJ_AUTOMATICO). Use o botão."}
          </dd>
        </div>
      </dl>

      {a && (
        <div className="flex flex-col gap-1.5">
          <p className="m-0 text-sm">{textoEtapa(a)}</p>
          <div
            role="progressbar"
            aria-label="Atualização da base da Receita"
            aria-valuetext={textoEtapa(a)}
            aria-valuemin={0}
            aria-valuemax={22}
            aria-valuenow={progressoDe(a)}
            className="h-2 overflow-hidden rounded-axos bg-destaque"
          >
            <div className="h-full rounded-axos bg-ouro transition-[width]" style={{ width: `${(progressoDe(a) / 22) * 100}%` }} />
          </div>
          <p className="m-0 text-xs text-suave">Leva perto de uma hora. A base anterior continua valendo até terminar.</p>
        </div>
      )}
      {base.ultimo_erro && !a && (
        <p role="alert" className="m-0 text-sm text-perigo">
          A última atualização falhou em {quando(base.ultimo_erro.quando)}: {base.ultimo_erro.erro}
        </p>
      )}

      <Dialogo aberto={confirmar} fechar={() => !ocupado && setConfirmar(false)} titulo="Atualizar a base da Receita?">
        <div className="flex flex-col gap-4">
          <p className="m-0">
            O servidor baixa os dados abertos de CNPJ do mês mais novo (cerca de 7 GB) e guarda só as empresas que servem aos filtros dos produtos. Leva perto de
            uma hora e não tem custo. A base atual continua valendo até terminar.
          </p>
          {erro && (
            <p role="alert" className="m-0 text-sm text-perigo">
              {erro}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={() => void atualizar()} disabled={ocupado}>
              {ocupado ? "Começando" : "Atualizar agora"}
            </Botao>
            <Botao variante="fantasma" onClick={() => setConfirmar(false)} disabled={ocupado}>
              Cancelar
            </Botao>
          </div>
        </div>
      </Dialogo>
    </Cartao>
  );
}

/** Passos da atualização: tabelas (1), 10 arquivos de estabelecimentos, 10 de empresas e a gravação (1). */
function progressoDe(a: NonNullable<BaseCnpj["atualizando"]>): number {
  if (a.etapa === "estabelecimentos") return 1 + a.lidos;
  if (a.etapa === "empresas") return 11 + a.lidos;
  if (a.etapa === "gravando") return 21;
  return a.etapa === "tabelas" ? 0.5 : 0;
}

function ResumoGoogle({ s, configs }: { s: ServidorGarimpo; configs: ConfigGarimpo[] }) {
  const usado = Math.min(s.buscas_mes, s.teto_mes);
  const dias = diasDeTeto(configs, s.teto_mes - s.buscas_mes);
  const hoje = new Date();
  const restantes = new Date(hoje.getFullYear(), hoje.getMonth() + 1, 0).getDate() - hoje.getDate() + 1;

  return (
    <Cartao destaque={s.chave_google ? undefined : "ouro"}>
      <h2 className="m-0 text-base font-semibold">Google Maps</h2>
      {!s.chave_google && (
        <div className="flex flex-col gap-1">
          <p className="m-0 font-semibold">Falta a chave do Google</p>
          <p className="m-0 text-sm text-suave">
            Coloque a GOOGLE_PLACES_API_KEY no backend/.env (ou nas variáveis do EasyPanel) e reinicie o backend. A chave vem do Google Cloud, com a Places API
            (New) ligada. Sem ela, os produtos que usam o Google Maps não rodam.
          </p>
        </div>
      )}
      <dl className="m-0 grid gap-4 sm:grid-cols-2">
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
          <dt className="text-xs font-medium text-suave">Teto do mês</dt>
          <dd className="m-0">{dias === null ? "Nenhum produto ligado no Google" : dias >= restantes ? "Dá até o fim do mês" : `Acaba em cerca de ${dias} ${dias === 1 ? "dia" : "dias"}`}</dd>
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
  atividades: Atividade[] | null;
  erroAtividades: string | null;
  servidor: ServidorGarimpo | null;
  ultimaUf: string | null;
  marcarSujo: (produto: Produto, sujo: boolean) => void;
  aoMudar: () => void;
}

function CartaoProduto({ nome, inicial, campanhas, atividades, erroAtividades, servidor, ultimaUf, marcarSujo, aoMudar }: PropsCartao) {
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
  const receita = f.fonte === "cnpj";
  // na Receita, o servidor já pula os estados sem empresa para avaliar
  const proximo = receita && !sujo && info ? info.proximo_uf : proximoEstado(f.estados, ultimaUf);
  const termos = termosDe(f.termos);
  const palavras = palavrasDe(f.palavras);
  const restantes = receita && !sujo ? (info?.restantes ?? null) : null;
  const totalRestante = restantes ? f.estados.reduce((soma, uf) => soma + (restantes[uf] ?? 0), 0) : null;
  const esgotados = restantes ? f.estados.filter((uf) => restantes[uf] === 0) : [];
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
      const unidade = original.fonte === "cnpj" ? (r.limite === 1 ? "empresa" : "empresas") : r.limite === 1 ? "busca" : "buscas";
      setAviso({ texto: `A rodada começou em ${nomeEstado(r.uf)}, com até ${r.limite} ${unidade}. O resultado aparece em Rodadas recentes.` });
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
    : sujo
      ? "Salve antes de rodar."
      : rodandoAgora
        ? "Rodando agora."
        : original.fonte === "google_maps"
          ? motivoGoogle(servidor, info, original)
          : motivoReceita(servidor, info, original);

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

      <fieldset className="m-0 flex flex-col gap-2 border-0 p-0">
        <legend className="mb-1 p-0 text-sm font-medium">De onde vêm as empresas</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {FONTES.map((op) => (
            <label
              key={op.id}
              className={`flex min-h-11 cursor-pointer flex-col gap-0.5 rounded-axos border px-3 py-2 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-ouro ${
                f.fonte === op.id ? "border-ouro bg-destaque" : "border-borda hover:bg-destaque"
              }`}
            >
              <span className="flex items-center gap-2 text-sm font-medium">
                <input
                  type="radio"
                  name={id("fonte")}
                  value={op.id}
                  checked={f.fonte === op.id}
                  onChange={() => mudar({ fonte: op.id })}
                  aria-label={op.nome}
                  aria-describedby={id(`fonte-${op.id}`)}
                  className="size-4 accent-ouro"
                />
                {op.nome}
              </span>
              <span id={id(`fonte-${op.id}`)} className="text-xs text-suave">
                {op.ajuda}
              </span>
            </label>
          ))}
        </div>
      </fieldset>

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
                aria-label={restantes && marcado ? `${e.nome}, ${restantes[e.uf] ?? 0} empresas para avaliar` : e.nome}
                title={restantes && marcado ? `${e.nome}: ${numero(restantes[e.uf] ?? 0)} empresas para avaliar` : e.nome}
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
          ) : !f.estados.length ? (
            "Nenhum estado escolhido."
          ) : (
            [
              `${f.estados.length} ${f.estados.length === 1 ? "estado" : "estados"}.`,
              totalRestante !== null && `Faltam avaliar ${numero(totalRestante)} ${totalRestante === 1 ? "empresa" : "empresas"} da base neles.`,
              esgotados.length > 0 && `Já avaliados por completo: ${esgotados.join(", ")}.`,
              proximo ? `Próximo da fila: ${nomeEstado(proximo)} (marcado com o contorno).` : "Nenhum estado com empresa para avaliar.",
            ]
              .filter(Boolean)
              .join(" ")
          )}
        </p>
      </fieldset>

      {receita ? (
        <>
          <SeletorCnae
            id={id("cnaes")}
            selecionados={f.cnaes}
            atividades={atividades}
            erroCarga={erroAtividades}
            max={MAX_CNAES}
            mudar={(cnaes) => mudar({ cnaes })}
            erro={erros.cnaes}
            ajuda={`A atividade principal da empresa no cartão CNPJ. Até ${MAX_CNAES} (${f.cnaes.length} agora).`}
          />

          <Chave
            id={id("secundaria")}
            marcado={f.secundaria}
            mudar={(v) => mudar({ secundaria: v })}
            rotulo="Contar também a atividade secundária"
            ajuda="Inclui empresas que fazem isso como atividade extra. Traz mais empresas, e mais gente fora do perfil."
          />

          <div className="flex flex-col gap-1.5">
            <label htmlFor={id("palavras")} className="text-sm font-medium">
              Palavras no nome <span className="font-normal text-suave">(opcional)</span>
            </label>
            <textarea
              id={id("palavras")}
              value={f.palavras}
              rows={3}
              maxLength={900}
              onChange={(e) => mudar({ palavras: e.target.value })}
              aria-invalid={erros.palavras ? true : undefined}
              aria-describedby={id("palavras-ajuda")}
              className={`${classeCampo} min-h-24 py-2 ${erros.palavras ? "border-perigo" : ""}`}
            />
            <p id={id("palavras-ajuda")} className="m-0 text-xs text-suave">
              {erros.palavras ? (
                <span className="text-perigo">{erros.palavras}</span>
              ) : (
                `Só entram empresas com uma destas palavras na razão social ou no nome fantasia. Pedaço vale: "náutic" pega náutica e náutico. Sem palavras, entram todas da atividade. Até ${MAX_PALAVRAS} (${palavras.length} agora).`
              )}
            </p>
          </div>

          <div className="flex flex-col gap-1.5">
            <label htmlFor={id("empresas")} className="text-sm font-medium">
              Empresas por dia
            </label>
            <input
              id={id("empresas")}
              type="number"
              inputMode="numeric"
              min={EMPRESAS_DIA.min}
              max={EMPRESAS_DIA.max}
              step={10}
              value={Number.isNaN(f.empresas) ? "" : f.empresas}
              onChange={(e) => mudar({ empresas: e.target.value === "" ? Number.NaN : Number(e.target.value) })}
              aria-invalid={erros.empresas ? true : undefined}
              aria-describedby={id("empresas-ajuda")}
              className={`${classeCampo} max-w-40 tabular-nums ${erros.empresas ? "border-perigo" : ""}`}
            />
            <p id={id("empresas-ajuda")} className="m-0 text-xs text-suave">
              {erros.empresas ? (
                <span className="text-perigo">{erros.empresas}</span>
              ) : (
                `Quantas empresas da base a IA avalia por dia, de ${EMPRESAS_DIA.min} a ${EMPRESAS_DIA.max}. Avaliadas hoje: ${info?.empresas_hoje ?? 0}.`
              )}
            </p>
          </div>

          {original.fonte === "cnpj" && !sujo && info?.base_cobre === false && (
            <p role="status" className="m-0 rounded-axos border border-ouro px-4 py-2 text-sm">
              A base da Receita foi baixada antes deste filtro de atividades e palavras. Use Atualizar a base, no alto da página, para garimpar com ele.
            </p>
          )}
        </>
      ) : (
        <>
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
        </>
      )}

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


type InfoProduto = ServidorGarimpo["produtos"][Produto];

function motivoGoogle(servidor: ServidorGarimpo, info: InfoProduto, c: ConfigGarimpo): string | null {
  if (!servidor.chave_google) return "Falta a chave do Google no servidor.";
  if (info && info.buscas_hoje >= c.buscas_por_dia) return "As buscas de hoje acabaram. Amanhã tem mais, ou aumente as buscas por dia.";
  return null;
}

function motivoReceita(servidor: ServidorGarimpo, info: InfoProduto, c: ConfigGarimpo): string | null {
  const base = servidor.cnpj;
  if (!base?.referencia) return base?.atualizando ? "A base da Receita está sendo baixada. Espere terminar." : "A base da Receita ainda não foi baixada. Use Atualizar a base.";
  if (!c.cnaes.length) return "Escolha pelo menos uma atividade e salve.";
  if (info?.base_cobre === false) return "A base não tem este filtro ainda. Atualize a base.";
  if (info && info.empresas_hoje >= c.empresas_por_dia) return "As empresas de hoje acabaram. Amanhã tem mais, ou aumente as empresas por dia.";
  if (info && c.estados.length && info.proximo_uf === null) return "Todas as empresas da base nos estados escolhidos já foram avaliadas.";
  return null;
}
