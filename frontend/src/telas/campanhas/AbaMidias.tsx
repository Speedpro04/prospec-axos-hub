/**
 * Aba Mídias: os arquivos que a IA pode enviar na conversa (imagem, vídeo, áudio e PDF).
 * Grava na hora, fora do "Salvar" da campanha: cada envio, edição ou remoção já vale.
 */
import { AudioLines, Eye, FileText, Film, Image as IconeImagem, Pencil, Trash2, Upload } from "lucide-react";
import { useEffect, useRef, useState, type DragEvent, type ReactNode } from "react";
import { classeCampo } from "../../componentes/CampoSenha";
import { Botao } from "../../componentes/ui/Botao";
import { Dialogo } from "../../componentes/ui/Dialogo";
import { ErroCarga, Esqueleto } from "../../componentes/ui/Estados";
import { acoesMidias, carregarMidias, linkMidia } from "../../dados/fonte";
import {
  ACEITA,
  MAX_NOME,
  MAX_POR_CAMPANHA,
  QUANDO_USAR,
  ROTULO_TIPO,
  SUGESTOES_QUANDO,
  TEXTO_ACEITOS,
  conferirArquivo,
  formatarTamanho,
  nomeSemExtensao,
  tipoDoArquivo,
  validarMidia,
  type ErrosMidia,
  type Midia,
  type TipoMidia,
} from "../../dados/midias";
import { diaCurto, diaDe } from "../../lib/formato";
import { MODO_DEMO } from "../../lib/supabase";
import { useCarga } from "../../lib/useCarga";
import { Campo } from "./CamposCampanha";

const TRACO = 1.5;
const erroDe = (e: unknown) => (e instanceof Error ? e.message : String(e));

const ICONE: Record<TipoMidia, typeof FileText> = { imagem: IconeImagem, video: Film, audio: AudioLines, documento: FileText };

function IconeTipo({ tipo }: { tipo: TipoMidia }) {
  const Icone = ICONE[tipo];
  return (
    <span aria-hidden="true" className="inline-flex size-11 shrink-0 items-center justify-center rounded-axos bg-destaque text-ouro">
      <Icone size={20} strokeWidth={TRACO} />
    </span>
  );
}

interface Rascunho {
  nome: string;
  quando: string;
}

/** Nome e "quando usar", usados no arquivo novo e na edição. */
function CamposMidia({ id, tipo, r, mudar, erros }: { id: string; tipo: TipoMidia; r: Rascunho; mudar: (m: Partial<Rascunho>) => void; erros: ErrosMidia }) {
  const tamanho = r.quando.trim().length;
  return (
    <div className="flex flex-col gap-4">
      <Campo id={`${id}-nome`} rotulo="Nome do arquivo" ajuda="É o nome que o lead vê no WhatsApp." erro={erros.nome}>
        {(a) => <input {...a} className={`${classeCampo} ${erros.nome ? "border-perigo" : ""}`} value={r.nome} maxLength={MAX_NOME} onChange={(e) => mudar({ nome: e.target.value })} />}
      </Campo>
      <Campo
        id={`${id}-quando`}
        rotulo="Quando a IA deve enviar"
        ajuda={
          <>
            A IA lê este texto para decidir o momento. Seja específico.{" "}
            <span className={tamanho > QUANDO_USAR.max ? "text-perigo" : ""}>
              {tamanho} de {QUANDO_USAR.max}
            </span>
          </>
        }
        erro={erros.quando_usar}
      >
        {(a) => (
          <textarea
            {...a}
            rows={3}
            className={`${classeCampo} py-2.5 ${erros.quando_usar ? "border-perigo" : ""}`}
            value={r.quando}
            placeholder={SUGESTOES_QUANDO[tipo]}
            onChange={(e) => mudar({ quando: e.target.value })}
          />
        )}
      </Campo>
      {!r.quando.trim() && (
        <Botao variante="fantasma" className="self-start" onClick={() => mudar({ quando: SUGESTOES_QUANDO[tipo] })}>
          Usar a sugestão
        </Botao>
      )}
    </div>
  );
}

