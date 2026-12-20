# MEMORY.md: decisões e pendências

Registro vivo do projeto. Decisão registrada aqui não se rediscute sem o Marcos pedir.
Formato: data (dd/mm/aaaa), decisão, motivo.

---

## Decisões tomadas

| Data | Decisão | Motivo / origem |
|---|---|---|
| 18/12/2026 | Projeto: agente de prospecção por WhatsApp para **Yachts Atlas** e **Axos Relatórios** | Pedido do Marcos |
| 18/12/2026 | LLM: **Claude Haiku 5.5** (`claude-haiku-5-5`) | Pedido do Marcos; barato (US$ 0,10 / 0,50 por 1M tokens) e rápido para chat |
| 18/12/2026 | WhatsApp: **Evolution API** | Escolha do Marcos; já existe no stack do Atlas, sem template da Meta |
| 18/12/2026 | Design: repo **ARTDESIGN-AXOS** (`C:\ARTDESIGN-AXOS\axos-design`) para o painel | Pedido do Marcos: "layout e frontend muito agradável e fácil de trabalhar" |
| 18/12/2026 | Banco: **Supabase**, projeto `itcvtrmyoaayukgcogjh` | Já criado pelo Marcos (ver `prospec-axos-hub.txt`) |
| 18/12/2026 | Repositório: https://github.com/Speedpro04/prospec-axos-hub | Indicado pelo Marcos |
| 18/12/2026 | ~~Fase atual: só preparar o terreno~~ (substituída abaixo) | Pedido do Marcos: "não saia construindo nada ainda" |
| 18/12/2026 | **Construção liberada: começa a Fase 1** (banco + backend + agente) | Marcos: "pode começar" |
| 18/12/2026 | Referência de produto: **Umbler Talk** (caixa de atendimento de WhatsApp), em versão **para uso interno da Axos**, não SaaS | Marcos: "quero algo parecido com umbler.com"; escolheu "uso interno" |
| 18/12/2026 | **Dois atendentes de IA**: um para o **Axos Relatórios** e outro para o **Programa Atlas** (cada um com seu roteiro e sua campanha) | Pedido do Marcos |
| 18/12/2026 | Nome público do Atlas na prospecção: **Programa Atlas** (nunca "Yachts Atlas" nas mensagens). A URL https://yachtsatlas.online serve **só** como link de acesso ao site | Marcos: "quero que o mercado se habitue com o nome Programa Atlas" |
| 18/12/2026 | **Haverá um painel** (um só, para os dois produtos, com filtro por campanha), com o visual do ARTDESIGN-AXOS | Confirmado pelo Marcos: "iremos fazer um painel" |
| 19/12/2026 | **Um número de WhatsApp e uma instância da Evolution por produto**. Perfis "Marcos \| Programa Atlas" e "Marcos \| Axos Relatórios", com foto do Marcos e sem logomarca | PDF de especificação do Marcos (ElevenLabs); isola a reputação dos chips e o contexto |
| 19/12/2026 | Ofertas: **Programa Atlas R$ 897/mês**; **Axos Relatórios R$ 147 a R$ 997/mês**. O agente segue sem citar preço até o Marcos liberar | PDF de especificação do Marcos |
| 19/12/2026 | **Isolamento de escopo**: cada atendente fala só do seu produto; o do Atlas não usa termos de END (US, LP, PM, Data Book). Mensagem no número do outro produto não aciona a IA | PDF de especificação do Marcos |
| 19/12/2026 | Aquecimento: **10 a 15 contatos por dia por número** nos primeiros lotes (seed em 15) | PDF de especificação do Marcos |
| 19/12/2026 | Help-SOS em stand-by; o número dele é reaproveitado na prospecção, com os gatilhos antigos desligados na Evolution | PDF de especificação do Marcos |
| 19/12/2026 | Confirmado: **dois agentes, duas instâncias** (uma do Programa Atlas, outra do Axos Relatórios) | Marcos: "iremos criar dois agentes para prospectar com duas instâncias" |
| 19/12/2026 | **Tudo roda primeiro em localhost** (backend com uvicorn, painel com Vite). Docker, build e deploy no EasyPanel só depois de aprovado na máquina do Marcos | Marcos: "vamos trabalhar em localhost antes do deploy e docker e build" |
| 19/12/2026 | O painel é operacional, com **medições e verificações bem separadas por produto**, no mesmo painel | Marcos: "medições e verificações bem separadas, no mesmo painel" |
| 20/12/2026 | **Cores do painel**: menu lateral azul-marinho (tokens Axos); área de conteúdo em **grafite**, nos tons do app do Claude: fundo `#191919`, cartões `#252525`, destaque `#303030`, bordas `#404040`, texto `#EFEFEF`, texto secundário `#A6A6A6`. Dourado segue como acento; verde e vermelho só em status | Marcos: "sidebar pode deixar assim mesmo, canva igual sua tela". A camada do Axos Relatórios no axos-design já previa "base grafite" |
| 20/12/2026 | **Marca do painel**: "PROSPECTOR-AXOS" numa linha só, em dourado, Archivo 500, 20px, espaçamento entre letras de 0,5px (para caber nos 240px do menu). No menu recolhido do tablet, só "AXOS". **Favicon**: quadrado azul-marinho com a letra A em dourado | Pedido do Marcos |
| 20/12/2026 | **Custo de IA em reais** no painel, pela cotação fixa em `VITE_COTACAO_DOLAR` (hoje 5,50), com o aviso de que é convertido. O banco continua guardando em dólar | Pedido do Marcos |
| 20/12/2026 | **Login obrigatório**: o modo demonstração só funciona no `npm run dev`; build de produção sempre pede login. Tela `/nova-senha` para o link de "Esqueci a senha" (mínimo de 10 caracteres). Painel em localhost na porta **5177** | Pedido do Marcos ("por segurança"; a 5173 ele já usa) |
| 20/12/2026 | **Permissões das tabelas por migration**: este projeto do Supabase não dá permissão automática às tabelas novas para os papéis da API. `20261220000000_permissoes_tabelas.sql` dá ao backend (`service_role`) leitura e escrita, ao painel (`authenticated`) só leitura (filtrada pelo RLS) e ao visitante sem login nada; tira o TRUNCATE de `anon` e `authenticated`. **Toda migration que criar tabela nova traz os seus `grant`**. Escrita pelo painel entra numa migration própria quando as telas de Conversas e Campanhas precisarem | Achado ao liberar o login do Marcos |
| 20/12/2026 | **Etapas do funil nas conversas**: topo = novo, na fila, abordado, sem resposta; **meio = respondeu**; **final = qualificado ou agendado**; encerrada = perdido ou opt-out. O banco grava um evento `etapa` a cada mudança (gatilho `leads_etapa_funil`, migration `20261220010000_etapa_funil.sql`). A tela de Conversas filtra por etapa e mostra "Entrou no meio/final do funil" | Pedido do Marcos: "vamos registrar conversa de meio de funil e final" |
| 20/12/2026 | **Tela de Conversas**: ações (assumir, devolver à IA, pausar, responder como Marcos, status e observação) passam pelo backend, e o painel continua só lendo o banco. Devolver à IA zera o limite de respostas da IA. Opt-out pelo painel pede confirmação e não volta. Status escolhido no painel grava o mesmo evento da IA, com `origem: painel` | Implementação da seção 4.3 do PAINEL.md |
| 20/12/2026 | **Tela de Leads**: importar e as ações em lote passam pelo backend (`/api/leads/importar` e `/api/leads/lote`). Importação entra como **Novo ("só cadastrar") por padrão**; "entrar na fila agora" é escolha explícita. **Só lead novo ou na fila muda de campanha.** Criada a ação "Colocar na fila" (não estava no PAINEL.md), porque quem importa só cadastrando precisa de um jeito de pôr na fila depois. A lista de leads é carregada inteira e filtrada no navegador | Implementação da seção 4.4 do PAINEL.md |
| 20/12/2026 | **Tela de Campanhas e regras de envio por campanha**: campanha nova nasce **pausada**; **uma campanha ativa por número** (índice único no banco); não ativa sem roteiro; **o produto não muda** depois de criada e um produto não usa o número do outro. **Aquecimento automático** no worker: começa em 15 por dia e sobe 10 por semana até o limite da campanha (teto 50); religar recomeça do 15. **Dias da semana** por campanha (padrão seg a sex). Follow-up com no máximo 2 lembretes. O simulador usa o roteiro da tela sem salvar e registra só o custo da IA, marcado com a campanha. Migration `20261220020000_campanhas_envio.sql` | Implementação da seção 4.5 do PAINEL.md e da seção 8 do `AGENT.md` |
| 20/12/2026 | **Tela de Configurações**: avisos, teto do dia e alerta de gasto ficam na tabela de **uma linha só** `configuracoes` (migration `20261220030000_configuracoes.sql`), lida pelo painel e gravada pelo backend. **Modo de teste e números liberados continuam só no servidor** (o painel mostra, não muda). O número de aviso da tela vale mais que o `NUMERO_AVISO` do `.env`. Avisos com liga/desliga: lead quente, call agendada, número desconectado, campanha pausada e mensagem fora do esperado; o de gasto não tem liga/desliga (existe se houver valor). **Teto global de 1 a 100 por dia (padrão 100)**, só abordagens novas. **Alerta de gasto em reais**, guardado com a cotação do dia em que foi salvo, uma vez por mês, sem pausar nada. **Número desconectado**: o worker confere a cada 5 minutos, para as campanhas daquele número e avisa uma vez pelo outro número. **Pausa por bloqueio não entra**: a Evolution não informa bloqueio. Trocar a senha pede a senha atual | Implementação da seção 4.6 do PAINEL.md |
| 20/12/2026 | **Números do teste**: o (12) 99118-7251 é o chip que envia do Programa Atlas (fica conectado na Evolution). O teste é recebido em outro celular, que também recebe os avisos; esse é o único número em `NUMEROS_PERMITIDOS` durante o teste | Marcos |
| 20/12/2026 | **Protótipo aprovado e painel (Fase 2) liberado**, rodando em localhost antes de Docker e deploy | Marcos: "pode codar" |
| 20/12/2026 | **Docker e deploy liberados.** No EasyPanel são **dois serviços do mesmo repositório**: `backend` (build path `/backend`, porta 8000, **uma réplica só**) e `painel` (build path `/frontend`, nginx na porta 80). O nginx do painel serve o React e repassa `/api`, `/webhook` e `/saude` para o backend (`BACKEND_URL`), então os dois ficam no mesmo domínio, sem CORS. As variáveis `VITE_` entram no build. O token do webhook sai mascarado do log de acesso. Passo a passo em `DEPLOY.md` | Marcos: "prepare o docker e o builder, para que eu faça um deploy" |
| 19/12/2026 | Áudio: ElevenLabs (Eleven Multilingual v2, voz clonada do Marcos), resposta em áudio só quando o lead manda áudio, alvo de 450 e teto de 600 caracteres. Especificado em `AGENT.md`, seção 11; quando entra ainda está em aberto | PDF de especificação do Marcos |

