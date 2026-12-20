/** Conta: trocar a senha (confere a atual antes) e sair. */
import { LogOut } from "lucide-react";
import { useState, type FormEvent } from "react";
import { CampoSenha, MensagemErro } from "../../componentes/CampoSenha";
import { Botao } from "../../componentes/ui/Botao";
import { useSessao } from "../../estado/sessao";
import { MODO_DEMO, supabase } from "../../lib/supabase";

const MINIMO = 10; // o mesmo da tela /nova-senha

export function Conta() {
  const { sessao, operador, sair } = useSessao();
  const [atual, setAtual] = useState("");
  const [nova, setNova] = useState("");
  const [confirma, setConfirma] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const email = sessao?.user.email ?? null;

  const trocar = async (e: FormEvent) => {
    e.preventDefault();
    setErro(null);
    setOk(false);
    if (!email) return setErro("Entre de novo para trocar a senha.");
    if (nova.length < MINIMO) return setErro(`A senha nova precisa de pelo menos ${MINIMO} caracteres.`);
    if (nova !== confirma) return setErro("As duas senhas novas não são iguais.");
    if (nova === atual) return setErro("A senha nova precisa ser diferente da atual.");
    setEnviando(true);
    // confere a senha atual: quem pegar o painel aberto não troca a senha sem saber a anterior
    const conferida = await supabase.auth.signInWithPassword({ email, password: atual });
    if (conferida.error) {
      setEnviando(false);
      return setErro("A senha atual não confere.");
    }
    const { error } = await supabase.auth.updateUser({ password: nova });
    setEnviando(false);
    if (error) return setErro(error.status === 422 ? "Senha fraca ou igual à anterior. Escolha outra." : "Não consegui salvar. Tente de novo.");
    setAtual("");
    setNova("");
    setConfirma("");
    setOk(true);
  };

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <form onSubmit={trocar} className="flex flex-col gap-4 rounded-axos border border-borda bg-cartao p-5">
        <h3 className="m-0 text-base font-semibold">Trocar senha</h3>
        {MODO_DEMO ? (
          <p className="m-0 text-sm text-suave">Na demonstração não há login, então não há senha para trocar.</p>
        ) : (
          <>
            <CampoSenha rotulo="Senha atual" valor={atual} aoMudar={setAtual} autoComplete="current-password" />
            <CampoSenha rotulo="Senha nova" valor={nova} aoMudar={setNova} autoComplete="new-password" ajuda={`Pelo menos ${MINIMO} caracteres.`} />
            <CampoSenha rotulo="Repita a senha nova" valor={confirma} aoMudar={setConfirma} autoComplete="new-password" />
            {erro && <MensagemErro texto={erro} />}
            {ok && (
              <p role="status" className="m-0 text-sm">
                Senha trocada. Use a nova na próxima vez que entrar.
              </p>
            )}
            <Botao type="submit" variante="principal" disabled={enviando} className="self-start">
              {enviando ? "Salvando" : "Trocar senha"}
            </Botao>
          </>
        )}
      </form>

      <div className="flex flex-col items-start gap-3 rounded-axos border border-borda bg-cartao p-5">
        <h3 className="m-0 text-base font-semibold">Sessão</h3>
        <p className="m-0 text-sm">
          {MODO_DEMO ? "Modo demonstração, sem login." : <>Você entrou como <strong className="font-semibold">{operador ?? "operador"}</strong> ({email}).</>}
        </p>
        {!MODO_DEMO && (
          <Botao onClick={() => void sair()} icone={<LogOut size={16} strokeWidth={1.5} aria-hidden="true" />}>
            Sair do painel
          </Botao>
        )}
      </div>
    </div>
  );
}