/** Prévia do arquivo: busca o link assinado só quando o Marcos pede para ver. */
function Previa({ midia, fechar }: { midia: Midia | null; fechar: () => void }) {
  const [estado, setEstado] = useState<{ link: string | null; erro?: string } | null>(null);
  useEffect(() => {
    if (!midia) return;
    let vale = true;
    setEstado(null);
    linkMidia(midia).then(
      (link) => vale && setEstado({ link }),
      (e: unknown) => vale && setEstado({ link: null, erro: erroDe(e) }),
    );
    return () => {
      vale = false;
    };
  }, [midia]);

  let conteudo: ReactNode = <Esqueleto className="h-40" />;
  if (midia && estado) {
    const { link, erro } = estado;
    if (erro) conteudo = <p className="m-0 text-sm">{erro}</p>;
    else if (!link) conteudo = <p className="m-0 text-sm text-suave">{MODO_DEMO ? "Na demonstração, só abre o arquivo que você enviar agora." : "O arquivo não foi encontrado."}</p>;
    else if (midia.tipo === "imagem") conteudo = <img src={link} alt={midia.nome} className="max-h-[60vh] w-full rounded-axos object-contain" />;
    else if (midia.tipo === "video") conteudo = <video src={link} controls className="max-h-[60vh] w-full rounded-axos" />;
    else if (midia.tipo === "audio") conteudo = <audio src={link} controls className="w-full" />;
    else {
      conteudo = (
        <a href={link} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-2 self-start text-ouro">
          <FileText size={16} strokeWidth={TRACO} aria-hidden="true" />
          Abrir o PDF em outra aba
        </a>
      );
    }
  }
  return (
    <Dialogo aberto={midia !== null} fechar={fechar} titulo={midia?.nome ?? ""} largura="max-w-2xl">
      <div className="flex flex-col gap-3">
        {conteudo}
        {midia && (
          <p className="m-0 text-xs text-suave">
            {ROTULO_TIPO[midia.tipo]} · {formatarTamanho(midia.tamanho_bytes)}
          </p>
        )}
      </div>
    </Dialogo>
  );
}

