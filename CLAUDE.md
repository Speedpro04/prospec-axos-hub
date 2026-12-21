# CLAUDE.md: Prospector Axos Hub

Agente de prospecção por WhatsApp com Claude Haiku 5.5 para o **Yachts Atlas** e o **Axos Relatórios**.

## Leia antes de qualquer tarefa
1. `PRD.md`: o que é o produto, escopo, dados e fases.
2. `AGENT.md`: como o agente de IA funciona (modelo, tom, ferramentas, guardrails).
3. `PAINEL.md`: telas, componentes e regras visuais do painel.
4. `MEMORY.md`: decisões já tomadas e pendências. **Não rediscutir decisão registrada lá.**

## Fase atual
**Fase 1 (liberada em 18/12/2026):** banco + backend + agente. **Fase 2 (painel) liberada em 20/12/2026**, rodando em localhost antes de Docker e deploy. Docker e deploy no EasyPanel preparados em 20/12/2026 (passo a passo em `DEPLOY.md`). WhatsApp só para o número de teste do Marcos.

## Stack definida
- **Backend**: Python 3.12 + FastAPI, SDK oficial `anthropic`; deploy no EasyPanel.
- **IA**: `claude-haiku-5-5` (regras em `AGENT.md`, seção 1). Consultar a skill `claude-api` antes de escrever código com a API.
- **WhatsApp**: Evolution API (instância existente do Atlas). A camada de provider deve ser trocável (`WHATSAPP_PROVIDER=evolution`).
- **Banco**: Supabase, projeto `itcvtrmyoaayukgcogjh`, com RLS em todas as tabelas.
- **Estado compartilhado**: Redis (`REDIS_URL`; serviço no EasyPanel, Redis do Windows no desenvolvimento). Código em `backend/app/estado.py`.
- **Frontend**: React 19 + TypeScript + Vite + Tailwind 4 + supabase-js.

## Estrutura planejada
```
backend/     FastAPI: webhook, agente, worker de envio
frontend/    painel React
supabase/    migrations SQL
docs/        roteiros e material de apoio
```

## Design (obrigatório no frontend)
Fonte única: `C:\ARTDESIGN-AXOS\axos-design` (repo https://github.com/Speedpro04/ARTDESIGN-AXOS).
- Tokens: `axos-design/tokens/dist/tokens.css`. Nunca inventar cor, fonte ou raio fora deles.
- Regras de `axos-design/.claude/skills/axos-design/SKILL.md`:
  - só tema escuro;
  - fonte Archivo;
  - raio de 5px;
  - navy `#0A2540`, fundo `#07182B`, superfície `#0D2D4D`, dourado `#C9A24B` só como acento;
  - **exceção do Prospector (decisão do Marcos, 20/12/2026)**: o menu lateral usa o azul-marinho, e a área de conteúdo usa grafite (fundo `#191919`, cartões `#252525`, destaque `#303030`, bordas `#404040`, texto `#EFEFEF`, secundário `#A6A6A6`). Esses tons ficam em `frontend/src/styles/prospector.css` até virarem camada de produto no axos-design;
  - sem emojis, ícones de traço (lucide-react);
  - contraste WCAG AA e alvo de toque de 44px.
- Conferir também `axos-design/docs/qualidade-checklist.md`.

## Regras
- **Segredos**: nunca escrever chave em código, documento ou commit. Usar `.env` (local) e as variáveis do EasyPanel (produção). O arquivo `prospec-axos-hub.txt` tem chaves em texto aberto e **nunca** vai para o git.
- A chave secreta do Supabase (`sb_secret_...`) só no backend. No frontend, só a publishable key.
- **WhatsApp em teste**: só para o número de teste do Marcos. Nunca disparar para leads reais sem liberação explícita.
- Toda mudança de banco é feita por migration em `supabase/`, nunca editando direto no painel.
- Textos de interface, mensagens e commits em **português do Brasil**.
- Ao tomar ou receber uma decisão nova, registrar em `MEMORY.md` (data no formato dd/mm/aaaa).
- Commits terminam com:
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`

## Projetos relacionados (somente leitura)
| Pasta | O que tem |
|---|---|
| `C:\YACTHS-ATLAS-OFICIAL` | Sistema Yachts Atlas (PRD, regras) |
| `C:\7-VENDAS-YACHTS-ATLAS` | LP de vendas e roteiro de abordagem (`7-VENDAS-IATES.txt`) |
| `C:\STACK-AXOS-RELATORIOS` | Stack e textos do Axos Relatórios |
| `C:\1-api-evo-atlas` | Dados da Evolution API do Atlas |
| `C:\audio-prospecção` | Áudios de prospecção (fase futura) |

Essas pastas contêm credenciais: ler só o necessário e nunca copiar chaves para este repositório.
