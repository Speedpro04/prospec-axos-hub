# PRD: Prospector Axos Hub

Agente de IA que prospecta no WhatsApp para os produtos **Programa Atlas** (o Yachts Atlas, com o nome que vai ao mercado) e **Axos Relatórios**. Referência de experiência: Umbler Talk (caixa de atendimento), em versão para uso interno da Axos. São **dois atendentes de IA**, um por produto.

| Campo | Valor |
|---|---|
| Versão | 0.1 (rascunho) |
| Criado em | 18/12/2026 |
| Dono | Marcos (Axos Hub) |
| Repositório | https://github.com/Speedpro04/prospec-axos-hub |
| Pasta local | `C:\PROSPEÇÃO-AXOS` |
| Status | Fase 1 em construção |

---

## 1. Problema

A prospecção dos dois produtos é manual. O Marcos aborda as marinas e os inspetores um por um no WhatsApp, repete o mesmo roteiro, esquece follow-ups e não sabe com certeza quantos leads responderam, se qualificaram ou agendaram. Isso limita o volume e tira tempo de fechar negócio.

## 2. Solução

Um agente que:

1. recebe uma lista de leads (CSV ou Supabase);
2. manda a primeira abordagem pelo WhatsApp (Evolution API), respeitando limites para o número não ser banido;
3. conversa sozinho com quem responde, usando o Claude Haiku 5.5 e o roteiro de cada produto;
4. qualifica o lead e agenda uma call, ou passa a conversa para o Marcos quando o lead esquenta;
5. mostra tudo num painel com o visual Axos.

## 3. Produtos e públicos

| | Programa Atlas | Axos Relatórios |
|---|---|---|
| O que vende | Cofre de conformidade digital para iates: dossiês imutáveis verificáveis por QR | App de laudos técnicos (16 métodos), funciona sem internet |
| Para quem | Marinas e clubes náuticos com barcos acima de 45 pés; depois, operadores náuticos e empresas de cotas de embarcações | Empresas e inspetores de ensaios não destrutivos (END) e outras inspeções técnicas |
| Posicionamento | Governança operacional e rastreabilidade | Offline-first, Data Book e portal do cliente |
| Oferta atual | R$ 897/mês | R$ 147 a R$ 997/mês |
| Número de WhatsApp | Próprio: perfil "Marcos \| Programa Atlas" | Próprio: perfil "Marcos \| Axos Relatórios" |
| Objetivo da conversa | Agendar uma call de 15 min | Levar ao teste do app ou a uma demonstração |
| Site (só como link de acesso) | https://yachtsatlas.online | https://axosrelatorios.com |

Cada produto vira uma **campanha** no sistema, com público, roteiro e objetivo próprios. Novos produtos (Solara etc.) entram como novas campanhas, sem mudar o código.

## 4. Objetivos e métricas

| Métrica | Meta inicial (piloto de 30 dias) |
|---|---|
| Taxa de resposta à 1ª mensagem | ≥ 15% |
| Leads qualificados / respostas | ≥ 30% |
| Calls agendadas por semana | ≥ 3 |
| Número banido | 0 |
| Custo de IA por conversa | < R$ 0,05 |
| Tempo de resposta do agente | < 60 s, dentro do horário comercial |
| Conversas que precisaram de correção humana | < 10% |

## 5. Escopo do MVP

