/**
 * Importar CSV em três passos (PAINEL.md, seção 4.4): arquivo, conferir e confirmar.
 * A conferência é do backend (o mesmo código que grava): telefone, repetidos, base e opt-out.
 */
import { CheckCircle2, Download, FileText, Upload } from "lucide-react";
import { useEffect, useId, useRef, useState, type DragEvent } from "react";
import { Botao } from "../../componentes/ui/Botao";
import { acoesLeads } from "../../dados/fonte";
import {
  adivinharMapa,
  aplicarMapa,
  CAMPOS,
  LIMITE_LINHAS,
  linhaDaPlanilha,
  textoResumo,
  type CampanhaLeads,
  type Campo,
  type Mapa,
  type ResumoImportacao,
} from "../../dados/leads";
import { baixarArquivo, decodificar, escreverCsv, lerCsv } from "../../lib/csv";
import { numero } from "../../lib/formato";
import { infoProduto, PRODUTOS, type Produto } from "../../lib/produtos";

interface Props {
  campanhas: CampanhaLeads[];
  campanhaInicial?: string;
  produtoInicial?: Produto;
  concluir: (campanhaId: string, naFila: boolean) => void;
}

interface Arquivo {
  nome: string;
  cabecalho: string[];
  linhas: string[][];
}

const classeSelect = "min-h-11 w-full rounded-axos border border-borda bg-fundo px-3 text-sm text-texto";
const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));
const leads = (n: number) => (n === 1 ? "1 lead" : `${numero(n)} leads`);
const letra = (i: number) => (i < 26 ? String.fromCharCode(65 + i) : `${i + 1}`);
const PASSOS = ["Arquivo", "Conferir", "Confirmar"];

async function lerArquivo(arquivo: File): Promise<Arquivo> {
  if (arquivo.size > 5 * 1024 * 1024) throw new Error("O arquivo passa de 5 MB. Divida a planilha em partes menores.");
  const bytes = await arquivo.arrayBuffer();
  const inicio = new Uint8Array(bytes.slice(0, 2));
  if (/\.xlsx?$/i.test(arquivo.name) || (inicio[0] === 0x50 && inicio[1] === 0x4b)) {
    throw new Error('Esse arquivo é do Excel. No Excel, use Arquivo > Salvar como > "CSV UTF-8" e escolha o arquivo de novo.');
  }
  const [cabecalho, ...linhas] = lerCsv(decodificar(bytes));
  if (!cabecalho) throw new Error("O arquivo está vazio.");
  if (!linhas.length) throw new Error("O arquivo só tem o cabeçalho. Coloque um lead por linha, abaixo dele.");
  if (linhas.length > LIMITE_LINHAS) {
    throw new Error(`O arquivo tem ${numero(linhas.length)} linhas. Importe no máximo ${numero(LIMITE_LINHAS)} por vez.`);
  }
  return { nome: arquivo.name, cabecalho, linhas };
}

function Passos({ atual }: { atual: number }) {
  return (
    <ol className="m-0 mb-5 flex list-none flex-wrap gap-x-6 gap-y-2 p-0 text-sm">
      {PASSOS.map((p, i) => (
        <li key={p} aria-current={i === atual ? "step" : undefined} className={`flex items-center gap-2 ${i === atual ? "text-texto" : "text-suave"}`}>
          <span
            aria-hidden="true"
            className={`inline-flex size-6 items-center justify-center rounded-full border text-xs font-semibold ${
              i === atual ? "border-ouro text-ouro" : i < atual ? "border-borda bg-destaque" : "border-borda"
            }`}
          >
            {i + 1}
          </span>
          {p}
        </li>
      ))}
    </ol>
  );
}

function campanhaPadrao(campanhas: CampanhaLeads[], campanhaInicial?: string, produtoInicial?: Produto): string {
  if (campanhaInicial && campanhas.some((c) => c.id === campanhaInicial)) return campanhaInicial;
  const doProduto = campanhas.filter((c) => !produtoInicial || c.produto === produtoInicial);
  return (doProduto.find((c) => c.ativa) ?? doProduto[0])?.id ?? "";
}

