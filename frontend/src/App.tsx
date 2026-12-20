import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router";
import { Layout } from "./componentes/layout/Layout";
import { Botao } from "./componentes/ui/Botao";
import { Esqueleto } from "./componentes/ui/Estados";
import { ProvedorSessao, useSessao } from "./estado/sessao";
import { ProvedorVerificacoes } from "./estado/verificacoes";
import { MODO_DEMO } from "./lib/supabase";
import { Login } from "./telas/Login";
import { NovaSenha } from "./telas/NovaSenha";
import { Campanhas } from "./telas/campanhas/Campanhas";
import { EditarCampanha } from "./telas/campanhas/EditarCampanha";
import { Configuracoes } from "./telas/configuracoes/Configuracoes";
import { Conversas } from "./telas/conversas/Conversas";
import { Garimpo } from "./telas/garimpo/Garimpo";
import { Leads } from "./telas/leads/Leads";
import { Medicoes } from "./telas/medicoes/Medicoes";
import { Verificacoes } from "./telas/Verificacoes";

/** Só deixa passar quem entrou e está em public.operadores. */
function Protegida({ children }: { children: ReactNode }) {
  const { carregando, sessao, operador, erro, sair } = useSessao();
  const location = useLocation();
  if (MODO_DEMO) return children;
  if (carregando) {
    return (
      <div role="status" aria-label="Carregando" className="p-8">
        <Esqueleto className="h-10 w-48" />
      </div>
    );
  }
  // depois de entrar, volta para a tela que a pessoa tentou abrir
  if (!sessao) return <Navigate to="/entrar" replace state={{ de: location.pathname + location.search }} />;
  if (!operador) {
    return (
      <div className="flex min-h-screen items-center justify-center p-4">
        <div className="flex max-w-md flex-col gap-4 rounded-axos border border-borda bg-cartao p-8">
          <h1 className="m-0 text-xl font-semibold">Acesso ainda não liberado</h1>
          <p className="m-0 text-suave">
            {erro ?? `Você entrou como ${sessao.user.email}, mas esse usuário não está cadastrado como operador do painel.`}
          </p>
          <Botao onClick={sair}>Sair</Botao>
        </div>
      </div>
    );
  }
  return children;
}

export function App() {
  return (
    <ProvedorSessao>
      <BrowserRouter>
        <Routes>
          <Route path="/entrar" element={<Login />} />
          <Route path="/nova-senha" element={<NovaSenha />} />
          <Route
            element={
              <Protegida>
                <ProvedorVerificacoes>
                  <Layout />
                </ProvedorVerificacoes>
              </Protegida>
            }
          >
            <Route index element={<Medicoes />} />
            <Route path="verificacoes" element={<Verificacoes />} />
            <Route path="conversas" element={<Conversas />} />
            <Route path="leads" element={<Leads />} />
            <Route path="campanhas" element={<Campanhas />} />
            <Route path="campanhas/nova" element={<EditarCampanha />} />
            <Route path="campanhas/:id" element={<EditarCampanha />} />
            <Route path="garimpo" element={<Garimpo />} />
            <Route path="configuracoes" element={<Configuracoes />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ProvedorSessao>
  );
}
