# Deploy no EasyPanel

**Um serviço só** (decisão de 21/12/2026), feito pelo `Dockerfile` da raiz do repositório.
Ele monta as telas do painel e o backend na mesma imagem: o backend (FastAPI, porta 8000)
responde a API e também entrega as telas. Fica tudo num endereço só, sem CORS e sem nginx.

```
Internet ──https──> serviço do Prospector (porta 8000)
                         ├── /            telas do painel (login, funil, conversas...)
                         ├── /api, /saude backend
                         ├── /webhook     mensagens da Evolution
                         └── Redis (rede interna do EasyPanel)
```

## 1. Redis

O Prospector usa um Redis pela rede interna do EasyPanel. Pode ser um serviço **Redis** novo no projeto
ou um que já existe (hoje: `redis-para-sistemas`, do projeto `mesaquevps`). As chaves do Prospector
começam com `prospector:`, então não se misturam com as de outros sistemas.

A URL de conexão interna (Internal Connection URL) do Redis vai em `REDIS_URL`. Ela tem o formato
`redis://default:<senha>@<projeto>_<serviço>:6379`.

O Redis guarda a espera que junta as mensagens seguidas do lead, a trava de cada conversa, o registro
do que o sistema enviou (para reconhecer o eco do WhatsApp) e qual cópia do backend roda o worker.
Se o Redis cair, o serviço continua no ar, mas as respostas da IA e o worker param até ele voltar.
A tela Verificações mostra o Redis.

## 2. Serviço do Prospector

Hoje: projeto `bbbb`, serviço `prospector-axos`.

1. **Fonte**: GitHub, repositório `Speedpro04/prospec-axos-hub`, branch `main`.
   **Build Path vazio** (ou `/`): o `Dockerfile` está na raiz.
2. **Build**: Dockerfile.
3. **Environment**: as linhas do arquivo `C:\CHAS-APIS-PROSCPETOR\PROSPECTOR-COLAR-NO-EASYPANEL.txt`
   (fica fora do repositório, porque tem chaves). Apague o que estiver lá antes e cole tudo.

   | Variável | Valor |
   |---|---|
   | `SUPABASE_URL` | `https://itcvtrmyoaayukgcogjh.supabase.co` |
   | `SUPABASE_SECRET_KEY` | a `sb_secret_...` (só no servidor) |
   | `ANTHROPIC_API_KEY` | a chave da Anthropic |
   | `MODELO` / `EFFORT` | `claude-haiku-5-5` / `low` |
   | `WHATSAPP_PROVIDER` | `evolution` |
   | `EVOLUTION_URL` / `EVOLUTION_API_KEY` | `https://whatsapp.yachtsatlas.online` e a chave da Evolution |
   | `WEBHOOK_TOKEN` | um segredo longo, só da produção |
   | `REDIS_URL` | a URL interna do Redis (passo 1) |
   | `ADMIN_TOKEN` | outro segredo longo |
   | `MODO_TESTE` | `true` até a liberação para leads reais |
   | `NUMEROS_PERMITIDOS` | o celular de teste, em `+55...` (vazio: nenhuma mensagem sai) |
   | `NUMERO_AVISO_MARCOS` | o celular que recebe os avisos |
   | `WORKER_ATIVO` | `false` até testar a resposta da IA |
   | `GOOGLE_PLACES_API_KEY` | chave do Google; sem ela, só o garimpo pelo Google Maps fica parado |
   | `GARIMPO_TETO_BUSCAS_MES` / `GARIMPO_HORA` | `900` / `7` |
   | `GARIMPO_CNPJ_AUTOMATICO` | `true` (baixa a base de CNPJ da Receita quando sai um mês novo; cerca de 7 GB) |
   | `VITE_SUPABASE_URL` | `https://itcvtrmyoaayukgcogjh.supabase.co` (vai para as telas, no build) |
   | `VITE_SUPABASE_PUBLISHABLE_KEY` | a `sb_publishable_...` (nunca a secreta: o build recusa) |
   | `VITE_COTACAO_DOLAR` | `5.50` |

   Sem `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `EVOLUTION_URL` e `EVOLUTION_API_KEY` o serviço não sobe
   (de propósito). As variáveis `VITE_` ficam gravadas no JavaScript das telas: depois de mudar uma
   delas, clique em **Deploy** (reiniciar não basta). O modo demonstração nunca liga em produção.

   Cuidado: o EasyPanel passa as variáveis para o build, e elas aparecem **abertas no log do build**.
   Não cole o log inteiro em chat, e-mail ou documento: copie só a parte do erro.
4. **Domínio**: o endereço do painel (por exemplo, `prospector.axoshub.com`), **porta de destino 8000**,
   HTTPS ligado.
5. **Réplicas**: uma basta. Com o `REDIS_URL`, a troca de versão fica segura: o EasyPanel sobe a versão
   nova antes de parar a antiga, e as duas não respondem a mesma conversa nem mandam abordagem em dobro
   (só a cópia líder roda o worker e a agenda do garimpo). Reiniciar não perde a resposta que estava
   para sair. **Sem `REDIS_URL`, use uma réplica só**: aí tudo fica na memória do processo.

Se o build parar em `open Dockerfile: no such file or directory`, o Build Path está apontando para
outra pasta: deixe vazio.

## 3. Supabase

Em **Authentication > URL Configuration**:
- **Site URL**: `https://<domínio do painel>`
- **Redirect URLs**: inclua `https://<domínio do painel>/nova-senha` (link de "Esqueci a senha").

Em **Authentication > Sign In / Providers > Email**, deixe "Allow new users to sign up" **desligado**.

## 4. Webhook da Evolution

Nas instâncias `Programa-Atlas` e `Axos-Relatorios`, aponte o webhook (evento `MESSAGES_UPSERT`) para:

```
https://<domínio do painel>/webhook/evolution/<WEBHOOK_TOKEN>
```

O token vai no caminho, por isso o log de acesso mostra `/webhook/evolution/***`.

## 5. Conferir depois do deploy

1. `https://<domínio do painel>/saude` responde `{"ok":true,"modo_teste":true,"estado":"redis"}`.
2. O login abre e a tela **Verificações** mostra Redis, banco, IA e números.
3. Em **Configurações**, os números aparecem com o estado da Evolution.

## Teste da imagem na sua máquina (opcional)

Com o Docker instalado, na pasta do projeto:

```powershell
docker compose --env-file frontend/.env.local up --build
```

Abre em http://localhost:8000 e usa o `backend/.env`.

## Conferência automática no GitHub

Cada push na `main` roda `.github/workflows/conferir.yml`: testes do backend e do painel, build da imagem
da raiz e um teste com o container no ar (`/saude`, rotas do React, `/api` pedindo login). Se ficar
vermelho, o deploy no EasyPanel provavelmente vai falhar do mesmo jeito.

## Alternativa: dois serviços

Os arquivos `backend/Dockerfile` (só a API, Build Path `/backend`) e `frontend/Dockerfile` (telas com nginx,
Build Path `/frontend`, variável `BACKEND_URL=http://<projeto>_<serviço do backend>:8000`) continuam no
repositório, para quem preferir separar. O caminho recomendado é o serviço único acima.
