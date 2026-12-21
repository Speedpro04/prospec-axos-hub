/** As quatro abas de formulário da campanha: Geral, Roteiro, Envio e Follow-up. */
import { TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { classeCampo } from "../../componentes/CampoSenha";
import { Botao } from "../../componentes/ui/Botao";
import {
  AQUECIMENTO_INICIAL,
  AQUECIMENTO_PASSO,
  DIAS_SEMANA,
  LIMITE_ROTEIRO,
  MODELO_ROTEIRO,
  TETO,
  diaDoTeto,
  limiteDoDia,
  textoJanela,
  validar,
  type Erros,
  type Formulario,
} from "../../dados/campanhas";
import { diaCurto, diaDe, numero } from "../../lib/formato";
import { PRODUTOS, infoProduto } from "../../lib/produtos";

export interface PropsAba {
  f: Formulario;
  mudar: (m: Partial<Formulario>) => void;
  erros: Erros;
  /** produto só se escolhe ao criar */
  nova: boolean;
  /** de quando conta o aquecimento salvo (para a prévia) */
  aquecimentoDesde: string | null;
}

interface PropsCampo {
  id: string;
  rotulo: string;
  ajuda?: ReactNode;
  erro?: string;
  children: (attrs: { id: string; "aria-describedby"?: string; "aria-invalid"?: true }) => ReactNode;
  className?: string;
}

/** Rótulo, ajuda e erro ligados ao campo (aria-describedby). */
export function Campo({ id, rotulo, ajuda, erro, children, className = "" }: PropsCampo) {
  const descritos = [ajuda ? `${id}-ajuda` : "", erro ? `${id}-erro` : ""].filter(Boolean).join(" ");
  return (
    <div className={`flex flex-col gap-1.5 ${className}`}>
      <label htmlFor={id} className="text-sm font-medium">
        {rotulo}
      </label>
      {children({ id, "aria-describedby": descritos || undefined, "aria-invalid": erro ? true : undefined })}
      {ajuda && (
        <p id={`${id}-ajuda`} className="m-0 text-xs text-suave">
          {ajuda}
        </p>
      )}
      {erro && (
        <p id={`${id}-erro`} className="m-0 text-xs text-perigo">
          {erro}
        </p>
      )}
    </div>
  );
}

const classeErro = (erro?: string) => (erro ? "border-perigo" : "");
const inteiro = (v: string) => (v === "" ? Number.NaN : Number(v));

/** Liga/desliga com texto ao lado, alvo de 44px. */
export function Chave({ marcado, mudar, rotulo, ajuda, id }: { marcado: boolean; mudar: (v: boolean) => void; rotulo: string; ajuda?: string; id: string }) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="inline-flex min-h-11 cursor-pointer items-center gap-3 self-start">
        <input id={id} type="checkbox" role="switch" checked={marcado} onChange={(e) => mudar(e.target.checked)} className="peer sr-only" aria-describedby={ajuda ? `${id}-ajuda` : undefined} />
        <span
          aria-hidden="true"
          className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-axos border transition-colors peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-ouro ${
            marcado ? "border-sucesso bg-sucesso/25" : "border-borda bg-fundo"
          }`}
        >
          <span className={`absolute size-4 rounded-axos transition-transform ${marcado ? "translate-x-6 bg-sucesso" : "translate-x-1 bg-suave"}`} />
        </span>
        <span className="text-sm font-medium">{rotulo}</span>
      </label>
      {ajuda && (
        <p id={`${id}-ajuda`} className="m-0 text-xs text-suave">
          {ajuda}
        </p>
      )}
    </div>
  );
}

function Bloco({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <fieldset className="m-0 flex min-w-0 flex-col gap-4 rounded-axos border border-borda p-5">
      <legend className="px-1 text-sm font-semibold">{titulo}</legend>
      {children}
    </fieldset>
  );
}

// --- Geral -----------------------------------------------------------------------------

export function AbaGeral({ f, mudar, erros, nova }: PropsAba) {
  return (
    <div className="grid max-w-3xl gap-5">
      <Campo id="nome" rotulo="Nome da campanha" erro={erros.nome} ajuda="Só para você: o lead não vê.">
        {(a) => <input {...a} value={f.nome} maxLength={120} onChange={(e) => mudar({ nome: e.target.value })} className={`${classeCampo} ${classeErro(erros.nome)}`} />}
      </Campo>

      {nova ? (
        <fieldset className="m-0 flex flex-col gap-2 border-0 p-0">
          <legend className="mb-1.5 p-0 text-sm font-medium">Produto</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {PRODUTOS.map((p) => (
              <label
                key={p.id}
                className={`flex min-h-11 cursor-pointer items-center gap-3 rounded-axos border px-3 py-2 ${f.produto === p.id ? "border-ouro bg-destaque" : "border-borda hover:bg-destaque"}`}
              >
                <input type="radio" name="produto" value={p.id} checked={f.produto === p.id} onChange={() => mudar({ produto: p.id })} className="accent-ouro" />
                <span className="flex flex-col">
                  <span className="text-sm font-medium">{p.nome}</span>
                  <span className="text-xs text-suave">Perfil {p.perfil}</span>
                </span>
              </label>
            ))}
          </div>
          <p className="m-0 text-xs text-suave">O produto não muda depois de criada a campanha.</p>
        </fieldset>
      ) : (
        <div className="flex flex-col gap-1">
          <span className="text-sm font-medium">Produto</span>
          <span>{infoProduto(f.produto).nome}</span>
          <span className="text-xs text-suave">O produto não muda depois de criada. Para outro produto, crie uma campanha nova.</span>
        </div>
      )}

      <Campo
        id="instancia"
        rotulo="Instância da Evolution"
        erro={erros.instancia_evolution}
        ajuda="O número de WhatsApp que envia. Cada produto tem o seu, e só uma campanha fica ativa por número."
      >
        {(a) => (
          <input
            {...a}
            value={f.instancia_evolution}
            maxLength={100}
            autoComplete="off"
            spellCheck={false}
            onChange={(e) => mudar({ instancia_evolution: e.target.value })}
            className={`${classeCampo} ${classeErro(erros.instancia_evolution)}`}
          />
        )}
      </Campo>

      <div className="grid gap-5 md:grid-cols-2">
        <Campo id="atendente" rotulo="Quem assina as mensagens" erro={erros.nome_atendente} ajuda="A IA escreve em primeira pessoa com este nome. Exemplo: Marcos.">
          {(a) => (
            <input {...a} value={f.nome_atendente} maxLength={80} onChange={(e) => mudar({ nome_atendente: e.target.value })} className={`${classeCampo} ${classeErro(erros.nome_atendente)}`} />
          )}
        </Campo>
        <Campo id="site" rotulo="Site (opcional)" erro={erros.site_url} ajuda="A IA manda quando o lead pede para ver mais.">
          {(a) => (
            <input {...a} type="url" inputMode="url" value={f.site_url} maxLength={300} placeholder="https://" onChange={(e) => mudar({ site_url: e.target.value })} className={`${classeCampo} ${classeErro(erros.site_url)}`} />
          )}
        </Campo>
      </div>

      <Campo id="objetivo" rotulo="Objetivo da conversa" erro={erros.objetivo} ajuda="O que conta como sucesso. Exemplo: agendar uma call de 15 minutos com o Marcos.">
        {(a) => (
          <textarea
            {...a}
            value={f.objetivo}
            maxLength={500}
            rows={2}
            onChange={(e) => mudar({ objetivo: e.target.value })}
            className={`${classeCampo} min-h-20 py-2 ${classeErro(erros.objetivo)}`}
          />
        )}
      </Campo>
    </div>
  );
}

// --- Roteiro ---------------------------------------------------------------------------

const CITA_VALOR = /R\$\s?\d|\d+(?:[.,]\d+)?\s?(?:reais|mil)\b/i;

export function AbaRoteiro({ f, mudar, erros }: PropsAba) {
  const tamanho = f.roteiro.length;
  const perto = tamanho > LIMITE_ROTEIRO * 0.9;
  return (
    <div className="flex max-w-4xl flex-col gap-4">
      <div role="note" className="flex items-start gap-3 rounded-axos border border-ouro/60 bg-destaque p-4">
        <TriangleAlert size={18} strokeWidth={1.5} aria-hidden="true" className="mt-0.5 shrink-0 text-ouro" />
        <p className="m-0 text-sm">
          <strong className="font-semibold">Não coloque preço que não esteja aprovado.</strong> A IA usa este texto como verdade e repete o que estiver aqui para o lead.
        </p>
      </div>

      <Campo
        id="roteiro"
        rotulo="Roteiro da IA"
        erro={erros.roteiro}
        ajuda="Produto, público, dores e as perguntas de qualificação numeradas (1., 2., 3.). A IA faz uma pergunta por vez."
      >
        {(a) => (
          <textarea
            {...a}
            value={f.roteiro}
            onChange={(e) => mudar({ roteiro: e.target.value })}
            spellCheck
            className={`${classeCampo} min-h-[28rem] resize-y py-3 text-sm leading-relaxed ${classeErro(erros.roteiro)}`}
          />
        )}
      </Campo>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className={`text-xs tabular-nums ${tamanho > LIMITE_ROTEIRO ? "text-perigo" : perto ? "text-texto" : "text-suave"}`}>
          {numero(tamanho)} de {numero(LIMITE_ROTEIRO)} caracteres
        </span>
        {!f.roteiro.trim() && (
          <Botao onClick={() => mudar({ roteiro: MODELO_ROTEIRO })}>Começar pela estrutura sugerida</Botao>
        )}
      </div>

      {CITA_VALOR.test(f.roteiro) && (
        <p role="status" className="m-0 flex items-start gap-2 text-sm">
          <span aria-hidden="true" className="mt-1.5 size-1.5 shrink-0 rounded-full bg-ouro" />
          O roteiro cita valores em dinheiro. Confira se esse preço está aprovado antes de salvar.
        </p>
      )}
    </div>
  );
}

// --- Envio -----------------------------------------------------------------------------

const minutos = (t: string) => {
  const [h, m] = t.split(":").map(Number);
  return h * 60 + m;
};

/** Quantos envios cabem no horário com o intervalo médio (para avisar se o limite não fecha). */
export function capacidade(f: Formulario): number {
  const janela = minutos(f.janela_fim) - minutos(f.janela_inicio);
  const pausa = f.com_pausa ? minutos(f.pausa_almoco_fim) - minutos(f.pausa_almoco_inicio) : 0;
  const media = (f.intervalo_min_min + f.intervalo_max_min) / 2;
  if (!(janela > 0) || !(media > 0)) return 0;
  return Math.max(0, Math.floor((janela - Math.max(0, pausa)) / media));
}

export function AbaEnvio({ f, mudar, erros, aquecimentoDesde }: PropsAba) {
  const hoje = diaDe(new Date());
  const desde = f.aquecimento && aquecimentoDesde ? aquecimentoDesde : hoje;
  const limiteValido = Number.isInteger(f.limite_diario) && f.limite_diario >= 1;
  const hojeAte = limiteValido ? limiteDoDia({ ...f, aquecimento_desde: desde }, hoje) : null;
  const teto = limiteValido ? diaDoTeto({ ...f, aquecimento_desde: desde }) : null;
  // conta com todos os erros, mesmo os que ainda não aparecem (só aparecem ao salvar)
  const invalidos = Object.keys(validar(f));
  const horarioOk = !invalidos.some((k) => k.startsWith("janela") || k.startsWith("pausa") || k === "dias_semana");
  const cabe = horarioOk && !invalidos.some((k) => k.startsWith("intervalo")) ? capacidade(f) : null;
  const alternar = (n: number) =>
    mudar({ dias_semana: f.dias_semana.includes(n) ? f.dias_semana.filter((d) => d !== n) : [...f.dias_semana, n].sort((a, b) => a - b) });

  return (
    <div className="grid max-w-4xl gap-5">
      <Bloco titulo="Quantidade por dia">
        <Campo id="limite" rotulo="Limite de abordagens novas por dia" erro={erros.limite_diario} ajuda={`Teto do produto: ${TETO} por dia. Respostas e lembretes não contam.`}>
          {(a) => (
            <input
              {...a}
              type="number"
              inputMode="numeric"
              min={1}
              max={TETO}
              value={Number.isNaN(f.limite_diario) ? "" : f.limite_diario}
              onChange={(e) => mudar({ limite_diario: inteiro(e.target.value) })}
              className={`${classeCampo} max-w-40 tabular-nums ${classeErro(erros.limite_diario)}`}
            />
          )}
        </Campo>
        <Chave
          id="aquecimento"
          marcado={f.aquecimento}
          mudar={(v) => mudar({ aquecimento: v })}
          rotulo="Aquecimento automático do chip"
          ajuda={`Começa em ${AQUECIMENTO_INICIAL} por dia e sobe ${AQUECIMENTO_PASSO} por semana até o limite. Religar recomeça do ${AQUECIMENTO_INICIAL}.`}
        />
        {hojeAte !== null && (
          <p className="m-0 rounded-axos bg-destaque px-4 py-3 text-sm">
            {f.aquecimento
              ? hojeAte >= f.limite_diario
                ? `Aquecido: até ${f.limite_diario} por dia.`
                : `Hoje: até ${hojeAte} por dia. Chega a ${f.limite_diario} em ${diaCurto(teto!)}.`
              : `Limite fixo: até ${f.limite_diario} por dia desde o primeiro dia.`}
            {!f.aquecimento && f.limite_diario > AQUECIMENTO_INICIAL && " Num chip novo, isso é arriscado: o WhatsApp pode bloquear o número."}
          </p>
        )}
      </Bloco>

      <Bloco titulo="Horário">
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo id="janela-inicio" rotulo="Começa às" erro={erros.janela_inicio}>
            {(a) => <input {...a} type="time" value={f.janela_inicio} onChange={(e) => mudar({ janela_inicio: e.target.value })} className={`${classeCampo} ${classeErro(erros.janela_inicio)}`} />}
          </Campo>
          <Campo id="janela-fim" rotulo="Termina às" erro={erros.janela_fim}>
            {(a) => <input {...a} type="time" value={f.janela_fim} onChange={(e) => mudar({ janela_fim: e.target.value })} className={`${classeCampo} ${classeErro(erros.janela_fim)}`} />}
          </Campo>
        </div>
        <Chave id="pausa" marcado={f.com_pausa} mudar={(v) => mudar({ com_pausa: v })} rotulo="Pausa de almoço" ajuda="Divide o dia em dois horários de envio." />
        {f.com_pausa && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Campo id="pausa-inicio" rotulo="Pausa de" erro={erros.pausa_almoco_inicio}>
              {(a) => <input {...a} type="time" value={f.pausa_almoco_inicio} onChange={(e) => mudar({ pausa_almoco_inicio: e.target.value })} className={`${classeCampo} ${classeErro(erros.pausa_almoco_fim)}`} />}
            </Campo>
            <Campo id="pausa-fim" rotulo="até" erro={erros.pausa_almoco_fim}>
              {(a) => <input {...a} type="time" value={f.pausa_almoco_fim} onChange={(e) => mudar({ pausa_almoco_fim: e.target.value })} className={`${classeCampo} ${classeErro(erros.pausa_almoco_fim)}`} />}
            </Campo>
          </div>
        )}

        <fieldset className="m-0 flex flex-col gap-2 border-0 p-0" aria-describedby={erros.dias_semana ? "dias-erro" : undefined}>
          <legend className="mb-1.5 p-0 text-sm font-medium">Dias da semana</legend>
          <div className="flex flex-wrap gap-2">
            {DIAS_SEMANA.map((d) => {
              const marcado = f.dias_semana.includes(d.n);
              return (
                <button
                  key={d.n}
                  type="button"
                  aria-pressed={marcado}
                  aria-label={d.nome}
                  onClick={() => alternar(d.n)}
                  className={`min-h-11 min-w-14 rounded-axos border px-3 text-sm ${marcado ? "border-ouro bg-destaque font-semibold text-texto" : "border-borda text-suave hover:bg-destaque hover:text-texto"}`}
                >
                  {d.curto}
                </button>
              );
            })}
          </div>
          {erros.dias_semana && (
            <p id="dias-erro" className="m-0 text-xs text-perigo">
              {erros.dias_semana}
            </p>
          )}
        </fieldset>

        {horarioOk && (
          <p className="m-0 text-sm text-suave">
            Envia em: <span className="text-texto">{textoJanela({ ...f, pausa_almoco_inicio: f.com_pausa ? f.pausa_almoco_inicio : null, pausa_almoco_fim: f.com_pausa ? f.pausa_almoco_fim : null })}</span>
            {" "}(horário de Brasília)
          </p>
        )}
      </Bloco>

      <Bloco titulo="Intervalo entre abordagens">
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo id="intervalo-min" rotulo="Mínimo (minutos)" erro={erros.intervalo_min_min}>
            {(a) => (
              <input {...a} type="number" inputMode="numeric" min={1} max={60} value={Number.isNaN(f.intervalo_min_min) ? "" : f.intervalo_min_min} onChange={(e) => mudar({ intervalo_min_min: inteiro(e.target.value) })} className={`${classeCampo} tabular-nums ${classeErro(erros.intervalo_min_min)}`} />
            )}
          </Campo>
          <Campo id="intervalo-max" rotulo="Máximo (minutos)" erro={erros.intervalo_max_min}>
            {(a) => (
              <input {...a} type="number" inputMode="numeric" min={1} max={60} value={Number.isNaN(f.intervalo_max_min) ? "" : f.intervalo_max_min} onChange={(e) => mudar({ intervalo_max_min: inteiro(e.target.value) })} className={`${classeCampo} tabular-nums ${classeErro(erros.intervalo_max_min)}`} />
            )}
          </Campo>
        </div>
        <p className="m-0 text-xs text-suave">A cada abordagem o sistema sorteia uma espera entre os dois. Recomendado: de 3 a 8 minutos.</p>
        {cabe !== null && hojeAte !== null && cabe < hojeAte && (
          <p role="status" className="m-0 flex items-start gap-2 text-sm">
            <span aria-hidden="true" className="mt-1.5 size-1.5 shrink-0 rounded-full bg-ouro" />
            Com esse horário e esse intervalo cabem cerca de {cabe} abordagens por dia, menos que o limite de hoje ({hojeAte}).
          </p>
        )}
      </Bloco>
    </div>
  );
}

// --- Follow-up -------------------------------------------------------------------------

export function AbaFollowup({ f, mudar, erros }: PropsAba) {
  return (
    <div className="grid max-w-3xl gap-5">
      <Chave
        id="followup"
        marcado={f.com_followup}
        mudar={(v) => mudar({ com_followup: v })}
        rotulo="Mandar lembrete para quem não respondeu"
        ajuda="A IA escreve um lembrete curto, sem repetir a primeira mensagem. Quem pediu para parar nunca recebe."
      />
      {f.com_followup && (
        <Bloco titulo="Lembretes">
          <Campo id="followup-1" rotulo="1º lembrete: dias depois da abordagem" erro={erros.followup_1}>
            {(a) => (
              <input {...a} type="number" inputMode="numeric" min={1} max={30} value={Number.isNaN(f.followup_1) ? "" : f.followup_1} onChange={(e) => mudar({ followup_1: inteiro(e.target.value) })} className={`${classeCampo} max-w-40 tabular-nums ${classeErro(erros.followup_1)}`} />
            )}
          </Campo>
          <Chave id="followup-2-ligado" marcado={f.followup_2 !== null} mudar={(v) => mudar({ followup_2: v ? Math.min(30, (Number.isNaN(f.followup_1) ? 2 : f.followup_1) + 3) : null })} rotulo="2º lembrete" />
          {f.followup_2 !== null && (
            <Campo id="followup-2" rotulo="2º lembrete: dias depois da abordagem" erro={erros.followup_2}>
              {(a) => (
                <input {...a} type="number" inputMode="numeric" min={1} max={30} value={Number.isNaN(f.followup_2!) ? "" : f.followup_2!} onChange={(e) => mudar({ followup_2: inteiro(e.target.value) })} className={`${classeCampo} max-w-40 tabular-nums ${classeErro(erros.followup_2)}`} />
              )}
            </Campo>
          )}
        </Bloco>
      )}
      <p className="m-0 text-sm text-suave">
        {f.com_followup
          ? "Os dias contam a partir da primeira mensagem. Três dias depois do último lembrete sem resposta, o lead vai para Sem resposta."
          : "Sem lembrete, o lead vai para Sem resposta três dias depois da primeira mensagem."}{" "}
        Os lembretes saem no mesmo horário dos envios e não contam no limite do dia.
      </p>
    </div>
  );
}