### Dentro
- **Campanhas**: criar e editar (produto, roteiro, objetivo, limites de envio, horário).
- **Leads**: importar CSV, deduplicar por telefone, normalizar para E.164 (+55...).
- **Fila de envio**: primeira abordagem com limite diário, janela de horário e intervalo aleatório.
- **Agente**: responder, qualificar, agendar e passar para humano (ver `AGENT.md`).
- **Follow-up**: até 2 lembretes para quem não respondeu (D+2 e D+5), depois encerra.
- **Opt-out**: "SAIR", "PARAR", "não tenho interesse" encerram o contato para sempre.
- **Handoff**: o Marcos assume a conversa pelo painel ou respondendo pelo próprio celular; a IA para naquela conversa.
- **Painel**: funil, leads, caixa de conversas, campanhas, configurações.
- **Notificação**: avisar o Marcos no WhatsApp pessoal quando um lead quente aparece ou uma call é agendada.
- **Garimpo** (adiantado em 20/12/2026; fonte CNPJ em 21/12/2026): busca diária de empresas, um estado por dia em rodízio, para cada produto. Cada produto escolhe a fonte: o **cadastro de CNPJ da Receita Federal** (dados abertos, sem custo por busca; padrão) ou o **Google Maps** pela API oficial do Google Places. A IA filtra o perfil, o backend confere o WhatsApp e quem passa entra em Leads como `novo`, para o Marcos revisar. Nada é enviado pelo garimpo. Detalhes em `AGENT.md`, seção 12, e `PAINEL.md`, seção 4.7.

### Fora (por enquanto)
- Áudio (transcrição e resposta com a voz clonada do Marcos pelo ElevenLabs). Já especificado em `AGENT.md`, seção 11; em espera desde 24/12/2026. Os áudios de `C:\audio-prospecção` ficam para depois.
- WhatsApp Cloud API oficial. A camada de provider já nasce trocável, mas só a Evolution é implementada.
- Multiusuário e equipe de vendas: só o Marcos no MVP.
- Cobrança e pagamento dentro da conversa.

## 6. Requisitos funcionais

| ID | Requisito |
|---|---|
| RF01 | Importar CSV com `nome, telefone, empresa, cidade, uf, observacao`; mostrar prévia e erros antes de gravar. |
| RF02 | Não importar telefone que já está na base ou em opt-out. |
| RF03 | Um lead pertence a uma campanha; o mesmo telefone não recebe duas campanhas ao mesmo tempo. |
| RF04 | O worker envia a 1ª mensagem respeitando `limite_diario`, `janela_inicio`, `janela_fim`, dias úteis e intervalo aleatório entre `intervalo_min` e `intervalo_max`. |
| RF05 | A 1ª mensagem é gerada com variação por lead (nome, empresa, cidade), nunca idêntica em massa. |
| RF06 | O webhook da Evolution recebe mensagens, grava e aciona o agente em até 5 s. |
| RF07 | Mensagens seguidas do lead (várias em poucos segundos) são agrupadas antes de responder (espera de 1,5 s; era 3 s até 24/12/2026). |
| RF08 | O agente usa as ferramentas descritas em `AGENT.md` e grava cada ação como evento. |
| RF09 | Opt-out é imediato, confirmado com uma mensagem curta e irreversível pelo agente. |
| RF10 | Quando o Marcos responde pelo celular (mensagem `fromMe` que não saiu do sistema), a conversa vira `humano` e a IA não responde mais nela. |
| RF11 | No painel, o Marcos pode assumir, devolver para a IA, pausar a campanha e ler o histórico completo. |
| RF12 | O agendamento gera um link (Google Calendar / Cal.com, a definir) ou registra o horário combinado e avisa o Marcos. |
| RF13 | Follow-ups automáticos param assim que o lead responde. |
| RF14 | O painel mostra o funil por campanha e por período. |
| RF15 | Cada chamada ao modelo grava os tokens usados (entrada, saída, cache) para calcular o custo. |
| RF16 | Cada campanha tem uma biblioteca de até 10 arquivos (imagem, vídeo, áudio e PDF) com o "quando usar". Só a IA envia, na conversa, depois que o lead responde; a primeira mensagem e os lembretes seguem só com texto (21/12/2026). |

## 7. Requisitos não funcionais

