# Painel do Prospector Axos

React 19 + TypeScript + Vite + Tailwind 4 + supabase-js. Regras visuais em `../PAINEL.md`.

## Rodar em localhost

```powershell
cd frontend
npm install
npm run dev
```

Abre em http://localhost:5177. As variáveis ficam em `frontend/.env.local` (modelo em `.env.example`):

- `VITE_MODO_DEMO=1`: dados fictícios, sem login (só no `npm run dev`; o build sempre pede login).
- `VITE_COTACAO_DOLAR`: cotação usada para mostrar o custo de IA em reais.
- `VITE_MODO_DEMO=0`: dados reais. Precisa de um usuário criado no Supabase (Authentication) e incluído em `public.operadores`.

A tela Verificações chama `/api/verificacoes`. Em localhost, o Vite repassa `/api` para o backend na porta 8000:

```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

## Outros comandos

- `npm test`: testes do cálculo das medições (vitest).
- `npm run build`: confere os tipos e gera `dist/`.
- `npm run tokens`: copia de novo os tokens do `axos-design` (rodar quando eles mudarem lá).
