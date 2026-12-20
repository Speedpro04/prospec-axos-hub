/**
 * Atividade por dia: enviados (barra contornada, contexto) e respostas (dourado sólido, foco).
 * Hover ou setas do teclado mostram a leitura do dia; "Ver tabela" mostra os números.
 */
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import type { Dia } from "../../dados/medicoes";
import { diaCurto, diaDaSemana, numero } from "../../lib/formato";

const A = 240;
const M = { topo: 12, dir: 8, base: 28, esq: 32 };
const CHAO = A - M.base;
const ALTURA = CHAO - M.topo;

/** Largura real do contêiner: o SVG desenha em pixels, então o texto fica sempre no tamanho certo. */
function useLargura<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [largura, setLargura] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const obs = new ResizeObserver(([e]) => setLargura(Math.round(e.contentRect.width)));
    obs.observe(el);
    return () => obs.disconnect();
  }, []);
  return [ref, largura] as const;
}

function escala(maximo: number): number[] {
  const passo = maximo <= 10 ? 5 : maximo <= 20 ? 5 : maximo <= 50 ? 10 : 25;
  const topo = Math.max(passo, Math.ceil(maximo / passo) * passo);
  return Array.from({ length: topo / passo + 1 }, (_, i) => i * passo);
}

/** Barra com cantos de 4px só em cima, apoiada na linha de base. */
function barra(x: number, largura: number, altura: number): string {
  if (altura <= 0) return "";
  const r = Math.min(4, altura, largura / 2);
  const y = CHAO - altura;
  return `M${x},${CHAO}V${y + r}Q${x},${y} ${x + r},${y}H${x + largura - r}Q${x + largura},${y} ${x + largura},${y + r}V${CHAO}Z`;
}

export function GraficoAtividade({ dias }: { dias: Dia[] }) {
  const [ativo, setAtivo] = useState<number | null>(null);
  const [tabela, setTabela] = useState(false);
  const idLegenda = useId();
  const [ref, medida] = useLargura<HTMLDivElement>();
  const L = Math.max(280, medida);
  const marcas = escala(Math.max(1, ...dias.map((d) => Math.max(d.enviados, d.respostas))));
  const topo = marcas[marcas.length - 1];
  const y = (v: number) => (v / topo) * ALTURA;
  const faixa = (L - M.esq - M.dir) / dias.length;
  const largura = Math.max(2, Math.min(14, (faixa - 6) / 2));
  const passoRotulo = Math.max(1, Math.ceil(44 / faixa)); // rótulos com ~44px de espaço
  const leitura = ativo === null ? null : dias[ativo];

  const teclado = (e: KeyboardEvent) => {
    if (e.key === "ArrowRight") setAtivo((a) => Math.min(dias.length - 1, (a ?? -1) + 1));
    else if (e.key === "ArrowLeft") setAtivo((a) => Math.max(0, (a ?? dias.length) - 1));
    else if (e.key === "Escape") setAtivo(null);
    else return;
    e.preventDefault();
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ul id={idLegenda} className="m-0 flex list-none gap-4 p-0 text-xs text-suave">
          <li className="flex items-center gap-2">
            <span aria-hidden="true" className="h-3 w-3 rounded-[2px] border border-suave bg-destaque" /> Enviados
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden="true" className="h-3 w-3 rounded-[2px] bg-ouro" /> Respostas
          </li>
        </ul>
        <button
          type="button"
          onClick={() => setTabela((t) => !t)}
          aria-pressed={tabela}
          className="min-h-11 px-2 text-xs font-medium text-ouro hover:underline"
        >
          {tabela ? "Ver gráfico" : "Ver tabela"}
        </button>
      </div>

      <div ref={ref}>
      {tabela ? (
        <div className="max-h-72 overflow-auto">
          <table className="w-full border-collapse text-sm">
            <caption className="sr-only">Enviados e respostas por dia</caption>
            <thead>
              <tr className="text-left text-xs text-suave">
                <th className="border-b border-borda py-2 font-medium">Dia</th>
                <th className="border-b border-borda py-2 text-right font-medium">Enviados</th>
                <th className="border-b border-borda py-2 text-right font-medium">Respostas</th>
              </tr>
            </thead>
            <tbody>
              {dias.map((d) => (
                <tr key={d.dia}>
                  <td className="border-b border-borda py-2">
                    {diaCurto(d.dia)} <span className="text-suave">{diaDaSemana(d.dia)}</span>
                  </td>
                  <td className="border-b border-borda py-2 text-right tabular-nums">{numero(d.enviados)}</td>
                  <td className="border-b border-borda py-2 text-right tabular-nums">{numero(d.respostas)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="relative">
          <svg
            width={L}
            height={A}
            viewBox={`0 0 ${L} ${A}`}
            className="block outline-none"
            role="img"
            aria-label={`Enviados e respostas por dia nos últimos ${dias.length} dias. Use as setas para ler cada dia.`}
            aria-describedby={idLegenda}
            tabIndex={0}
            onKeyDown={teclado}
            onMouseLeave={() => setAtivo(null)}
            onBlur={() => setAtivo(null)}
          >
            {marcas.map((m) => (
              <g key={m}>
                <line x1={M.esq} x2={L - M.dir} y1={CHAO - y(m)} y2={CHAO - y(m)} stroke="var(--prospector-border)" strokeWidth={1} />
                <text x={M.esq - 8} y={CHAO - y(m) + 4} textAnchor="end" fontSize={11} fill="var(--prospector-text-muted)">
                  {m}
                </text>
              </g>
            ))}
            {dias.map((d, i) => {
              const x0 = M.esq + i * faixa;
              const xEnv = x0 + faixa / 2 - largura - 1;
              const xResp = x0 + faixa / 2 + 1; // 2px de respiro entre as barras
              return (
                <g key={d.dia}>
                  {ativo === i && <rect x={x0} y={M.topo} width={faixa} height={ALTURA} fill="var(--prospector-raised)" />}
                  <path d={barra(xEnv, largura, y(d.enviados))} fill="var(--prospector-raised)" stroke="var(--prospector-text-muted)" strokeWidth={1} />
                  <path d={barra(xResp, largura, y(d.respostas))} fill="var(--axos-color-gold)" />
                  {i % passoRotulo === 0 && (
                    <text x={x0 + faixa / 2} y={A - 8} textAnchor="middle" fontSize={11} fill="var(--prospector-text-muted)">
                      {diaCurto(d.dia)}
                    </text>
                  )}
                  <rect x={x0} y={0} width={faixa} height={A} fill="transparent" onMouseEnter={() => setAtivo(i)} />
                </g>
              );
            })}
          </svg>
          {leitura && ativo !== null && (
            <div
              role="status"
              className="pointer-events-none absolute top-2 flex flex-col gap-0.5 rounded-axos border border-borda bg-fundo px-3 py-2 text-xs shadow-lg"
              style={{
                left: M.esq + (ativo + 0.5) * faixa,
                transform: ativo > dias.length / 2 ? "translateX(calc(-100% - 12px))" : "translateX(12px)",
              }}
            >
              <span className="font-semibold">
                {diaCurto(leitura.dia)} · {diaDaSemana(leitura.dia)}
              </span>
              <span className="text-suave">
                Enviados <strong className="font-semibold text-texto">{numero(leitura.enviados)}</strong>
              </span>
              <span className="text-suave">
                Respostas <strong className="font-semibold text-ouro">{numero(leitura.respostas)}</strong>
              </span>
            </div>
          )}
        </div>
      )}
      </div>
    </div>
  );
}