- **Anti-banimento**: no aquecimento, começar com 10 a 15 envios/dia por número e subir 10/semana até 50. Nunca disparar fora do horário. Pausar a campanha automaticamente se a taxa de bloqueio ou denúncia subir.
- **LGPD**: base legal de legítimo interesse B2B (contato comercial com empresas). Opt-out em toda conversa, dados mínimos, exclusão a pedido.
- **Segurança**: chaves só em `.env` ou nas variáveis do EasyPanel; webhook validado por token; RLS ativo em todas as tabelas; a chave secreta do Supabase só no backend.
- **Custo**: Haiku 5.5 com prompt caching no system prompt e nas ferramentas.
- **Confiabilidade**: mensagem recebida nunca se perde (grava antes de processar); reprocessamento idempotente pelo `id` da mensagem da Evolution.
- **Idioma**: português do Brasil em tudo.

## 8. Arquitetura

```
Lead (WhatsApp)
     |
Evolution API  ──webhook──>  backend (FastAPI, EasyPanel)
     ^                           |-- agente (Claude Haiku 5.5, API Anthropic)
     |                           |-- worker de envio e follow-up (fila)
     └────── envia ──────────────|-- Supabase (banco, auth, RLS)
                                 |
                       painel (React + Vite + Tailwind)
                       visual: C:\ARTDESIGN-AXOS\axos-design
```

| Camada | Tecnologia |
|---|---|
| Backend | Python 3.12, FastAPI, `anthropic` SDK, httpx, APScheduler ou worker próprio |
| Estado compartilhado | Redis (serviço no EasyPanel): agenda das respostas, travas, eco e liderança do worker (21/12/2026) |
| IA | `claude-haiku-5-5` (ver `AGENT.md`) |
| WhatsApp | Evolution API (instância já existente no Atlas) |
| Banco | Supabase, projeto `itcvtrmyoaayukgcogjh` |
| Frontend | React 19, TypeScript, Vite, Tailwind 4, supabase-js |
| Design | Tokens Axos: escuro, Archivo, navy `#0A2540`, dourado `#C9A24B`, raio 5px, sem emojis |
| Deploy | EasyPanel (mesmo padrão do Axos Relatórios) |

## 9. Modelo de dados (Supabase)

| Tabela | Campos principais |
|---|---|
| `campanhas` | id, nome, produto (`programa_atlas` / `axos_relatorios`), nome_atendente, site_url, roteiro, objetivo, limite_diario, janela_inicio, janela_fim, intervalo_min, intervalo_max, ativa, instancia_evolution |
| `leads` | id, campanha_id, nome, telefone (E.164, único), empresa, cidade, uf, observacao, status, score, origem, criado_em |
| `conversas` | id, lead_id, modo (`ia` / `humano` / `pausada`), ultima_mensagem_em, followups_enviados |
| `mensagens` | id, conversa_id, direcao (`entrada` / `saida`), autor (`lead` / `ia` / `humano`), texto, evolution_id (único), midia_id, criado_em |
| `midias` | id, campanha_id, tipo (`imagem` / `video` / `audio` / `documento`), nome, quando_usar, caminho (no bucket privado `midias` do Storage), mime, tamanho_bytes, criado_em |
| `eventos` | id, lead_id, tipo (qualificou, agendou, handoff, optout, erro...), dados (jsonb), criado_em |
| `optout` | telefone (PK), motivo, criado_em |
| `uso_ia` | id, conversa_id, modelo, tokens_entrada, tokens_saida, tokens_cache, custo_usd, criado_em |
| `garimpo` | produto (PK), ativo, campanha_id, fonte (`cnpj` / `google_maps`), estados, termos, buscas_por_dia, cnaes, cnae_secundaria, palavras, empresas_por_dia, atualizado_em, atualizado_por |
| `garimpo_rodadas` | id, produto, uf, fonte, origem (`agenda` / `painel`), iniciada_em, terminada_em, buscas, encontradas, novos, repetidos, sem_telefone, sem_whatsapp, optout, fora_do_perfil, custo_ia_usd, erro |
| `garimpo_vistos` | fonte, id_externo, produto (PK composta), resultado, visto_em (só o backend lê) |
| `cnaes` | codigo (PK, 7 números), descricao: a tabela de atividades da Receita |
| `cnpj_importacoes` | id, referencia (mês AAAA-MM), origem (`agenda` / `painel` / `linha_de_comando`), cnaes, filtros, iniciada_em, terminada_em, empresas, estatisticas, erro |
| `cnpj_empresas` | cnpj (PK), razao_social, nome_fantasia, nome_busca, matriz, cnae_principal, cnaes_secundarios, uf, cidade, endereco, cep, telefones, natureza, porte, inicio, referencia, importacao (só o backend lê) |

