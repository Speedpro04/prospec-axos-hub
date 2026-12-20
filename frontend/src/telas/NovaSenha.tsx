import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router";
import { CampoSenha, MensagemErro, TelaAcesso } from "../componentes/CampoSenha";
import { Marca } from "../componentes/Marca";
import { Botao } from "../componentes/ui/Botao";
import { Esqueleto } from "../componentes/ui/Estados";
import { useSessao } from "../estado/sessao";
import { MODO_DEMO, supabase } from "../lib/supabase";

const MINIMO = 10;

/** Tela aberta pelo link de "Esqueci a senha": o Supabase já entrou com o link, falta trocar a senha. */
export function NovaSenha() {
  const { sessao, carregando } = useSessao();
  const navegar = useNavigate();
  const [senha, setSenha] = useState("");
  const [confirma, setConfirma] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  if (MODO_DEMO) return <Navigate to="/" replace />;

  if (carregando) {
    return (
      <TelaAcesso>
        <div role="status" aria-label="Conferindo o link" className="flex flex-col gap-4">
          <Esqueleto className="h-6" />
          <Esqueleto className="h-11" />
          <Esqueleto className="h-11" />
        </div>
      </TelaAcesso>
    );
  }

  if (!sessao) {
    return (
      <TelaAcesso>
        <header className="text-center">
          <Marca />
        </header>
        <h1 className="m-0 text-xl font-semibold">Link inválido ou vencido</h1>
        <p className="m-0 text-suave">Peça um link novo em "Esqueci a senha", na tela de entrada.</p>
        <Link to="/entrar" className="min-h-11 content-center font-semibold text-ouro">
          Voltar para a entrada
        </Link>
      </TelaAcesso>
    );
  }

  const salvar = async (e: FormEvent) => {
    e.preventDefault();
    setErro(null);
    if (senha.length < MINIMO) return setErro(`Use pelo menos ${MINIMO} caracteres.`);
    if (senha !== confirma) return setErro("As duas senhas não são iguais.");
    setEnviando(true);
    const { error } = await supabase.auth.updateUser({ password: senha });
    setEnviando(false);
    if (error) {
      setErro(error.status === 422 ? "Senha fraca ou igual à anterior. Escolha outra." : "Não consegui salvar. Tente de novo.");
      return;
    }
    navegar("/", { replace: true });
  };

  return (
    <TelaAcesso>
      <header className="flex flex-col items-center gap-3 text-center">
        <Marca />
        <h1 className="m-0 text-xl font-semibold">Crie uma senha nova</h1>
        <span className="text-xs text-suave">{sessao.user.email}</span>
      </header>
      <form onSubmit={salvar} className="flex flex-col gap-4" noValidate>
        <CampoSenha
          rotulo="Senha nova"
          valor={senha}
          aoMudar={setSenha}
          autoComplete="new-password"
          ajuda={`Pelo menos ${MINIMO} caracteres. Uma frase curta funciona bem.`}
        />
        <CampoSenha rotulo="Repita a senha" valor={confirma} aoMudar={setConfirma} autoComplete="new-password" />
        {erro && <MensagemErro texto={erro} />}
        <Botao type="submit" variante="principal" disabled={enviando}>
          {enviando ? "Salvando" : "Salvar e entrar"}
        </Botao>
      </form>
    </TelaAcesso>
  );
}
