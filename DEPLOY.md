# Deploy no EasyPanel

São **três serviços** no mesmo projeto do EasyPanel: `painel` e `backend`, os dois do mesmo
repositório do GitHub, e um `redis`:

```
Internet ──https──> painel (nginx, porta 80) ──/api, /webhook, /saude──> backend (FastAPI, porta 8000)
                         │                                                    │
                         └── arquivos do React (login, telas)                 └── redis (porta 6379, rede interna)
```

O painel e o backend ficam no **mesmo endereço**: o nginx do painel repassa as rotas do backend.
Assim não tem CORS, e o backend nem precisa de domínio próprio.

## 0. Serviço `redis` (crie primeiro)

1. No projeto (ex.: `prospector`), clique em **+ Serviço** e escolha **Redis**. Nome: `redis`.
   Deixe a imagem e a senha que o EasyPanel sugere.
2. Depois de criado, abra o serviço e copie a **URL de conexão interna** (Internal Connection URL).
   Ela tem o formato `redis://default:<senha>@prospector_redis:6379`. É ela que vai em `REDIS_URL`
   no backend. A senha fica só no EasyPanel: não vai para o GitHub nem para documento.
3. Não precisa de domínio nem de porta exposta: só o backend fala com ele, pela rede interna.

O Redis guarda a espera que junta as mensagens seguidas do lead, a trava de cada conversa, o registro
do que o sistema enviou (para reconhecer o eco do WhatsApp) e qual cópia do backend roda o worker.
Se o Redis cair, o backend continua no ar, mas as respostas da IA e o worker param até ele voltar.
A tela Verificações mostra o Redis.

## 1. Serviço `backend`

1. No projeto (ex.: `prospector`), crie um serviço **App** chamado `backend`.
2. **Fonte**: GitHub, repositório `Speedpro04/prospec-axos-hub`, branch `main`, **build path `/backend`**.
   Se o repositório for privado, o EasyPanel precisa estar conectado à sua conta do GitHub.
3. **Build**: Dockerfile (o arquivo é `backend/Dockerfile`).
4. **Environment**: as mesmas linhas do `backend/.env`, com os valores de produção.

   | Variável | Valor |
   |---|---|
   | `SUPABASE_URL` | `https://itcvtrmyoaayukgcogjh.supabase.co` |
   | `SUPABASE_SECRET_KEY` | a `sb_secret_...` (só aqui, nunca no painel) |
   | `ANTHROPIC_API_KEY` | a chave da Anthropic |
   | `MODELO` / `EFFORT` | `claude-haiku-5-5` / `low` |
   | `WHATSAPP_PROVIDER` | `evolution` |
   | `EVOLUTION_URL` / `EVOLUTION_API_KEY` | servidor e chave da Evolution |
   | `WEBHOOK_TOKEN` | um segredo longo (pode ser o mesmo do `.env`) |
   | `REDIS_URL` | a URL de conexão interna do serviço `redis` (passo 0) |
   | `ADMIN_TOKEN` | outro segredo longo |
   | `MODO_TESTE` | `true` até a liberação para leads reais |
   | `NUMEROS_PERMITIDOS` | o celular de teste, em `+55...` |
   | `NUMERO_AVISO_MARCOS` | o celular que recebe os avisos |
   | `WORKER_ATIVO` | `false` até testar a resposta da IA |
   | `GARIMPO_CNPJ_AUTOMATICO` | `true` (baixa a base de CNPJ da Receita sozinho quando sai um mês novo; cerca de 7 GB, perto de uma hora) |
   | `GOOGLE_PLACES_API_KEY` | chave do Google Cloud com a Places API (New); sem ela, só os produtos no Google Maps ficam parados |
   | `GARIMPO_TETO_BUSCAS_MES` | `900` (buscas no Google por mês, somando os dois produtos) |
   | `GARIMPO_HORA` | `7` (hora de Brasília em que a rodada do dia começa) |

   Sem `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `EVOLUTION_URL` e `EVOLUTION_API_KEY` o backend não sobe (de propósito).
5. **Domínio**: não precisa. Se quiser um (por exemplo, para chamar `/simular`), a porta de destino é **8000**.
6. **Réplicas**: com o `REDIS_URL`, uma réplica basta, e a troca de versão fica segura: o EasyPanel sobe
   a versão nova antes de parar a antiga, e as duas não respondem a mesma conversa nem mandam abordagem
   em dobro (só a cópia líder roda o worker e a agenda do garimpo). Reiniciar não perde a resposta que
   estava para sair. **Sem `REDIS_URL`, use uma réplica só**: aí tudo fica na memória do processo.

## 2. Serviço `painel`

1. No mesmo projeto, crie outro **App** chamado `painel`.
2. **Fonte**: o mesmo repositório e a branch `main`, **build path `/frontend`**. **Build**: Dockerfile.
3. **Environment**:

   | Variável | Valor | Quando vale |
   |---|---|---|
   | `VITE_SUPABASE_URL` | `https://itcvtrmyoaayukgcogjh.supabase.co` | no build |
   | `VITE_SUPABASE_PUBLISHABLE_KEY` | a `sb_publishable_...` (nunca a secreta: o build recusa) | no build |
   | `VITE_COTACAO_DOLAR` | `5.50` | no build |
   | `BACKEND_URL` | `http://prospector_backend:8000` (`<projeto>_<serviço>`) | ao rodar |

   As variáveis `VITE_` ficam gravadas no JavaScript: depois de mudar uma delas, clique em **Deploy**
   (reiniciar não basta). O modo demonstração nunca liga no build de produção.
4. **Domínio**: o endereço do painel (por exemplo, `prospector.axoshub.com`), porta de destino **80**, HTTPS ligado.

## 3. Supabase

Em **Authentication > URL Configuration**:
- **Site URL**: `https://<domínio do painel>`
- **Redirect URLs**: inclua `https://<domínio do painel>/nova-senha` (link de "Esqueci a senha").

Em **Authentication > Sign In / Providers > Email**, deixe "Allow new users to sign up" **desligado**.

## 4. Webhook da Evolution

Na instância de cada produto, aponte o webhook (evento `MESSAGES_UPSERT`) para:

```
https://<domínio do painel>/webhook/evolution/<WEBHOOK_TOKEN>
```

O token vai no caminho, por isso o log de acesso do backend mostra `/webhook/evolution/***` e o nginx não grava essa rota.

## 5. Conferir depois do deploy

1. `https://<domínio do painel>/saude` responde `{"ok":true,"modo_teste":true}`.
2. O login abre e a tela **Verificações** mostra banco, IA e números.
3. Em **Configurações**, os números aparecem com o estado da Evolution.

## Teste das imagens na sua máquina (opcional)

Com o Docker instalado, na pasta do projeto:

```powershell
docker compose --env-file frontend/.env.local up --build
```

O painel abre em http://localhost:8080 e o backend usa o `backend/.env`.

## Conferência automática no GitHub

Cada push na `main` roda `.github/workflows/conferir.yml`: testes do backend e do painel, build das duas
imagens e um teste com os containers no ar (`/saude`, rotas do React, `/api` pedindo login). Se ficar
vermelho, o deploy no EasyPanel provavelmente vai falhar do mesmo jeito.
