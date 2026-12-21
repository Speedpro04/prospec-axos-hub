import { ArrowLeft, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router";
import { Botao } from "../../componentes/ui/Botao";
import { Cabecalho } from "../../componentes/ui/Cabecalho";
import { Dialogo } from "../../componentes/ui/Dialogo";
import { ErroCarga, Esqueleto } from "../../componentes/ui/Estados";
import {
  ABA_DO_CAMPO,
  formularioDe,
  formularioVazio,
  mudancas,
  paraGravar,
  validar,
  type Aba,
  type CampanhaCompleta,
  type Formulario,
  type ResumoCampanha,
} from "../../dados/campanhas";
import { acoesCampanha, carregarCampanhas } from "../../dados/fonte";
import { PRODUTOS, infoProduto, produtoPorSlug, type Produto } from "../../lib/produtos";
import { useAvisoAoSair } from "../../lib/useAvisoAoSair";
import { useCarga } from "../../lib/useCarga";
import { AbaMidias } from "./AbaMidias";
import { AbaEnvio, AbaFollowup, AbaGeral, AbaRoteiro } from "./CamposCampanha";
import { Interruptor } from "./Interruptor";
import { Simulador } from "./Simulador";

const ABAS: { id: Aba; rotulo: string }[] = [
  { id: "geral", rotulo: "Geral" },
  { id: "roteiro", rotulo: "Roteiro" },
  { id: "envio", rotulo: "Envio" },
  { id: "followup", rotulo: "Follow-up" },
  { id: "midias", rotulo: "Mídias" },
  { id: "testar", rotulo: "Testar" },
];

/** Mídias e Testar precisam da campanha criada. */
const SO_DEPOIS_DE_CRIAR = new Set<Aba>(["midias", "testar"]);

const SALVO = "Salvo. As mudanças valem para as próximas mensagens.";
const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** A instância que o produto já usa (cada produto tem o seu número). */
const instanciaDo = (todas: ResumoCampanha[], produto: Produto) => todas.find((r) => r.campanha.produto === produto)?.campanha.instancia_evolution ?? "";

export function EditarCampanha() {
  const { id } = useParams();
  const nova = id === undefined;
  const lista = useCarga(carregarCampanhas, [id]);
  const todas = lista.dados;

  if (lista.estado === "erro" && !todas) return <ErroCarga mensagem={lista.erro} tentarDeNovo={lista.recarregar} />;
  if (!todas || (lista.estado === "carregando" && !nova && !todas.some((r) => r.campanha.id === id))) {
    return (
      <div role="status" aria-label="Carregando campanha" className="flex flex-col gap-4">
        <Esqueleto className="h-10 w-72" />
        <Esqueleto className="h-11 w-full max-w-xl" />
        <Esqueleto className="h-96" />
      </div>
    );
  }
  const atual = nova ? null : todas.find((r) => r.campanha.id === id)?.campanha;
  if (!nova && !atual) {
    return (
      <div className="flex flex-col items-start gap-4">
        <h1 className="m-0 text-xl font-semibold">Campanha não encontrada</h1>
        <p className="m-0 text-suave">Ela pode ter sido apagada, ou o link está errado.</p>
        <Link to="/campanhas" className="inline-flex min-h-11 items-center text-ouro">
          Voltar para Campanhas
        </Link>
      </div>
    );
  }
  return <Editor key={id ?? "nova"} campanha={atual ?? null} todas={todas} />;
}

function Editor({ campanha: inicial, todas }: { campanha: CampanhaCompleta | null; todas: ResumoCampanha[] }) {
  const nova = inicial === null;
  const navigate = useNavigate();
  const location = useLocation();
  const [params, setParams] = useSearchParams();

  const [campanha, setCampanha] = useState(inicial);
  const [original, setOriginal] = useState<Formulario>(() => {
    if (inicial) return formularioDe(inicial);
    const produto = produtoPorSlug(params.get("produto"))?.id ?? PRODUTOS[0].id;
    return formularioVazio(produto, instanciaDo(todas, produto));
  });
  const [f, setF] = useState(original);
  const [tentou, setTentou] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [aviso, setAviso] = useState<{ texto: string; erro?: boolean } | null>(
    () => (location.state as { aviso?: string } | null)?.aviso ? { texto: (location.state as { aviso: string }).aviso } : null,
  );
  const abasRef = useRef<(HTMLButtonElement | null)[]>([]);

  const pedida = params.get("aba") as Aba | null;
  const aba: Aba = pedida && ABAS.some((a) => a.id === pedida) && !(nova && SO_DEPOIS_DE_CRIAR.has(pedida)) ? pedida : "geral";
  const irPara = (a: Aba) =>
    setParams(
      (p) => {
        const n = new URLSearchParams(p);
        if (a === "geral") n.delete("aba");
        else n.set("aba", a);
        return n;
      },
      { replace: true },
    );

  const diferenca = useMemo(() => mudancas(original, f), [original, f]);
  const sujo = nova ? JSON.stringify(f) !== JSON.stringify(original) : Object.keys(diferenca).length > 0;
  const todosErros = useMemo(() => validar(f), [f]);
  const erros = tentou ? todosErros : {};
  const abasComErro = new Set(Object.keys(erros).map((k) => ABA_DO_CAMPO[k as keyof Formulario]));
  const saida = useAvisoAoSair(sujo && !salvando);

  const mudar = (m: Partial<Formulario>) => {
    setAviso((a) => (a && !a.erro ? null : a));
    setF((atual) => {
      const novo = { ...atual, ...m };
      // trocar o produto de uma campanha nova traz o número desse produto, se o campo não foi mexido
      if (m.produto && m.produto !== atual.produto && atual.instancia_evolution === instanciaDo(todas, atual.produto)) {
        novo.instancia_evolution = instanciaDo(todas, m.produto);
      }
      return novo;
    });
  };

  const salvar = async () => {
    setTentou(true);
    const errosAgora = Object.keys(todosErros) as (keyof Formulario)[];
    if (errosAgora.length) {
      const destino = ABA_DO_CAMPO[errosAgora[0]];
      setAviso({ texto: errosAgora.length === 1 ? "Falta corrigir 1 campo." : `Falta corrigir ${errosAgora.length} campos.`, erro: true });
      irPara(destino);
      // leva o foco ao primeiro campo com erro, depois que a aba e as mensagens aparecem
      setTimeout(() => document.querySelector<HTMLElement>('[role="tabpanel"] [aria-invalid="true"]')?.focus(), 0);
      return;
    }
    setSalvando(true);
    setAviso(null);
    try {
      if (nova) {
        const criada = await acoesCampanha.criar(paraGravar(f));
        const proximo = f.roteiro.trim() ? "Teste o roteiro na aba Testar" : "Escreva o roteiro, teste na aba Testar";
        navigate(`/campanhas/${criada.id}`, {
          replace: true,
          state: { aviso: `Campanha criada e pausada. ${proximo} e ative quando estiver pronta.` },
        });
        window.scrollTo({ top: 0 });
        return;
      }
      const salva = await acoesCampanha.editar(campanha!.id, diferenca);
      const form = formularioDe(salva);
      setCampanha(salva);
      setOriginal(form);
      setF(form);
      setTentou(false);
      setAviso({ texto: SALVO });
    } catch (e) {
      setAviso({ texto: erroDe(e), erro: true });
    } finally {
      setSalvando(false);
    }
  };

  const descartar = () => {
    setF(original);
    setTentou(false);
    setAviso(null);
  };

  const mudarAtiva = async (ativa: boolean) => {
    setAviso(null);
    try {
      const salva = await acoesCampanha.editar(campanha!.id, { ativa });
      setCampanha(salva);
      setAviso({ texto: ativa ? "Campanha ativada." : "Campanha pausada. Nenhuma abordagem nova sai até ativar de novo." });
      return null;
    } catch (e) {
      // ao ativar, o erro aparece na própria confirmação
      if (!ativa) setAviso({ texto: erroDe(e), erro: true });
      return erroDe(e);
    }
  };

  // setas, Home e End entre as abas (padrão de tablist)
  const visiveis = ABAS.filter((a) => !(nova && SO_DEPOIS_DE_CRIAR.has(a.id)));
  const teclaAba = (e: KeyboardEvent<HTMLButtonElement>, i: number) => {
    const mapa: Record<string, number> = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: visiveis.length - 1 };
    if (!(e.key in mapa)) return;
    e.preventDefault();
    const j = (mapa[e.key] + visiveis.length) % visiveis.length;
    irPara(visiveis[j].id);
    abasRef.current[j]?.focus();
  };

  // no celular as abas rolam de lado: mantém a aba escolhida à vista
  const indiceAba = visiveis.findIndex((a) => a.id === aba);
  useEffect(() => {
    const el = abasRef.current[indiceAba];
    const caixa = el?.parentElement;
    if (!el || !caixa) return;
    if (el.offsetLeft < caixa.scrollLeft || el.offsetLeft + el.offsetWidth > caixa.scrollLeft + caixa.clientWidth) {
      caixa.scrollLeft = Math.max(0, el.offsetLeft - 16);
    }
  }, [indiceAba]);

  const props = { f, mudar, erros, nova, aquecimentoDesde: campanha?.aquecimento ? campanha.aquecimento_desde : null };
  const produto = infoProduto(f.produto);

  return (
    <>
      <Link to="/campanhas" className="inline-flex min-h-11 items-center gap-2 self-start text-sm text-suave no-underline hover:text-texto">
        <ArrowLeft size={16} strokeWidth={1.5} aria-hidden="true" />
        Campanhas
      </Link>
      <Cabecalho
        titulo={nova ? "Nova campanha" : campanha!.nome}
        sobre={nova ? "Nasce pausada: você ativa depois de testar." : `${produto.nome} · instância ${campanha!.instancia_evolution}`}
        direita={
          campanha && (
            <Interruptor
              ativa={campanha.ativa}
              nome={campanha.nome}
              mudar={mudarAtiva}
              bloqueioAtivar={!campanha.roteiro.trim() ? "Salve um roteiro antes de ativar." : sujo ? "Salve ou descarte as mudanças antes de ativar." : undefined}
            />
          )
        }
      />

      <div className="border-b border-borda">
        <div role="tablist" aria-label="Partes da campanha" className="relative flex gap-1 overflow-x-auto overflow-y-hidden [scrollbar-width:none]">
          {visiveis.map((a, i) => {
            const selecionada = a.id === aba;
            return (
              <button
                key={a.id}
                ref={(el) => {
                  abasRef.current[i] = el;
                }}
                id={`aba-${a.id}`}
                type="button"
                role="tab"
                aria-selected={selecionada}
                aria-controls={`painel-${a.id}`}
                tabIndex={selecionada ? 0 : -1}
                onClick={() => irPara(a.id)}
                onKeyDown={(e) => teclaAba(e, i)}
                className={`inline-flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-4 text-sm max-md:px-3 ${
                  selecionada ? "border-ouro font-semibold text-texto" : "border-transparent text-suave hover:text-texto"
                }`}
              >
                {a.rotulo}
                {abasComErro.has(a.id) && (
                  <>
                    <span aria-hidden="true" className="size-1.5 rounded-full bg-perigo" />
                    <span className="sr-only">(com erro)</span>
                  </>
                )}
              </button>
            );
          })}
        </div>
      </div>

      <div role="tabpanel" id={`painel-${aba}`} aria-labelledby={`aba-${aba}`} className="pb-4">
        {aba === "geral" && <AbaGeral {...props} />}
        {aba === "roteiro" && <AbaRoteiro {...props} />}
        {aba === "envio" && <AbaEnvio {...props} />}
        {aba === "followup" && <AbaFollowup {...props} />}
        {aba === "midias" && campanha && <AbaMidias campanhaId={campanha.id} />}
        {aba === "testar" && campanha && <Simulador campanhaId={campanha.id} f={f} sujo={sujo} />}
      </div>

      {(sujo || nova || aviso) && (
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
          {(sujo || nova) && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-axos border border-borda bg-destaque p-3 shadow-lg">
              <span className="text-sm">{nova ? "A campanha só passa a existir quando você criar." : "Mudanças não salvas."}</span>
              <div className="flex flex-wrap gap-2">
                {nova ? (
                  <Botao variante="fantasma" onClick={() => navigate("/campanhas")}>
                    Cancelar
                  </Botao>
                ) : (
                  <Botao variante="fantasma" onClick={descartar} disabled={salvando}>
                    Descartar
                  </Botao>
                )}
                <Botao variante="principal" onClick={() => void salvar()} disabled={salvando}>
                  {salvando ? "Salvando" : nova ? "Criar campanha" : "Salvar"}
                </Botao>
              </div>
            </div>
          )}
        </div>
      )}

      <Dialogo aberto={saida.destino !== null} fechar={saida.cancelar} titulo="Sair sem salvar?">
        <div className="flex flex-col gap-4">
          <p className="m-0">{nova ? "A campanha nova ainda não foi criada." : "As mudanças desta campanha ainda não foram salvas."} Se sair agora, elas se perdem.</p>
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={saida.cancelar}>
              Continuar editando
            </Botao>
            <Botao
              variante="fantasma"
              onClick={() => {
                const destino = saida.destino!;
                saida.cancelar();
                setF(original);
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