## Assumido (padrão recomendado; o Marcos ainda não confirmou)

| Data | Suposição | Confirmar |
|---|---|---|
| 18/12/2026 | Modo **ativo + responde** (o agente manda a 1ª mensagem e conversa) | [ ] |
| 18/12/2026 | Leads por **CSV importado + tabela no Supabase**; busca automática fica para a fase 3 | [ ] |
| 18/12/2026 | Hospedagem: **FastAPI no EasyPanel** com a Messages API (não Managed Agents) | [x] 20/12/2026: Marcos pediu o Docker para o deploy |
| 18/12/2026 | Frontend React + Vite + Tailwind, mesmo padrão do Axos Relatórios | [ ] |

## Pendências (decisões em aberto)

- [x] ~~Um número de WhatsApp por produto ou um só?~~ Um por produto (19/12/2026).
- [ ] Ferramenta de agenda (Google Calendar, Cal.com ou só avisar o Marcos)?
- [ ] Nome de cada atendente de IA (ex.: "assistente do Marcos" ou um nome próprio)?
- [ ] Quais recursos do Umbler entram (etiquetas, kanban, respostas rápidas, chatbot de menu, mais de um atendente humano)?
- [x] ~~Oferta do Yachts Atlas no roteiro~~: R$ 897/mês (19/12/2026).
- [x] ~~Oferta do Axos Relatórios~~: R$ 147 a R$ 997/mês (19/12/2026).
- [ ] O agente pode citar os preços ou continua deixando os valores para o Marcos?
- [ ] Quando entra o áudio (antes ou depois do teste por texto) e qual serviço transcreve os áudios recebidos?
- [ ] Qual produto fica com o número reaproveitado do Help-SOS?
- [ ] Visita presencial entra como canal de agendamento do Programa Atlas?
- [ ] Primeira lista de leads (qual planilha).
- [ ] Números da fase 1. O (12) 99118-7251 é o **chip que envia** do Programa Atlas (Marcos, 20/12/2026). Falta o número do celular que recebe o teste (o mesmo recebe os avisos). O número do Axos Relatórios vem em alguns dias.
- [ ] Nomes das duas instâncias da Evolution (um número por produto). O Marcos acerta mais tarde.
- [ ] Seed de teste (`supabase/seed_teste.sql`) ainda não rodou: espera os números e as instâncias. Rodado sem trocar o telefone, o banco recusa o script inteiro (`leads_telefone_check`, formato `+5512999998888`).
- [ ] Ajustar o prompt dos agentes com o Marcos (mais tarde, junto com as instâncias).
- [ ] Chave da API do ElevenLabs para o áudio: o Marcos passa mais tarde. Vai só no `backend/.env`, nunca em código ou documento.
- [ ] Levar os tons de grafite do painel para o axos-design como camada de produto (`tokens/products/prospector.tokens.json`) e registrar em `docs/melhorias/registro.md`.
- [x] Usuário de login do painel: criado pelo Marcos e incluído em `public.operadores` como "Marcos" (20/12/2026).
- [ ] No Supabase: desligar o cadastro público (Authentication > Sign In / Providers > Email > "Allow new users to sign up") e liberar `http://localhost:5177/nova-senha` em Authentication > URL Configuration.
- [x] ~~Aquecimento automático do chip~~: feito no worker (15 por dia, +10 por semana até o limite da campanha), 20/12/2026. Verificações avisa quando está desligado com limite acima de 15.
- [ ] Bloqueios e denúncias não são medidos (a Evolution não avisa). A tela Verificações mostra isso como informação, e Configurações também.
- [ ] Preencher em Configurações o número pessoal para os avisos (não pode ser um chip de prospecção). Enquanto o modo de teste estiver ligado, esse número precisa estar em `NUMEROS_PERMITIDOS`, senão o aviso não sai.
- [ ] Deixar o repositório `Speedpro04/prospec-axos-hub` **privado depois do deploy**. Ele foi publicado público em 20/12/2026, a pedido do Marcos, para o primeiro deploy. Sem chaves, mas com o prompt dos agentes, os preços e o número do chip do Atlas. Ao ficar privado, o EasyPanel precisa estar conectado à conta do GitHub para continuar puxando o código.
- [ ] Conferir o QR code de Reconectar com a Evolution de verdade (a rota usa `/instance/connect` e `/instance/fetchInstances`, que mudam um pouco entre as versões 1 e 2 da Evolution).

