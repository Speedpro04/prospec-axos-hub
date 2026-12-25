"""Repositório no Supabase, usando a chave secreta (só no backend, ignora RLS)."""

from __future__ import annotations

import asyncio
from datetime import date, datetime

import httpx
from postgrest.exceptions import APIError
from supabase import Client, ClientOptions, create_client

from app.repo import CONFIG_PADRAO, GARIMPO_PADRAO, garimpo_padrao, ocupados_dos_eventos

_CAMPOS_DATA = ("abordado_em", "criado_em", "atualizado_em", "ultima_mensagem_em",
                "ultima_entrada_em", "ultima_saida_em", "reiniciada_em")
_CAMPOS_DECIMAIS = ("alerta_gasto_reais", "alerta_cotacao", "custo_usd")


def _dt(valor):
    if isinstance(valor, str):
        return datetime.fromisoformat(valor.replace("Z", "+00:00"))
    return valor


def _linha(linha: dict | None) -> dict | None:
    if linha is None:
        return None
    for campo in _CAMPOS_DATA:
        if campo in linha:
            linha[campo] = _dt(linha[campo])
    return linha


def _serializar(campos: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, (datetime, date)) else v) for k, v in campos.items()}


class RepoSupabase:
    def __init__(self, url: str, chave_secreta: str) -> None:
        if not url or not chave_secreta:
            raise RuntimeError("SUPABASE_URL e SUPABASE_SECRET_KEY precisam estar no ambiente.")
        # HTTP/1.1 de propósito: com o HTTP/2 padrão da biblioteca, consultas ao mesmo tempo (threads) falham às vezes
        # com ReadError (medido em 24/12/2026: 5 de 60; no HTTP/1.1, nenhuma).
        http = httpx.Client(http2=False, follow_redirects=True, timeout=httpx.Timeout(120.0, connect=15.0))
        self._db: Client = create_client(url, chave_secreta, ClientOptions(httpx_client=http))

    async def _rodar(self, fn):
        return await asyncio.to_thread(fn)

    def _t(self, nome: str):
        return self._db.table(nome)

    async def _um(self, consulta) -> dict | None:
        dados = (await self._rodar(lambda: consulta.limit(1).execute())).data
        return _linha(dados[0]) if dados else None

    async def _varios(self, consulta) -> list[dict]:
        return [_linha(l) for l in (await self._rodar(lambda: consulta.execute())).data]

    async def _atualizar(self, tabela: str, id_: str, campos: dict) -> None:
        await self._rodar(lambda: self._t(tabela).update(_serializar(campos)).eq("id", id_).execute())

    # --- campanhas ---------------------------------------------------------
    async def campanha(self, campanha_id):
        return await self._um(self._t("campanhas").select("*").eq("id", campanha_id))

    async def campanhas_ativas(self):
        return await self._varios(self._t("campanhas").select("*").eq("ativa", True))

    async def atualizar_campanha(self, campanha_id, **campos):
        await self._atualizar("campanhas", campanha_id, campos)

    async def criar_campanha(self, campos):
        r = await self._rodar(lambda: self._t("campanhas").insert(_serializar(campos)).execute())
        return _linha(r.data[0])

    # --- leads -------------------------------------------------------------
    async def lead(self, lead_id):
        return await self._um(self._t("leads").select("*").eq("id", lead_id))

    async def lead_por_telefone(self, telefone):
        return await self._um(self._t("leads").select("*").eq("telefone", telefone))

    async def atualizar_lead(self, lead_id, **campos):
        await self._atualizar("leads", lead_id, campos)

    async def proximo_na_fila(self, campanha_id):
        return await self._um(
            self._t("leads").select("*").eq("campanha_id", campanha_id).eq("status", "na_fila").order("criado_em")
        )

    async def abordados_hoje(self, campanha_id, desde):
        r = await self._rodar(lambda: self._t("leads").select("id", count="exact")
                              .eq("campanha_id", campanha_id).gte("abordado_em", desde.isoformat())
                              .limit(1).execute())
        return r.count or 0

    async def ultimo_envio(self, campanha_id):
        linha = await self._um(
            self._t("leads").select("abordado_em").eq("campanha_id", campanha_id)
            .not_.is_("abordado_em", "null").order("abordado_em", desc=True)
        )
        return linha["abordado_em"] if linha else None

    async def contagem_status(self, campanha_id):
        linhas = await self._varios(self._t("leads").select("status").eq("campanha_id", campanha_id))
        contagem: dict[str, int] = {}
        for l in linhas:
            contagem[l["status"]] = contagem.get(l["status"], 0) + 1
        return contagem

    async def leads_aguardando_resposta(self, campanha_id):
        linhas = await self._varios(
            self._t("leads").select("*, conversas(*)").eq("campanha_id", campanha_id).eq("status", "abordado")
        )
        saida = []
        for l in linhas:
            conversa = l.pop("conversas", None)
            if isinstance(conversa, list):
                conversa = conversa[0] if conversa else None
            if conversa and conversa["modo"] == "ia":
                saida.append((l, _linha(conversa)))
        return saida

    # --- conversas ---------------------------------------------------------
    async def conversa(self, conversa_id):
        return await self._um(self._t("conversas").select("*").eq("id", conversa_id))

    async def obter_ou_criar_conversa(self, lead_id):
        existente = await self._um(self._t("conversas").select("*").eq("lead_id", lead_id))
        if existente:
            return existente
        try:
            r = await self._rodar(lambda: self._t("conversas").insert({"lead_id": lead_id}).execute())
            return _linha(r.data[0])
        except APIError as erro:  # criada ao mesmo tempo por outra tarefa
            if erro.code != "23505":
                raise
            return await self._um(self._t("conversas").select("*").eq("lead_id", lead_id))

    async def atualizar_conversa(self, conversa_id, **campos):
        await self._atualizar("conversas", conversa_id, campos)

    # --- mensagens ---------------------------------------------------------
    async def inserir_mensagem(self, conversa_id, direcao, autor, texto, evolution_id=None, processada=True,
                               midia_id=None):
        linha = {"conversa_id": conversa_id, "direcao": direcao, "autor": autor, "texto": texto,
                 "evolution_id": evolution_id, "processada": processada}
        if midia_id:
            linha["midia_id"] = midia_id
        try:
            r = await self._rodar(lambda: self._t("mensagens").insert(linha).execute())
        except APIError as erro:
            if erro.code == "23505":  # evolution_id repetido: webhook reenviado
                return None
            raise
        return _linha(r.data[0])

    async def historico(self, conversa_id, limite, desde=None):
        consulta = self._t("mensagens").select("*").eq("conversa_id", conversa_id)
        if desde:
            consulta = consulta.gt("criado_em", desde.isoformat() if isinstance(desde, datetime) else desde)
        linhas = await self._varios(consulta.order("criado_em", desc=True).limit(limite))
        return list(reversed(linhas))

    # --- mídias (tabela public.midias e bucket privado "midias") -----------
    def _bucket(self):
        return self._db.storage.from_("midias")

    async def midias(self, campanha_id):
        return await self._varios(self._t("midias").select("*").eq("campanha_id", campanha_id).order("criado_em"))

    async def midia(self, midia_id):
        return await self._um(self._t("midias").select("*").eq("id", midia_id))

    async def criar_midia(self, campos):
        r = await self._rodar(lambda: self._t("midias").insert(_serializar(campos)).execute())
        return _linha(r.data[0])

    async def atualizar_midia(self, midia_id, **campos):
        await self._atualizar("midias", midia_id, campos)

    async def apagar_midia(self, midia_id):
        await self._rodar(lambda: self._t("midias").delete().eq("id", midia_id).execute())

    async def guardar_arquivo(self, caminho, dados, mime):
        await self._rodar(lambda: self._bucket().upload(caminho, dados, {"content-type": mime}))

    async def apagar_arquivo(self, caminho):
        await self._rodar(lambda: self._bucket().remove([caminho]))

    async def link_arquivo(self, caminho, segundos):
        r = await self._rodar(lambda: self._bucket().create_signed_url(caminho, segundos))
        link = r.get("signedURL") or r.get("signedUrl")
        if not link:
            raise RuntimeError("O Storage não devolveu o link do arquivo.")
        return link

    async def pendentes(self, conversa_id):
        return await self._varios(
            self._t("mensagens").select("*").eq("conversa_id", conversa_id)
            .eq("direcao", "entrada").eq("processada", False).order("criado_em")
        )

    async def marcar_processadas(self, ids):
        if ids:
            await self._rodar(lambda: self._t("mensagens").update({"processada": True}).in_("id", ids).execute())

    # --- eventos, opt-out, uso --------------------------------------------
    async def registrar_evento(self, lead_id, tipo, dados=None):
        await self._rodar(lambda: self._t("eventos").insert(
            {"lead_id": lead_id, "tipo": tipo, "dados": dados or {}}).execute())

    async def em_optout(self, telefone):
        return await self._um(self._t("optout").select("telefone").eq("telefone", telefone)) is not None

    async def registrar_optout(self, telefone, motivo):
        await self._rodar(lambda: self._t("optout").upsert(
            {"telefone": telefone, "motivo": motivo}, ignore_duplicates=True).execute())

    async def registrar_uso(self, conversa_id, modelo, uso, custo_usd, campanha_id=None):
        await self._rodar(lambda: self._t("uso_ia").insert({
            "conversa_id": conversa_id, "campanha_id": campanha_id, "modelo": modelo,
            "custo_usd": round(custo_usd, 6), **uso,
        }).execute())

    # --- painel (verificações) ---------------------------------------------
    async def campanhas_todas(self):
        return await self._varios(self._t("campanhas").select("*").order("criado_em"))

    async def eventos_desde(self, desde, tipos):
        linhas = await self._varios(
            self._t("eventos").select("lead_id, tipo, dados, criado_em, leads(campanha_id)")
            .in_("tipo", list(tipos)).gte("criado_em", desde.isoformat())
            .order("criado_em", desc=True).limit(500))
        for linha in linhas:
            linha["campanha_id"] = (linha.pop("leads", None) or {}).get("campanha_id")
        return linhas

    async def horarios_ocupados(self, momento, exceto_lead=None):
        linhas = await self._varios(
            self._t("eventos").select("lead_id, dados, leads!inner(status)")
            .eq("tipo", "agendou").eq("leads.status", "agendado")
            .order("criado_em", desc=True).limit(1000))
        for linha in linhas:
            linha["status"] = linha.pop("leads")["status"]
        return ocupados_dos_eventos(linhas, momento, exceto_lead)

    async def agendamento(self, lead_id, desde=None):
        consulta = self._t("eventos").select("dados").eq("lead_id", lead_id).eq("tipo", "agendou")
        if desde is not None:
            consulta = consulta.gte("criado_em", desde.isoformat())
        linha = await self._um(consulta.order("criado_em", desc=True))
        return linha["dados"] if linha and (linha["dados"] or {}).get("quando") else None

    async def duvidas(self, lead_id, desde=None):
        consulta = self._t("eventos").select("dados").eq("lead_id", lead_id).eq("tipo", "duvida")
        if desde is not None:
            consulta = consulta.gte("criado_em", desde.isoformat())
        linhas = await self._varios(consulta.order("criado_em").limit(20))
        return [l["dados"]["pergunta"] for l in linhas if (l["dados"] or {}).get("pergunta")]

    async def ultimo_uso_ia(self):
        linha = await self._um(self._t("uso_ia").select("criado_em").order("criado_em", desc=True))
        return linha["criado_em"] if linha else None

    async def eh_operador(self, user_id):
        return await self._um(self._t("operadores").select("user_id").eq("user_id", user_id)) is not None

    # --- painel (leads) ------------------------------------------------------
    # Listas longas vão em partes: o filtro `in` vai na URL, que tem limite de tamanho.
    _PARTE = 200

    async def _telefones_em(self, tabela: str, telefones: list[str]) -> set[str]:
        achados: set[str] = set()
        for i in range(0, len(telefones), self._PARTE):
            parte = telefones[i:i + self._PARTE]
            linhas = await self._varios(self._t(tabela).select("telefone").in_("telefone", parte))
            achados |= {l["telefone"] for l in linhas}
        return achados

    async def telefones_na_base(self, telefones):
        return await self._telefones_em("leads", telefones)

    async def telefones_em_optout(self, telefones):
        return await self._telefones_em("optout", telefones)

    async def inserir_leads(self, linhas):
        entraram = 0
        for i in range(0, len(linhas), 500):
            parte = linhas[i:i + 500]
            r = await self._rodar(lambda: self._t("leads").upsert(
                parte, on_conflict="telefone", ignore_duplicates=True).execute())
            entraram += len(r.data or [])
        return entraram

    async def atualizar_leads_lote(self, ids, campos, status_permitidos):
        mudaram = 0
        for i in range(0, len(ids), self._PARTE):
            parte = ids[i:i + self._PARTE]
            r = await self._rodar(lambda: self._t("leads").update(_serializar(campos))
                                  .in_("id", parte).in_("status", sorted(status_permitidos)).execute())
            mudaram += len(r.data or [])
        return mudaram

    # --- configurações ---------------------------------------------------------
    async def configuracoes(self):
        linha = await self._um(self._t("configuracoes").select("*").eq("id", 1))
        if linha is None:
            return dict(CONFIG_PADRAO)
        linha.pop("id", None)
        for campo in _CAMPOS_DECIMAIS:
            if linha.get(campo) is not None:
                linha[campo] = float(linha[campo])
        if isinstance(linha.get("alerta_gasto_avisado_em"), str):
            linha["alerta_gasto_avisado_em"] = date.fromisoformat(linha["alerta_gasto_avisado_em"])
        return {**CONFIG_PADRAO, **linha}

    async def salvar_configuracoes(self, campos):
        await self._rodar(lambda: self._t("configuracoes").upsert(
            {"id": 1, **_serializar(campos), "atualizado_em": datetime.now().astimezone().isoformat()}).execute())
        return await self.configuracoes()

    async def ensaio_vencido(self, desde, ate):
        return await self._um(self._t("ensaios").select("*").is_("feito_em", "null").gte("quando", desde.isoformat())
                              .lte("quando", ate.isoformat()).order("quando"))

    async def marcar_ensaio(self, ensaio_id, **campos):
        await self._atualizar("ensaios", ensaio_id, campos)

    async def abordados_hoje_total(self, desde):
        r = await self._rodar(lambda: self._t("leads").select("id", count="exact")
                              .gte("abordado_em", desde.isoformat()).limit(1).execute())
        return r.count or 0

    async def custo_desde(self, desde):
        total, de = 0.0, 0
        while True:  # em páginas de 1000 (a API do Supabase limita cada resposta)
            r = await self._rodar(lambda: self._t("uso_ia").select("custo_usd").gte("criado_em", desde.isoformat())
                                  .order("criado_em").range(de, de + 999).execute())
            linhas = r.data or []
            total += sum(float(l["custo_usd"] or 0) for l in linhas)
            if len(linhas) < 1000:
                return total
            de += 1000

    # --- garimpo ---------------------------------------------------------------
    @staticmethod
    def _garimpo(linha: dict | None) -> dict | None:
        if linha is None:
            return None
        linha["estados"] = [str(e).strip().upper() for e in linha.get("estados") or []]
        linha["termos"] = list(linha.get("termos") or [])
        linha["cnaes"] = [str(c).strip() for c in linha.get("cnaes") or []]
        linha["palavras"] = list(linha.get("palavras") or [])
        return _linha(linha)

    @staticmethod
    def _rodada(linha: dict) -> dict:
        for campo in ("iniciada_em", "terminada_em"):
            linha[campo] = _dt(linha.get(campo))
        linha["custo_ia_usd"] = float(linha.get("custo_ia_usd") or 0)
        return linha

    async def garimpo_config(self):
        linhas = (await self._rodar(lambda: self._t("garimpo").select("*").order("produto").execute())).data
        presentes = {l["produto"]: self._garimpo(l) for l in linhas}
        return [presentes.get(p) or garimpo_padrao(p) for p in GARIMPO_PADRAO]

    async def garimpo_produto(self, produto):
        linha = await self._um(self._t("garimpo").select("*").eq("produto", produto))
        return self._garimpo(linha) if linha else garimpo_padrao(produto)

    async def salvar_garimpo(self, produto, campos):
        await self._rodar(lambda: self._t("garimpo").upsert(
            {"produto": produto, **_serializar(campos), "atualizado_em": datetime.now().astimezone().isoformat()},
            on_conflict="produto").execute())
        return await self.garimpo_produto(produto)

    async def rodadas_garimpo_desde(self, desde):
        linhas = (await self._rodar(lambda: self._t("garimpo_rodadas").select("*")
                                    .gte("iniciada_em", desde.isoformat()).order("iniciada_em")
                                    .limit(1000).execute())).data
        return [self._rodada(l) for l in linhas]

    async def ultima_rodada_garimpo(self, produto):
        r = await self._rodar(lambda: self._t("garimpo_rodadas").select("*").eq("produto", produto)
                              .order("iniciada_em", desc=True).limit(1).execute())
        return self._rodada(r.data[0]) if r.data else None

    async def criar_rodada_garimpo(self, campos):
        r = await self._rodar(lambda: self._t("garimpo_rodadas").insert(_serializar(campos)).execute())
        return self._rodada(r.data[0])

    async def atualizar_rodada_garimpo(self, rodada_id, campos):
        await self._atualizar("garimpo_rodadas", rodada_id, campos)

    async def garimpo_vistos(self, fonte, produto, ids):
        achados: set[str] = set()
        for i in range(0, len(ids), self._PARTE):
            parte = ids[i:i + self._PARTE]
            linhas = await self._varios(self._t("garimpo_vistos").select("id_externo")
                                        .eq("fonte", fonte).eq("produto", produto).in_("id_externo", parte))
            achados |= {l["id_externo"] for l in linhas}
        return achados

    async def marcar_vistos_garimpo(self, linhas):
        for i in range(0, len(linhas), 500):
            parte = linhas[i:i + 500]
            await self._rodar(lambda: self._t("garimpo_vistos").upsert(
                parte, on_conflict="fonte,id_externo,produto").execute())

    # --- garimpo: base CNPJ ------------------------------------------------------
    @staticmethod
    def _importacao(linha: dict) -> dict:
        for campo in ("iniciada_em", "terminada_em"):
            linha[campo] = _dt(linha.get(campo))
        linha["cnaes"] = [str(c).strip() for c in linha.get("cnaes") or []]
        linha["referencia"] = (linha.get("referencia") or "").strip() or None
        return linha

    async def cnaes_conhecidos(self, codigos):
        if not codigos:
            return {}
        linhas = await self._varios(self._t("cnaes").select("codigo,descricao").in_("codigo", list(codigos)))
        return {l["codigo"].strip(): l["descricao"] for l in linhas}

    async def salvar_cnaes(self, descricoes):
        linhas = [{"codigo": c, "descricao": d} for c, d in descricoes.items() if len(c) == 7 and c.isdigit()]
        for i in range(0, len(linhas), 500):
            parte = linhas[i:i + 500]
            await self._rodar(lambda: self._t("cnaes").upsert(parte, on_conflict="codigo").execute())

    async def total_cnaes(self):
        r = await self._rodar(lambda: self._t("cnaes").select("codigo", count="exact").limit(1).execute())
        return int(r.count or 0)

    async def criar_importacao_cnpj(self, campos):
        r = await self._rodar(lambda: self._t("cnpj_importacoes").insert(_serializar(campos)).execute())
        return self._importacao(r.data[0])

    async def atualizar_importacao_cnpj(self, importacao_id, campos):
        await self._atualizar("cnpj_importacoes", importacao_id, campos)

    async def ultima_importacao_cnpj(self, so_completas):
        def consulta():
            q = self._t("cnpj_importacoes").select("*")
            if so_completas:
                q = q.not_.is_("terminada_em", "null").is_("erro", "null")
            return q.order("iniciada_em", desc=True).limit(1).execute()
        r = await self._rodar(consulta)
        return self._importacao(r.data[0]) if r.data else None

    async def salvar_cnpj_empresas(self, linhas):
        for i in range(0, len(linhas), 500):
            parte = [_serializar(l) for l in linhas[i:i + 500]]
            await self._rodar(lambda: self._t("cnpj_empresas").upsert(parte, on_conflict="cnpj").execute())

    async def apagar_cnpj_de_outras_importacoes(self, importacao_id):
        r = await self._rodar(lambda: self._db.rpc(
            "garimpo_cnpj_apagar_antigas", {"p_importacao": importacao_id}).execute())
        return int(r.data or 0)

    async def cnpj_candidatas(self, produto, uf, cnaes, secundaria, palavras, limite):
        r = await self._rodar(lambda: self._db.rpc("garimpo_cnpj_candidatas", {
            "p_produto": produto, "p_uf": uf, "p_cnaes": list(cnaes), "p_secundaria": secundaria,
            "p_palavras": list(palavras), "p_limite": limite}).execute())
        return [dict(l, cnpj=l["cnpj"].strip()) for l in r.data or []]

    async def cnpj_restantes(self, produto, cnaes, secundaria, palavras):
        r = await self._rodar(lambda: self._db.rpc("garimpo_cnpj_restantes", {
            "p_produto": produto, "p_cnaes": list(cnaes), "p_secundaria": secundaria,
            "p_palavras": list(palavras)}).execute())
        return {l["uf"].strip(): int(l["total"]) for l in r.data or []}
