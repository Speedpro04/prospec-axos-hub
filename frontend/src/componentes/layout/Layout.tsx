import {
  ChartColumn,
  Ellipsis,
  LogOut,
  Megaphone,
  MessagesSquare,
  Pickaxe,
  Settings,
  ShieldCheck,
  TriangleAlert,
  Users,
  WifiOff,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { contarHumanos } from "../../dados/fonte";
import { conexaoDo, type EstadoItem } from "../../dados/verificacoes";
import { useSessao } from "../../estado/sessao";
import { useVerificacoes } from "../../estado/verificacoes";
import { PRODUTOS } from "../../lib/produtos";
import { MODO_DEMO } from "../../lib/supabase";
import { Marca } from "../Marca";
import { useCarga } from "../../lib/useCarga";

interface ItemMenu {
  para: string;
  rotulo: string;
  Icone: LucideIcon;
  contador?: number;
}

const TRACO = 1.5;

function ItemLateral({ item }: { item: ItemMenu }) {
  const { para, rotulo, Icone, contador } = item;
  return (
    <NavLink
      to={para}
      end={para === "/"}
      title={rotulo}
      className={({ isActive }) =>
        [
          "flex min-h-11 items-center gap-3 rounded-axos px-3 no-underline transition-colors md:max-lg:justify-center lg:justify-start",
          isActive
            ? "bg-menu-ativo font-semibold text-menu-texto shadow-[inset_3px_0_0_var(--axos-color-gold)]"
            : "font-medium text-menu-suave hover:text-menu-texto",
        ].join(" ")
      }
    >
      {({ isActive }) => (
        <>
          <Icone size={18} strokeWidth={TRACO} aria-hidden="true" className={isActive ? "text-ouro" : ""} />
          <span className="grow md:max-lg:sr-only">{rotulo}</span>
          {!!contador && (
            <span
              aria-label={`${contador} esperando você`}
              className="min-w-5 rounded-axos bg-ouro px-1.5 text-center text-xs font-semibold text-navy md:max-lg:hidden"
            >
              {contador}
            </span>
          )}
        </>
      )}
    </NavLink>
  );
}

const COR_CONEXAO: Record<EstadoItem, [string, string]> = {
  ok: ["bg-sucesso", "conectado"],
  atencao: ["bg-ouro", "conectando"],
  falha: ["bg-perigo", "desconectado"],
  info: ["bg-menu-suave", "sem campanha"],
};

function StatusNumeros() {
  const v = useVerificacoes();
  return (
    <div className="flex flex-col md:max-lg:items-center">
      <span className="text-xs font-medium text-menu-suave md:max-lg:sr-only">Números de WhatsApp</span>
      {PRODUTOS.map((p) => {
        const estado = conexaoDo(v.dados ?? null, p.id);
        const [cor, texto] = estado
          ? COR_CONEXAO[estado]
          : ["bg-menu-suave", v.estado === "erro" ? "sem consulta" : "verificando"];
        return (
          <Link
            key={p.id}
            to="/verificacoes"
            title={`${p.nome} · ${texto}`}
            className="flex min-h-11 items-center gap-2 text-[13px] text-menu-texto no-underline"
          >
            <span aria-hidden="true" className={`size-2 shrink-0 rounded-full ${cor}`} />
            <span className="md:max-lg:sr-only">
              {p.nome} · {texto}
            </span>
          </Link>
        );
      })}
    </div>
  );
}

function MenuLateral({ itens }: { itens: ItemMenu[] }) {
  const { operador, sair } = useSessao();
  return (
    <nav
      aria-label="Menu principal"
      className="sticky top-0 hidden h-screen shrink-0 flex-col gap-6 border-r border-menu-borda bg-menu px-2 py-6 md:flex md:w-16 lg:w-60 lg:px-4"
    >
      <div className="md:max-lg:text-center lg:-mx-1">
        <Marca className="md:max-lg:hidden" />
        <Marca curta className="hidden md:max-lg:inline" />
      </div>

      <div className="flex grow flex-col gap-1">
        {itens.map((item) => (
          <ItemLateral key={item.para} item={item} />
        ))}
      </div>

      <div className="flex flex-col gap-3 border-t border-menu-borda px-2 pt-4 md:max-lg:px-0">
        <StatusNumeros />
        <ItemLateral item={{ para: "/configuracoes", rotulo: "Configurações", Icone: Settings }} />
        <div className="flex items-center justify-between gap-2 md:max-lg:justify-center">
          <div className="flex flex-col md:max-lg:sr-only">
            <span className="font-semibold text-menu-texto">{operador ?? "Operador"}</span>
            <span className="text-xs text-menu-suave">Axos Hub</span>
          </div>
          <button
            type="button"
            onClick={sair}
            aria-label="Sair"
            title="Sair"
            className="flex size-11 items-center justify-center rounded-axos text-menu-suave hover:text-menu-texto"
          >
            <LogOut size={18} strokeWidth={TRACO} aria-hidden="true" />
          </button>
        </div>
      </div>
    </nav>
  );
}

function BarraInferior({ itens }: { itens: ItemMenu[] }) {
  const [mais, setMais] = useState(false);
  const { sair } = useSessao();
  const principais = [itens[0], itens[2], itens[1]]; // Medições, Conversas, Verificações
  const resto = [...itens.slice(3), { para: "/configuracoes", rotulo: "Configurações", Icone: Settings }];
  const classe = ({ isActive }: { isActive: boolean }) =>
    `flex min-h-14 flex-1 flex-col items-center justify-center gap-1 text-xs no-underline ${isActive ? "text-ouro" : "text-menu-suave"}`;

  return (
    <>
      {mais && (
        <div className="fixed inset-x-0 bottom-14 z-20 flex flex-col gap-1 border-t border-menu-borda bg-menu p-3 md:hidden">
          {resto.map(({ para, rotulo, Icone }) => (
            <NavLink
              key={para}
              to={para}
              onClick={() => setMais(false)}
              className="flex min-h-11 items-center gap-3 rounded-axos px-3 text-menu-texto no-underline"
            >
              <Icone size={18} strokeWidth={TRACO} aria-hidden="true" />
              {rotulo}
            </NavLink>
          ))}
          <button type="button" onClick={sair} className="flex min-h-11 items-center gap-3 rounded-axos px-3 text-menu-texto">
            <LogOut size={18} strokeWidth={TRACO} aria-hidden="true" />
            Sair
          </button>
        </div>
      )}
      <nav aria-label="Menu" className="fixed inset-x-0 bottom-0 z-20 flex border-t border-menu-borda bg-menu md:hidden">
        {principais.map(({ para, rotulo, Icone, contador }) => (
          <NavLink key={para} to={para} end={para === "/"} className={classe} onClick={() => setMais(false)}>
            <Icone size={20} strokeWidth={TRACO} aria-hidden="true" />
            <span>
              {rotulo}
              {!!contador && ` (${contador})`}
            </span>
          </NavLink>
        ))}
        <button
          type="button"
          aria-expanded={mais}
          onClick={() => setMais((m) => !m)}
          className={`flex min-h-14 flex-1 flex-col items-center justify-center gap-1 text-xs ${mais ? "text-ouro" : "text-menu-suave"}`}
        >
          {mais ? <X size={20} strokeWidth={TRACO} aria-hidden="true" /> : <Ellipsis size={20} strokeWidth={TRACO} aria-hidden="true" />}
          Mais
        </button>
      </nav>
    </>
  );
}

function useOnline(): boolean {
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    const atualizar = () => setOnline(navigator.onLine);
    window.addEventListener("online", atualizar);
    window.addEventListener("offline", atualizar);
    return () => {
      window.removeEventListener("online", atualizar);
      window.removeEventListener("offline", atualizar);
    };
  }, []);
  return online;
}