function ItemMidia({ m, aoMudar, aoTirar, aoVer }: { m: Midia; aoMudar: (m: Midia) => void; aoTirar: () => void; aoVer: () => void }) {
  const [editando, setEditando] = useState<Rascunho | null>(null);
  const [tentou, setTentou] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const erros = editando && tentou ? validarMidia(editando.nome, editando.quando) : {};

  const salvar = async () => {
    if (!editando) return;
    setTentou(true);
    const e = validarMidia(editando.nome, editando.quando);
    if (e.nome || e.quando_usar) return;
    setSalvando(true);
    setErro(null);
    try {
      aoMudar(await acoesMidias.editar(m.id, { nome: editando.nome.trim(), quando_usar: editando.quando.trim() }));
      setEditando(null);
      setTentou(false);
    } catch (e) {
      setErro(erroDe(e));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <li className="flex flex-col gap-3 rounded-axos border border-borda bg-cartao p-4">
      <div className="flex items-start gap-3">
        <IconeTipo tipo={m.tipo} />
        <div className="flex min-w-0 grow flex-col gap-1">
          <span className="font-semibold [overflow-wrap:anywhere]">{m.nome}</span>
          <span className="text-xs text-suave">
            {ROTULO_TIPO[m.tipo]} · {formatarTamanho(m.tamanho_bytes)} · enviado em {diaCurto(diaDe(m.criado_em))}
          </span>
        </div>
      </div>
      {editando ? (
        <div className="flex flex-col gap-3">
          <CamposMidia id={`midia-${m.id}`} tipo={m.tipo} r={editando} mudar={(x) => setEditando((r) => (r ? { ...r, ...x } : r))} erros={erros} />
          {erro && (
            <p role="alert" className="m-0 text-sm text-perigo">
              {erro}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={() => void salvar()} disabled={salvando}>
              {salvando ? "Salvando" : "Salvar"}
            </Botao>
            <Botao
              variante="fantasma"
              onClick={() => {
                setEditando(null);
                setTentou(false);
                setErro(null);
              }}
              disabled={salvando}
            >
              Cancelar
            </Botao>
          </div>
        </div>
      ) : (
        <>
          <p className="m-0 text-sm">
            <span className="text-suave">Quando usar: </span>
            {m.quando_usar}
          </p>
          <div className="flex flex-wrap gap-2">
            <Botao variante="secundario" onClick={aoVer} icone={<Eye size={16} strokeWidth={TRACO} aria-hidden="true" />} aria-label={`Ver ${m.nome}`}>
              Ver
            </Botao>
            <Botao
              variante="secundario"
              onClick={() => setEditando({ nome: m.nome, quando: m.quando_usar })}
              icone={<Pencil size={16} strokeWidth={TRACO} aria-hidden="true" />}
              aria-label={`Editar ${m.nome}`}
            >
              Editar
            </Botao>
            <Botao variante="fantasma" onClick={aoTirar} icone={<Trash2 size={16} strokeWidth={TRACO} aria-hidden="true" />} aria-label={`Tirar ${m.nome} da campanha`}>
              Tirar
            </Botao>
          </div>
        </>
      )}
    </li>
  );
}

export function AbaMidias({ campanhaId }: { campanhaId: string }) {
  const carga = useCarga(() => carregarMidias(campanhaId), [campanhaId]);
  const [lista, setLista] = useState<Midia[] | null>(null);
  const [novo, setNovo] = useState<(Rascunho & { arquivo: File; tipo: TipoMidia }) | null>(null);
  const [tentou, setTentou] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [aviso, setAviso] = useState<{ texto: string; erro?: boolean } | null>(null);
  const [arrastando, setArrastando] = useState(false);
  const [vendo, setVendo] = useState<Midia | null>(null);
  const [tirando, setTirando] = useState<Midia | null>(null);
  const [tirandoAgora, setTirandoAgora] = useState(false);
  const [erroTirar, setErroTirar] = useState<string | null>(null);
  const seletor = useRef<HTMLInputElement>(null);
  const campoNome = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (carga.dados) setLista(carga.dados);
  }, [carga.dados]);

  if (carga.estado === "erro" && !lista) return <ErroCarga mensagem={carga.erro} tentarDeNovo={carga.recarregar} />;
  if (!lista) {
    return (
      <div role="status" aria-label="Carregando os arquivos" className="flex flex-col gap-3 pt-6">
        <Esqueleto className="h-32" />
        <Esqueleto className="h-24" />
      </div>
    );
  }

  const cheio = lista.length >= MAX_POR_CAMPANHA;
  const errosNovo = novo && tentou ? validarMidia(novo.nome, novo.quando) : {};

  const escolher = (arquivo: File | undefined) => {
    if (!arquivo) return;
    const erro = conferirArquivo(arquivo, lista.length);
    if (erro) {
      setAviso({ texto: erro, erro: true });
      return;
    }
    setAviso(null);
    setTentou(false);
    setNovo({ arquivo, tipo: tipoDoArquivo(arquivo.name)!, nome: nomeSemExtensao(arquivo.name), quando: "" });
    setTimeout(() => campoNome.current?.querySelector("input")?.focus(), 0);
  };

  const soltar = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setArrastando(false);
    if (!cheio && !enviando) escolher(e.dataTransfer.files[0]);
  };

  const enviar = async () => {
    if (!novo) return;
    setTentou(true);
    const e = validarMidia(novo.nome, novo.quando);
    if (e.nome || e.quando_usar) return;
    setEnviando(true);
    setAviso(null);
    try {
      const m = await acoesMidias.enviar(campanhaId, novo.arquivo, novo.nome.trim(), novo.quando.trim());
      setLista((l) => [...(l ?? []), m]);
      setNovo(null);
      setTentou(false);
      setAviso({ texto: `${m.nome} entrou na campanha. A IA já pode enviar nas próximas respostas.` });
    } catch (erro) {
      setAviso({ texto: erroDe(erro), erro: true });
    } finally {
      setEnviando(false);
    }
  };

  const tirar = async () => {
    if (!tirando) return;
    setTirandoAgora(true);
    setErroTirar(null);
    try {
      await acoesMidias.apagar(tirando.id);
      setLista((l) => (l ?? []).filter((x) => x.id !== tirando.id));
      setAviso({ texto: `${tirando.nome} saiu da campanha.` });
      setTirando(null);
    } catch (e) {
      setErroTirar(erroDe(e));
    } finally {
      setTirandoAgora(false);
    }
  };

  return (
    <div className="flex max-w-3xl flex-col gap-6 pt-6">
      <div className="flex flex-col gap-2 rounded-axos border border-borda bg-cartao p-4 text-sm">
        <p className="m-0">
          A IA envia estes arquivos <strong>durante a conversa</strong>, depois que o lead responde, quando o momento combina com o "quando usar". A primeira mensagem e os lembretes continuam só com texto.
        </p>
        <p className="m-0 text-suave">Cada arquivo é salvo na hora e não depende do botão Salvar da campanha. No máximo um arquivo por resposta, e a IA não repete o mesmo arquivo na conversa.</p>
      </div>

      {!novo && (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (!cheio) setArrastando(true);
          }}
          onDragLeave={() => setArrastando(false)}
          onDrop={soltar}
          className={`flex flex-col items-center gap-3 rounded-axos border border-dashed p-6 text-center ${arrastando ? "border-ouro bg-destaque" : "border-borda"}`}
        >
          <Upload size={24} strokeWidth={TRACO} aria-hidden="true" className="text-suave" />
          <p className="m-0 text-sm">{cheio ? `A campanha já tem ${MAX_POR_CAMPANHA} arquivos. Tire um para enviar outro.` : "Arraste um arquivo para cá ou escolha no computador."}</p>
          <Botao variante="principal" onClick={() => seletor.current?.click()} disabled={cheio} aria-describedby="midias-aceitos">
            Escolher arquivo
          </Botao>
          <input
            ref={seletor}
            type="file"
            accept={ACEITA}
            className="sr-only"
            tabIndex={-1}
            aria-hidden="true"
            onChange={(e) => {
              escolher(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <p id="midias-aceitos" className="m-0 text-xs text-suave">
            {TEXTO_ACEITOS} {lista.length} de {MAX_POR_CAMPANHA} arquivos.
          </p>
        </div>
      )}

      {novo && (
        <section aria-labelledby="midia-nova-titulo" className="flex flex-col gap-4 rounded-axos border border-ouro bg-cartao p-4">
          <h2 id="midia-nova-titulo" className="m-0 text-base font-semibold">
            Arquivo novo
          </h2>
          <div className="flex items-center gap-3">
            <IconeTipo tipo={novo.tipo} />
            <span className="flex min-w-0 flex-col">
              <span className="text-sm [overflow-wrap:anywhere]">{novo.arquivo.name}</span>
              <span className="text-xs text-suave">
                {ROTULO_TIPO[novo.tipo]} · {formatarTamanho(novo.arquivo.size)}
              </span>
            </span>
          </div>
          <div ref={campoNome}>
            <CamposMidia id="midia-nova" tipo={novo.tipo} r={novo} mudar={(x) => setNovo((n) => (n ? { ...n, ...x } : n))} erros={errosNovo} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={() => void enviar()} disabled={enviando} icone={<Upload size={16} strokeWidth={TRACO} aria-hidden="true" />}>
              {enviando ? "Enviando" : "Enviar arquivo"}
            </Botao>
            <Botao variante="fantasma" onClick={() => setNovo(null)} disabled={enviando}>
              Cancelar
            </Botao>
          </div>
        </section>
      )}

      {aviso && (
        <p role={aviso.erro ? "alert" : "status"} className={`m-0 rounded-axos border px-4 py-3 text-sm ${aviso.erro ? "border-perigo" : "border-borda bg-destaque"}`}>
          {aviso.texto}
        </p>
      )}

      <section aria-labelledby="midias-titulo" className="flex flex-col gap-3">
        <h2 id="midias-titulo" className="m-0 text-base font-semibold">
          Arquivos da campanha ({lista.length})
        </h2>
        {lista.length === 0 ? (
          <p className="m-0 text-sm text-suave">Nenhum arquivo ainda. Boas opções: uma apresentação em PDF, um vídeo curto do sistema funcionando ou um áudio seu explicando o produto.</p>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {lista.map((m) => (
              <ItemMidia
                key={m.id}
                m={m}
                aoMudar={(novoM) => setLista((l) => (l ?? []).map((x) => (x.id === novoM.id ? novoM : x)))}
                aoTirar={() => {
                  setErroTirar(null);
                  setTirando(m);
                }}
                aoVer={() => setVendo(m)}
              />
            ))}
          </ul>
        )}
      </section>

      <Previa midia={vendo} fechar={() => setVendo(null)} />

      <Dialogo aberto={tirando !== null} fechar={() => !tirandoAgora && setTirando(null)} titulo="Tirar o arquivo da campanha?">
        <div className="flex flex-col gap-4">
          <p className="m-0">
            A IA para de enviar <strong>{tirando?.nome}</strong>. Quem já recebeu continua com o arquivo no WhatsApp.
          </p>
          {erroTirar && (
            <p role="alert" className="m-0 text-sm text-perigo">
              {erroTirar}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Botao variante="principal" onClick={() => void tirar()} disabled={tirandoAgora}>
              {tirandoAgora ? "Tirando" : "Tirar da campanha"}
            </Botao>
            <Botao variante="fantasma" onClick={() => setTirando(null)} disabled={tirandoAgora}>
              Cancelar
            </Botao>
          </div>
        </div>
      </Dialogo>
    </div>
  );
}
