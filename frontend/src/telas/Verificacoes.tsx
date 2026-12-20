import { RotateCw } from "lucide-react";
import { Link } from "react-router";
import { LinhaVerificacao } from "../componentes/EstadoVerificacao";
import { Botao } from "../componentes/ui/Botao";
import { Cabecalho } from "../componentes/ui/Cabecalho";
import { Cartao } from "../componentes/ui/Cartao";
import { Esqueleto, ErroCarga } from "../componentes/ui/Estados";
import { Etiqueta } from "../componentes/ui/Etiqueta";
import { resumir, textoResumo, type NumeroVerificado } from "../dados/verificacoes";
import { useVerificacoes } from "../estado/verificacoes";
import { hora } from "../lib/formato";
import { infoProduto } from "../lib/produtos";

function CartaoNumero({ n }: { n: NumeroVerificado }) {
  const r = resumir(n.itens);
  const p = infoProduto(n.produto);
  return (
    <Cartao destaque={r.falhas ? "perigo" : r.atencao ? "ouro" : undefined}>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <h2 className="m-0 text-base font-semibold">{p.nome}</h2>
          <span className="text-xs text-suave">
            {p.perfil}
            {n.instancia ? ` · instância ${n.instancia}` : " · sem instância"}
          </span>
          {n.campanha && (
            <Link to={`/campanhas/${n.campanha.id}`} className="text-xs text-suave hover:text-texto">
              Campanha: {n.campanha.nome}
            </Link>
          )}
        </div>
        <Etiqueta tom={r.falhas ? "perigo" : r.atencao ? "ouro" : "sucesso"} ponto>
          {textoResumo(r)}
        </Etiqueta>
      </header>
      <ol className="m-0 list-none p-0">
        {n.itens.map((i) => (
          <LinhaVerificacao key={i.id} item={i} />
        ))}
      </ol>
    </Cartao>
  );
}

export function Verificacoes() {
  const v = useVerificacoes();
  const dados = v.dados;
  return (
    <>
      <Cabecalho
        titulo="Verificações"
        direita={
          <>
            {dados && <span className="text-xs text-suave">Checado às {hora(dados.gerado_em)}</span>}
            <Botao
              onClick={v.recarregar}
              disabled={v.estado === "carregando"}
              icone={<RotateCw size={16} strokeWidth={1.5} aria-hidden="true" className={v.estado === "carregando" ? "animate-spin" : ""} />}
            >
              {v.estado === "carregando" ? "Verificando" : "Verificar agora"}
            </Botao>
          </>
        }
      />

      {v.estado === "erro" && <ErroCarga mensagem={v.erro} tentarDeNovo={v.recarregar} />}

      {!dados && v.estado === "carregando" && (
        <div role="status" aria-label="Verificando" className="flex flex-col gap-4">
          <Esqueleto className="h-48" />
          <div className="grid gap-4 xl:grid-cols-2">
            <Esqueleto className="h-96" />
            <Esqueleto className="h-96" />
          </div>
        </div>
      )}

      {dados && (
        <>
          <Cartao
            titulo="Sistema"
            acao={<span className="text-xs text-suave">Vale para os dois números</span>}
            destaque={resumir(dados.sistema).falhas ? "perigo" : resumir(dados.sistema).atencao ? "ouro" : undefined}
          >
            <ul className="m-0 grid list-none gap-x-8 p-0 lg:grid-cols-2">
              {dados.sistema.map((i) => (
                <LinhaVerificacao key={i.id} item={i} />
              ))}
            </ul>
          </Cartao>
          <div className="grid items-start gap-4 xl:grid-cols-2">
            {dados.numeros.map((n) => (
              <CartaoNumero key={n.produto} n={n} />
            ))}
          </div>
        </>
      )}
    </>
  );
}
