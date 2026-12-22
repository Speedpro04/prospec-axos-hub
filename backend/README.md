# Backend do Prospector Axos

FastAPI + Claude Haiku 5.5 + Evolution API + Supabase. As regras do agente estão em `../AGENT.md`.

## Rodar na máquina

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
copy .env.example .env   # preencha o .env
.venv\Scripts\python -m pytest
.venv\Scripts\uvicorn app.main:app --reload
```

Credencial da Anthropic na máquina de desenvolvimento: `ant auth login` (ou `ANTHROPIC_API_KEY` no `.env`).

## Primeiro teste ponta a ponta (Fase 1)

1. Aplicar `../supabase/migrations/20261218000000_schema_inicial.sql` no Supabase.
2. Editar e rodar `../supabase/seed_teste.sql` (número de teste e nome da instância).
3. No `.env`: `MODO_TESTE=true` e `NUMEROS_PERMITIDOS` só com o número de teste.
4. Na Evolution, apontar o webhook (evento `MESSAGES_UPSERT`) para `https://<backend>/webhook/evolution/<WEBHOOK_TOKEN>`.
5. Testar a conversa sem WhatsApp: `POST /simular` com o header `X-Admin-Token`.
6. Ligar a campanha (`ativa = true`) e `WORKER_ATIVO=true` para a primeira abordagem sair.

## Estrutura

| Pasta | O que faz |
|---|---|
| `app/agente/` | prompt, ferramentas, loop com o modelo e custo |
| `app/servicos/atendimento.py` | webhook: grava, agrupa mensagens, chama o agente, handoff e opt-out |
| `app/servicos/envio.py` | worker: primeira abordagem, follow-ups, janela, limites e pausa automática |
| `app/whatsapp/` | provider trocável; `ProviderProtegido` aplica a trava do modo de teste |
| `app/repo*.py` | acesso ao Supabase e versão em memória para testes |

Roda com **um processo só** (`--workers 1`): o agrupamento de 3 s e o worker ficam em memória.
