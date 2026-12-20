import { LockKeyhole } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router";
import { CampoSenha, classeCampo, MensagemErro, TelaAcesso } from "../componentes/CampoSenha";
import { Marca } from "../componentes/Marca";
import { Botao } from "../componentes/ui/Botao";
import { useSessao } from "../estado/sessao";
import { MODO_DEMO, supabase } from "../lib/supabase";

/** Só volta para caminhos internos do painel (nunca para outro site). */
function destinoSeguro(valor: unknown): string {
  return typeof valor === "string" && valor.startsWith("/") && !valor.startsWith("//") ? valor : "/";
}

function mensagemDeErro(status: number | undefined): string {
  if (status === 400) return "E-mail ou senha incorretos.";
  if (status === 429) return "Muitas tentativas seguidas. Espere alguns minutos e tente de novo.";
  return "Não consegui falar com o servidor de login. Confira a internet e tente de novo.";
}

export function Login() {
  const { sessao } = useSessao();
  const location = useLocation();
  const destino = destinoSeguro((location.state as { de?: string } | null)?.de);
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  if (MODO_DEMO || sessao) return <Navigate to={destino} replace />;

  const entrar = async (e: FormEvent) => {
    e.preventDefault();
    setErro(null);
    setAviso(null);
    if (!email.trim() || !senha) {
      setErro("Preencha o e-mail e a senha.");
      return;
    }
    setEnviando(true);
    const { error } = await supabase.auth.signInWithPassword({ email: email.trim().toLowerCase(), password: senha });
    setEnviando(false);
    if (error) {
      setSenha("");
      setErro(mensagemDeErro(error.status));
    }
  };

  const esqueci = async () => {
    setErro(null);
    if (!email.trim()) {
      setErro("Escreva o seu e-mail primeiro.");
      return;
    }
    await supabase.auth.resetPasswordForEmail(email.trim().toLowerCase(), {
      redirectTo: `${window.location.origin}/nova-senha`,
    });
    // mesma resposta exista ou não o e-mail: não revela quem tem conta
    setAviso("Se o e-mail estiver cadastrado, chega um link para criar uma senha nova.");
  };

  return (
    <TelaAcesso rodape="Acesso restrito à equipe da Axos Hub. Não há cadastro pelo painel.">
      <header className="flex flex-col items-center gap-3 text-center">
        <Marca />
        <span className="flex items-center gap-1.5 text-xs text-suave">
          <LockKeyhole size={14} strokeWidth={1.5} aria-hidden="true" />
          Entre para ver o painel
        </span>
      </header>
      <form onSubmit={entrar} className="flex flex-col gap-4" noValidate>
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          E-mail
          <input
            type="email"
            inputMode="email"
            autoComplete="username"
            autoFocus
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={classeCampo}
          />
        </label>
        <CampoSenha rotulo="Senha" valor={senha} aoMudar={setSenha} autoComplete="current-password" />
        {erro && <MensagemErro texto={erro} />}
        {aviso && <p role="status" className="m-0 text-sm text-suave">{aviso}</p>}
        <Botao type="submit" variante="principal" disabled={enviando}>
          {enviando ? "Entrando" : "Entrar"}
        </Botao>
        <button type="button" onClick={esqueci} className="min-h-11 text-sm text-suave hover:text-texto">
          Esqueci a senha
        </button>
      </form>
    </TelaAcesso>
  );
}