export function ImportarLeads({ campanhas, campanhaInicial, produtoInicial, concluir }: Props) {
  const [passo, setPasso] = useState(0);
  const [campanhaId, setCampanhaId] = useState(() => campanhaPadrao(campanhas, campanhaInicial, produtoInicial));
  const [arquivo, setArquivo] = useState<Arquivo | null>(null);
  const [erroArquivo, setErroArquivo] = useState<string | null>(null);
  const [arrastando, setArrastando] = useState(false);
  const [mapa, setMapa] = useState<Mapa | null>(null);
  const [conferencia, setConferencia] = useState<{ chave: string; resumo?: ResumoImportacao; erro?: string } | null>(null);
  const [naFila, setNaFila] = useState(false);
  const [gravando, setGravando] = useState(false);
  const [erroGravar, setErroGravar] = useState<string | null>(null);
  const [resultado, setResultado] = useState<ResumoImportacao | null>(null);
  // "Importar" fica onde estava "Continuar": um clique duplo não pode gravar sem querer
  const [travado, setTravado] = useState(false);
  const entrada = useRef<HTMLInputElement>(null);
  const idAjuda = useId();

  // a campanha chega depois (carregamento): escolhe a padrão quando a lista aparecer
  useEffect(() => {
    if (!campanhaId && campanhas.length) setCampanhaId(campanhaPadrao(campanhas, campanhaInicial, produtoInicial));
  }, [campanhas, campanhaId, campanhaInicial, produtoInicial]);

  const campanha = campanhas.find((c) => c.id === campanhaId);
  const linhas = arquivo && mapa ? aplicarMapa(arquivo.linhas, mapa) : [];
  const chave = JSON.stringify([campanhaId, mapa, arquivo?.nome, arquivo?.linhas.length]);
  const resumo = conferencia?.chave === chave ? conferencia.resumo : undefined;
  const conferindo = passo >= 1 && mapa?.telefone !== null && conferencia?.chave !== chave;

  useEffect(() => {
    if (passo !== 2) return;
    setTravado(true);
    const t = setTimeout(() => setTravado(false), 700);
    return () => clearTimeout(t);
  }, [passo]);

  // conferência no backend sempre que o mapa muda (sem gravar nada)
  useEffect(() => {
    if (passo !== 1 || !arquivo || !mapa || mapa.telefone === null || !campanhaId) return;
    let valendo = true;
    const t = setTimeout(() => {
      acoesLeads.importar({ campanha_id: campanhaId, linhas: aplicarMapa(arquivo.linhas, mapa), gravar: false, na_fila: false }).then(
        (r) => valendo && setConferencia({ chave, resumo: r }),
        (e: unknown) => valendo && setConferencia({ chave, erro: erroDe(e) }),
      );
    }, 300);
    return () => {
      valendo = false;
      clearTimeout(t);
    };
  }, [passo, arquivo, mapa, campanhaId, chave]);

  const escolher = async (f: File | undefined) => {
    if (!f) return;
    setErroArquivo(null);
    try {
      const lido = await lerArquivo(f);
      setArquivo(lido);
      setMapa(adivinharMapa(lido.cabecalho));
      setConferencia(null);
    } catch (e) {
      setArquivo(null);
      setErroArquivo(erroDe(e));
    }
  };

  const soltar = (e: DragEvent) => {
    e.preventDefault();
    setArrastando(false);
    void escolher(e.dataTransfer.files[0]);
  };

  const baixarModelo = () => baixarArquivo("modelo-leads.csv", escreverCsv([["nome", "telefone", "empresa", "cidade", "uf", "observacao"]]));

  const baixarProblemas = () => {
    if (!resumo || !arquivo) return;
    const nomeCol = mapa?.nome ?? null;
    baixarArquivo(
      "problemas-importacao.csv",
      escreverCsv([
        ["linha", "telefone", "nome", "motivo"],
        ...resumo.problemas.map((p) => [linhaDaPlanilha(p.indice), p.telefone, nomeCol === null ? "" : (arquivo.linhas[p.indice]?.[nomeCol] ?? ""), p.motivo]),
      ]),
    );
  };

  const gravar = async () => {
    if (!arquivo || !mapa) return;
    setGravando(true);
    setErroGravar(null);
    try {
      setResultado(await acoesLeads.importar({ campanha_id: campanhaId, linhas: aplicarMapa(arquivo.linhas, mapa), gravar: true, na_fila: naFila }));
    } catch (e) {
      setErroGravar(erroDe(e));
    } finally {
      setGravando(false);
    }
  };

  const recomecar = () => {
    setPasso(0);
    setArquivo(null);
    setMapa(null);
    setConferencia(null);
    setResultado(null);
    setNaFila(false);
  };

  // --- Concluído ---------------------------------------------------------------
  if (resultado) {
    const importados = resultado.importados ?? 0;
    const corrida = resultado.validos - importados;
    return (
      <div role="status" className="flex flex-col items-start gap-4">
        <p className="m-0 flex items-center gap-2 text-lg font-semibold">
          <CheckCircle2 size={22} strokeWidth={1.5} className="text-sucesso" aria-hidden="true" />
          {importados === 1 ? "1 lead importado" : `${numero(importados)} leads importados`}
        </p>
        <p className="m-0 text-suave">
          {naFila ? "Entraram na fila: a IA começa a abordar no horário da campanha." : "Ficaram como Novo. Coloque na fila quando quiser, pela tela de Leads."}
          {corrida > 0 && ` ${leads(corrida)} não ${corrida === 1 ? "entrou" : "entraram"}: o telefone foi cadastrado enquanto você importava.`}
        </p>
        <div className="flex flex-wrap gap-2">
          <Botao variante="principal" onClick={() => concluir(campanhaId, naFila)}>
            Ver os leads importados
          </Botao>
          <Botao onClick={recomecar}>Importar outra planilha</Botao>
        </div>
      </div>
    );
  }

  // --- Passo 1: arquivo ------------------------------------------------------------
  if (passo === 0) {
    return (
      <div className="flex flex-col gap-5">
        <Passos atual={0} />
        {campanhas.length === 0 ? (
          <p className="m-0 rounded-axos border border-ouro px-4 py-3 text-sm">
            Ainda não há campanha. Crie a campanha do produto antes de importar: cada lead entra numa campanha, que define o número do
            WhatsApp e o roteiro.
          </p>
        ) : (
          <label className="flex flex-col gap-1 text-xs font-medium text-suave">
            Campanha
            <select value={campanhaId} onChange={(e) => setCampanhaId(e.target.value)} className={classeSelect}>
              {PRODUTOS.map((p) => {
                const doProduto = campanhas.filter((c) => c.produto === p.id);
                return doProduto.length ? (
                  <optgroup key={p.id} label={p.nome}>
                    {doProduto.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.nome}
                        {c.ativa ? "" : " (pausada)"}
                      </option>
                    ))}
                  </optgroup>
                ) : null;
              })}
            </select>
          </label>
        )}

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setArrastando(true);
          }}
          onDragLeave={() => setArrastando(false)}
          onDrop={soltar}
          className={`flex flex-col items-center gap-3 rounded-axos border border-dashed px-6 py-10 text-center ${
            arrastando ? "border-ouro bg-destaque" : "border-borda"
          }`}
        >
          {arquivo ? (
            <>
              <FileText size={28} strokeWidth={1.5} className="text-ouro" aria-hidden="true" />
              <p className="m-0 font-semibold break-all">{arquivo.nome}</p>
              <p className="m-0 text-sm text-suave">
                {leads(arquivo.linhas.length)} · {arquivo.cabecalho.length} colunas
              </p>
            </>
          ) : (
            <>
              <Upload size={28} strokeWidth={1.5} className="text-suave" aria-hidden="true" />
              <p className="m-0 font-semibold">Arraste a planilha CSV para cá</p>
            </>
          )}
          <Botao onClick={() => entrada.current?.click()} aria-describedby={idAjuda}>
            {arquivo ? "Trocar arquivo" : "Escolher arquivo"}
          </Botao>
          <input
            ref={entrada}
            type="file"
            accept=".csv,text/csv"
            className="sr-only"
            tabIndex={-1}
            aria-hidden="true"
            onChange={(e) => {
              void escolher(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
        </div>
        {erroArquivo && (
          <p role="alert" className="m-0 rounded-axos border border-perigo px-4 py-3 text-sm">
            {erroArquivo}
          </p>
        )}
        <p id={idAjuda} className="m-0 text-sm text-suave">
          Uma linha por lead, com cabeçalho na primeira linha. Colunas: nome, telefone, empresa, cidade, uf e observacao (só o telefone é
          obrigatório). Telefone com DDD, em qualquer formato: (11) 98888-7777 ou +55 11 98888-7777. Até {numero(LIMITE_LINHAS)} linhas.
        </p>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-borda pt-4">
          <Botao variante="fantasma" onClick={baixarModelo} icone={<Download size={16} strokeWidth={1.5} aria-hidden="true" />}>
            Baixar modelo de CSV
          </Botao>
          <Botao variante="principal" onClick={() => setPasso(1)} disabled={!arquivo || !campanha}>
            Continuar
          </Botao>
        </div>
      </div>
    );
  }

  // --- Passo 2: conferir -------------------------------------------------------------
  if (passo === 1 && arquivo && mapa) {
    const usados = CAMPOS.filter((c) => mapa[c.campo] !== null);
    return (
      <div className="flex flex-col gap-5">
        <Passos atual={1} />
        <fieldset className="m-0 flex flex-col gap-3 border-0 p-0">
          <legend className="mb-3 p-0 text-sm font-semibold">Qual coluna é cada campo</legend>
          <div className="grid gap-3 sm:grid-cols-3">
            {CAMPOS.map(({ campo, rotulo }) => (
              <label key={campo} className="flex flex-col gap-1 text-xs font-medium text-suave">
                {rotulo}
                {campo === "telefone" && " (obrigatório)"}
                <select
                  value={mapa[campo] ?? ""}
                  onChange={(e) => setMapa({ ...mapa, [campo]: e.target.value === "" ? null : Number(e.target.value) } as Record<Campo, number | null>)}
                  className={`${classeSelect} ${campo === "telefone" && mapa.telefone === null ? "border-perigo" : ""}`}
                >
                  <option value="">Não usar</option>
                  {arquivo.cabecalho.map((c, i) => (
                    <option key={i} value={i}>
                      Coluna {letra(i)}: {c || "(sem nome)"}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          {mapa.telefone === null && (
            <p role="alert" className="m-0 text-sm">
              Escolha a coluna do telefone para continuar.
            </p>
          )}
        </fieldset>

        <section aria-label="Resultado da conferência" aria-live="polite" className="flex flex-col gap-3 rounded-axos border border-borda bg-fundo p-4">
          {mapa.telefone === null ? (
            <p className="m-0 text-sm text-suave">A conferência aparece quando a coluna do telefone estiver escolhida.</p>
          ) : conferindo ? (
            <p className="m-0 text-sm text-suave">Conferindo telefones, repetidos e opt-out…</p>
          ) : conferencia?.erro ? (
            <p role="alert" className="m-0 text-sm">
              {conferencia.erro}
            </p>
          ) : resumo ? (
            <>
              <p className="m-0 font-semibold">{textoResumo(resumo)}</p>
              {resumo.problemas.length > 0 && (
                <>
                  <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm">
                    {resumo.problemas.slice(0, 6).map((p) => (
                      <li key={p.indice} className="flex flex-wrap gap-x-3">
                        <span className="w-20 text-suave">Linha {linhaDaPlanilha(p.indice)}</span>
                        <span className="min-w-40">{p.telefone || "(vazio)"}</span>
                        <span className="text-suave">{p.motivo}</span>
                      </li>
                    ))}
                  </ul>
                  <div className="flex flex-wrap items-center gap-3">
                    {resumo.problemas.length > 6 && <span className="text-sm text-suave">e mais {numero(resumo.problemas.length - 6)}.</span>}
                    <Botao variante="fantasma" onClick={baixarProblemas} icone={<Download size={16} strokeWidth={1.5} aria-hidden="true" />}>
                      Baixar a lista de problemas
                    </Botao>
                  </div>
                </>
              )}
            </>
          ) : null}
        </section>

        {usados.length > 0 && (
          <div className="flex flex-col gap-2">
            <h3 className="m-0 text-sm font-semibold">
              Prévia das {Math.min(10, linhas.length)} primeiras linhas
            </h3>
            <div className="overflow-x-auto rounded-axos border border-borda">
              <table className="w-full border-collapse text-sm">
                <thead>
                  <tr className="border-b border-borda text-left text-xs text-suave">
                    <th scope="col" className="px-3 py-2 font-medium">
                      Linha
                    </th>
                    {usados.map((c) => (
                      <th key={c.campo} scope="col" className="px-3 py-2 font-medium">
                        {c.rotulo}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {linhas.slice(0, 10).map((l, i) => (
                    <tr key={i} className="border-b border-borda last:border-b-0">
                      <td className="px-3 py-2 text-suave tabular-nums">{linhaDaPlanilha(i)}</td>
                      {usados.map((c) => (
                        <td key={c.campo} className="max-w-48 truncate px-3 py-2">
                          {l[c.campo] ?? <span className="text-suave">—</span>}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-borda pt-4">
          <Botao variante="fantasma" onClick={() => setPasso(0)}>
            Voltar
          </Botao>
          <Botao variante="principal" onClick={() => setPasso(2)} disabled={!resumo || resumo.validos === 0}>
            {resumo && resumo.validos === 0 ? "Nenhum lead válido" : "Continuar"}
          </Botao>
        </div>
      </div>
    );
  }

  // --- Passo 3: confirmar ------------------------------------------------------------
  if (!resumo || !campanha) {
    // a conferência ficou velha (não deveria acontecer): volta para conferir
    return (
      <div className="flex flex-col items-start gap-3">
        <p className="m-0">A conferência precisa ser refeita.</p>
        <Botao onClick={() => setPasso(1)}>Conferir de novo</Botao>
      </div>
    );
  }
  const fora = resumo.total - resumo.validos;
  return (
    <div className="flex flex-col gap-5">
      <Passos atual={2} />
      <div className="flex flex-col gap-1">
        <p className="m-0 text-lg font-semibold">
          Importar {leads(resumo.validos)} para o {infoProduto(campanha.produto).nome}
        </p>
        <p className="m-0 text-sm text-suave">
          Campanha {campanha.nome}
          {fora > 0 && ` · ${leads(fora)} com problema ${fora === 1 ? "fica" : "ficam"} de fora`}
        </p>
      </div>

      <fieldset className="m-0 flex flex-col gap-2 border-0 p-0">
        <legend className="mb-2 p-0 text-sm font-semibold">Depois de importar</legend>
        {[
          { valor: false, titulo: "Só cadastrar", texto: "Ficam como Novo. Você coloca na fila quando quiser, pela tela de Leads." },
          { valor: true, titulo: "Entrar na fila agora", texto: "A IA começa a abordar no horário da campanha, respeitando o limite diário e o modo de teste." },
        ].map((o) => (
          <label
            key={String(o.valor)}
            className={`flex cursor-pointer items-start gap-3 rounded-axos border p-4 ${naFila === o.valor ? "border-ouro bg-destaque" : "border-borda"}`}
          >
            <input type="radio" name="depois" checked={naFila === o.valor} onChange={() => setNaFila(o.valor)} className="mt-1 size-4 accent-ouro" />
            <span className="flex flex-col gap-0.5">
              <span className="font-medium">{o.titulo}</span>
              <span className="text-sm text-suave">{o.texto}</span>
            </span>
          </label>
        ))}
        {naFila && !campanha.ativa && (
          <p className="m-0 text-sm">A campanha está pausada: os leads só serão abordados quando ela for ativada.</p>
        )}
      </fieldset>

      {erroGravar && (
        <p role="alert" className="m-0 rounded-axos border border-perigo px-4 py-3 text-sm">
          {erroGravar}
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-borda pt-4">
        <Botao variante="fantasma" onClick={() => setPasso(1)} disabled={gravando}>
          Voltar
        </Botao>
        <Botao variante="principal" onClick={gravar} disabled={gravando || travado}>
          {gravando ? "Importando" : `Importar ${leads(resumo.validos)}`}
        </Botao>
      </div>
    </div>
  );
}