function Faixa({ icone, children }: { icone: ReactNode; children: ReactNode }) {
  return (
    <div role="status" className="flex flex-wrap items-center gap-3 rounded-axos border border-borda bg-cartao px-4 py-3">
      {icone}
      {children}
    </div>
  );
}

function Faixas() {
  const online = useOnline();
  const v = useVerificacoes();
  const desconectados = PRODUTOS.filter((p) => conexaoDo(v.dados ?? null, p.id) === "falha");
  return (
    <>
      {MODO_DEMO && (
        <Faixa icone={<span aria-hidden="true" className="size-2 rounded-full bg-ouro" />}>
          <span>
            <strong className="font-semibold text-ouro">Demonstração:</strong>{" "}
            <span className="text-suave">dados fictícios, sem login. Para ver os dados reais, use VITE_MODO_DEMO=0.</span>
          </span>
        </Faixa>
      )}
      {!online && (
        <Faixa icone={<WifiOff size={18} strokeWidth={TRACO} className="text-perigo" aria-hidden="true" />}>
          Sem conexão. Tentando reconectar.
        </Faixa>
      )}
      {desconectados.map((p) => (
        <Faixa key={p.id} icone={<TriangleAlert size={18} strokeWidth={TRACO} className="text-perigo" aria-hidden="true" />}>
          <span className="grow">O número do {p.nome} está desconectado. Nada sai nem entra por ele.</span>
          <Link to="/configuracoes" className="min-h-11 content-center font-semibold text-ouro">
            Reconectar
          </Link>
        </Faixa>
      ))}
    </>
  );
}

export function Layout() {
  const humanos = useCarga(contarHumanos, []);
  const { pathname } = useLocation();
  // Conversas ocupa a altura da tela: a lista e o chat rolam por dentro
  const telaCheia = pathname.startsWith("/conversas");
  useEffect(() => {
    window.scrollTo(0, 0); // tela nova começa do topo
  }, [pathname]);
  const itens: ItemMenu[] = [
    { para: "/", rotulo: "Medições", Icone: ChartColumn },
    { para: "/verificacoes", rotulo: "Verificações", Icone: ShieldCheck },
    { para: "/conversas", rotulo: "Conversas", Icone: MessagesSquare, contador: humanos.dados },
    { para: "/leads", rotulo: "Leads", Icone: Users },
    { para: "/campanhas", rotulo: "Campanhas", Icone: Megaphone },
    { para: "/garimpo", rotulo: "Garimpo", Icone: Pickaxe },
  ];

  return (
    <div className="flex min-h-screen">
      <MenuLateral itens={itens} />
      <main
        className={`flex min-w-0 grow flex-col gap-6 px-4 pt-6 pb-24 md:px-8 md:pt-8 md:pb-8 ${telaCheia ? "h-dvh overflow-hidden max-md:gap-3 max-md:pt-3 max-md:pb-17" : ""}`}
      >
        <Faixas />
        <Outlet />
      </main>
      <BarraInferior itens={itens} />
    </div>
  );
}