## Alertas

- **18/12/2026**: `prospec-axos-hub.txt` contém a `SUPABASE_SECRET_KEY` em texto aberto. Ele está no `.gitignore` e não deve ir para o GitHub. As chaves vão para o `.env`. Se o arquivo já foi compartilhado, gerar uma chave nova no Supabase.
- As pastas vizinhas (`C:\YACTHS-ATLAS-OFICIAL`, `C:\STACK-AXOS-RELATORIOS` etc.) também guardam credenciais: só ler, nunca copiar para cá.
- **19/12/2026**: o projeto Supabase (organização "Vendas-AXOS") tem, além das 8 tabelas deste sistema, 13 tabelas em inglês de outro sistema (`modules`, `agent_profiles`, `search_terms`, `cadence_steps`, `voice_calls`...), criadas em 18/12/2026 antes do nosso schema. Não vêm desta pasta. Não mexer nelas sem o Marcos dizer o que são.

## Histórico

- **18/12/2026**: levantamento do contexto (produtos, roteiro de vendas do Atlas, stack do Axos Relatórios, design system Axos). Criados `PRD.md`, `AGENT.md`, `CLAUDE.md`, `MEMORY.md` e `.gitignore`.
- **18/12/2026**: criado `PAINEL.md` com as 6 telas (login, funil, conversas, leads, campanhas, configurações), os componentes, os estados e o comportamento no celular. Pendências do painel estão na seção 10 dele.
- **18/12/2026**: protótipo visual navegável do painel (6 telas, dados fictícios, tokens Axos) criado no canvas de design: https://claude.ai/artifact/SLtcQCwskCRFVyvXx4ueXV. É só para aprovar o visual; não é código do sistema e não roda em localhost.
- **18/12/2026**: Marcos liberou a construção. Fase 1 iniciada: migration em `supabase/migrations/`, backend FastAPI em `backend/`. O conector Supabase do Claude não tem permissão no projeto, então a migration ainda não foi aplicada.
- **18/12/2026**: Fase 1 escrita: migration (`supabase/migrations/20261218000000_schema_inicial.sql`), seed de teste com as duas campanhas e backend FastAPI (`backend/`), com 28 testes passando usando Claude e Evolution falsos. Ainda não aplicado no Supabase nem testado com a API real.
- **19/12/2026**: a migration já está aplicada no Supabase (aplicada à mão: o histórico de migrations está vazio). O primeiro seed falhou porque o número de teste ficou como `+55DDDNUMERO` (regra `leads_telefone_check`); o script inteiro voltou atrás e as tabelas seguem vazias.
- **19/12/2026**: lido o PDF de especificação dos agentes com ElevenLabs. Aproveitado: um número por produto, ofertas, isolamento de escopo, aquecimento, roteiro do Axos Relatórios e a seção 11 de áudio no `AGENT.md`. No backend: regra de escopo no prompt e trava para mensagem que chega no número do outro produto (30 testes passando). Seed atualizado com uma instância por produto e limite de 15/dia.
- **19/12/2026**: protótipo do painel refeito com a separação por produto: tela Medições (abas Visão geral, Programa Atlas e Axos Relatórios, mais o comparativo), nova tela Verificações (sistema e 10 checagens por número), dois números no rodapé e em Configurações, filtro por produto em Conversas, nome Programa Atlas em todas as telas. `PAINEL.md` atualizado. Continua com dados fictícios e sem código.
- **20/12/2026**: protótipo passado para grafite na área de conteúdo (menu azul-marinho). Painel iniciado em `frontend/` (React 19, Vite 8, Tailwind 4, supabase-js): login, menu, Medições (visão geral, abas por produto, comparativo, gráfico por dia) e Verificações. Backend ganhou `GET /api/verificacoes` (valida a sessão do Supabase e confere `operadores`), com 9 testes novos (39 no total). Frontend com 5 testes do cálculo das medições. Roda em localhost com `VITE_MODO_DEMO=1` (dados fictícios, sem login) até existir o usuário de login e as chaves do backend.
- **20/12/2026**: painel na porta 5177; marca numa linha só em 20px; favicon azul com A dourado; custos de IA em reais; login reforçado (modo demonstração só em dev, `/nova-senha`, volta para a tela pedida). Modo demonstração desligado: o painel agora pede login.
- **20/12/2026**: Marcos incluído em `public.operadores`. Migration de permissões aplicada (o backend e o painel não tinham acesso às tabelas). Conferido por simulação no banco: o Marcos é operador e vê o próprio nome; outro usuário logado não vê nada.
- **20/12/2026**: tela de Conversas pronta (lista com filtros por situação, produto e etapa do funil; chat com linhas de evento; ficha do lead; atalhos / J K A Esc; tempo real). Migration `20261220010000_etapa_funil.sql` aplicada e testada numa transação desfeita. Backend com 5 rotas novas do painel e 13 testes novos (52 no total); frontend com 9 testes novos (15 no total). Conferido no navegador em modo demonstração (1440, 1024 e 375px). Não testado com dados reais: o banco ainda está vazio.
- **20/12/2026**: tela de Leads pronta (tabela com filtros no endereço, ordenação, 50 por página, cartões no celular; seleção com mover de campanha, colocar e tirar da fila, exportar CSV; ficha de quem ainda não foi abordado; importação de CSV em três passos). Backend com 2 rotas novas e 10 testes novos (62 no total); painel com 10 testes novos (25 no total). Conferido no navegador em modo demonstração com uma planilha de teste em Windows-1252 (1440 e 375px). Não testado com dados reais: o banco ainda está vazio e o `backend/.env` está sem as chaves.
- **20/12/2026**: tela de Campanhas pronta (lista por produto com interruptor e números de hoje; edição em 5 abas: Geral, Roteiro, Envio, Follow-up e Testar). Migration `20261220020000_campanhas_envio.sql` aplicada no Supabase (dias da semana, aquecimento, uma ativa por número, custo do simulador por campanha) e conferida com inserções de teste desfeitas. Backend com 3 rotas novas, aquecimento no worker e 18 testes novos (80 no total); painel com 6 testes novos (31 no total). Medições e Verificações passam a mostrar o limite do dia com o aquecimento. Conferido no navegador em modo demonstração (1024 e 375px). Não testado com dados reais nem com a IA de verdade no simulador: o banco ainda está vazio e o `backend/.env` está sem as chaves.
- **20/12/2026**: tela de Configurações pronta (WhatsApp com Reconectar por QR code, avisos com liga/desliga, teto do dia, gasto de IA com alerta, opt-out com busca e exportação, troca de senha). Migration `20261220030000_configuracoes.sql` aplicada no Supabase e conferida com gravações de teste desfeitas. Backend com 5 rotas novas, teto global e vigia de número desconectado e de gasto no worker, e 7 testes novos (87 no total); painel com 5 testes novos (36 no total). Conferido no navegador em modo demonstração (1024 e 375px). Não testado com dados reais nem com a Evolution de verdade: o banco ainda está vazio e o `backend/.env` está sem as chaves.
- **20/12/2026**: preparado o deploy: `frontend/Dockerfile` (build do Vite + nginx), `frontend/nginx/default.conf.template`, healthcheck no `backend/Dockerfile`, `docker-compose.yml` para testar na máquina, `.github/workflows/conferir.yml` (testes, build das imagens e teste com os containers no ar) e `DEPLOY.md`. Token do webhook mascarado no log do uvicorn (3 testes novos, 90 no total). O Docker não está instalado nesta máquina: as imagens são conferidas pelo GitHub Actions a cada push.