**Status do lead:** `novo → na_fila → abordado → respondeu → qualificado → agendado`, com saídas `sem_resposta`, `perdido` e `optout`.

## 10. Telas do painel

1. **Funil**: cartões (enviados, responderam, qualificados, agendados, opt-out) e gráfico por dia; filtro por campanha.
2. **Leads**: tabela com busca e filtro de status; importar CSV com prévia.
3. **Conversas**: lista à esquerda, chat à direita (estilo WhatsApp, cores Axos); botões *Assumir*, *Devolver à IA*, *Encerrar*; resumo do lead ao lado.
4. **Campanhas**: roteiro, objetivo, limites, horário, ligar e pausar.
5. **Configurações**: instância Evolution, número de aviso do Marcos, limites globais, custo do mês.
6. **Garimpo**: liga e desliga a busca diária por produto, campanha de destino, fonte (Receita Federal ou Google Maps), estados, atividades e palavras (Receita) ou termos e buscas por dia (Google), a situação da base da Receita e o histórico das rodadas.

## 11. Fases

| Fase | Entrega | Pronto quando |
|---|---|---|
| 1 | Banco + backend + agente | Uma conversa completa com o número de teste do Marcos, do envio ao agendamento, gravada no Supabase |
| 2 | Painel | O Marcos importa leads, acompanha e assume conversas sem abrir o Supabase |
| 3 | Piloto real | 30 dias, 1 campanha por produto, métricas da seção 4 medidas |
| 4 | Extras | Áudio, Cloud API oficial (o garimpo no Google Maps foi adiantado em 20/12/2026 e o por CNPJ em 21/12/2026) |

## 12. Riscos

| Risco | Mitigação |
|---|---|
| Número banido pelo WhatsApp | Aquecimento, limites, variação de texto, opt-out fácil, número dedicado à prospecção |
| IA promete algo errado (preço, prazo) | Roteiro com a oferta travada, proibição de inventar números, handoff em qualquer dúvida comercial |
| Lead percebe robô e se irrita | Tom humano, mensagens curtas, resposta honesta se perguntar ("sou o assistente do Marcos") |
| Custo fora de controle | Limite de turnos por conversa, registro de tokens, alerta de gasto |
| Vazamento de chave | `.env`, `.gitignore`, chave secreta só no backend |

## 13. Decisões em aberto

- [x] Um número de WhatsApp por produto ou um número só para os dois? **Um por produto** (19/12/2026).
- [ ] Ferramenta de agenda: link do Google Calendar, Cal.com ou só combinar o horário e avisar o Marcos?
- [x] ~~Como o agente se apresenta~~: escreve como o próprio Marcos, em primeira pessoa, sem "assistente" (21/12/2026).
- [x] Oferta do Programa Atlas: **R$ 897/mês** (19/12/2026).
- [x] Oferta do Axos Relatórios: **R$ 147 a R$ 997/mês** (19/12/2026). O roteiro ganhou os recursos do produto.
- [ ] O agente pode citar os preços ou continua deixando os valores para o Marcos?
- [ ] Áudio com a voz do Marcos: em espera desde 24/12/2026. Se voltar, qual serviço transcreve os áudios recebidos?
- [ ] Fonte inicial de leads: qual planilha?
