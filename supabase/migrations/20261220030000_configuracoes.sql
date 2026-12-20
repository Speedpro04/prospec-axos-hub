-- Prospector Axos Hub: tela de Configurações (20/12/2026).
-- Uma linha só (id = 1) com o que o Marcos muda pelo painel: número dos avisos, quais avisos
-- chegam, teto de abordagens por dia somando os dois números e alerta de gasto com IA.
-- Modo de teste e números liberados continuam só no servidor (NUMEROS_PERMITIDOS): o painel não mexe.
-- O painel lê esta tabela direto (RLS de operador) e grava pelo backend (PATCH /api/configuracoes).

create table public.configuracoes (
  id smallint primary key default 1 check (id = 1),
  numero_aviso text check (numero_aviso is null or numero_aviso ~ '^\+[1-9][0-9]{7,14}$'),
  aviso_handoff boolean not null default true,          -- conversa passada para o Marcos (lead quente)
  aviso_agendamento boolean not null default true,      -- call agendada pela IA
  aviso_desconectado boolean not null default true,     -- número caiu na Evolution
  aviso_campanha_pausada boolean not null default true, -- pausa automática por baixa resposta
  aviso_fora_do_esperado boolean not null default true, -- número fora da base ou lead no número errado
  teto_envios_dia smallint not null default 100 check (teto_envios_dia between 1 and 100),
  -- alerta de gasto em reais, com a cotação do painel (VITE_COTACAO_DOLAR) no dia em que foi salvo
  alerta_gasto_reais numeric(10, 2) check (alerta_gasto_reais is null or alerta_gasto_reais > 0),
  alerta_cotacao numeric(8, 4) check (alerta_cotacao is null or alerta_cotacao > 0),
  alerta_gasto_avisado_em date,                         -- último alerta enviado (um por mês)
  atualizado_em timestamptz not null default now(),
  atualizado_por text,
  constraint configuracoes_alerta_check check ((alerta_gasto_reais is null) = (alerta_cotacao is null))
);

insert into public.configuracoes (id) values (1);

alter table public.configuracoes enable row level security;

create policy configuracoes_operador on public.configuracoes
  for select to authenticated
  using ((select public.is_operador()));

-- este projeto não dá permissão automática às tabelas novas (decisão de 20/12/2026)
grant select, insert, update on public.configuracoes to service_role;
grant select on public.configuracoes to authenticated;
revoke all on public.configuracoes from anon;
revoke insert, update, delete, truncate, trigger, references on public.configuracoes from authenticated;
