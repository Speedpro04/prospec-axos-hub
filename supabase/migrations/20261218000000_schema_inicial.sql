-- Prospector Axos Hub: schema inicial (Fase 1)
-- Tabelas do PRD, seção 9. RLS ativo em todas.
-- O backend usa a chave secreta (ignora RLS). O painel usa a publishable key
-- e só enxerga dados se o usuário logado estiver em public.operadores.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------------
-- Tipos
-- ---------------------------------------------------------------------------
create type produto_t as enum ('programa_atlas', 'axos_relatorios');
create type lead_status_t as enum (
  'novo', 'na_fila', 'abordado', 'respondeu', 'qualificado', 'agendado',
  'sem_resposta', 'perdido', 'optout'
);
create type conversa_modo_t as enum ('ia', 'humano', 'pausada');
create type direcao_t as enum ('entrada', 'saida');
create type autor_t as enum ('lead', 'ia', 'humano', 'sistema');

-- ---------------------------------------------------------------------------
-- Operadores do painel (quem pode ver os dados pelo front)
-- ---------------------------------------------------------------------------
create table public.operadores (
  user_id uuid primary key references auth.users (id) on delete cascade,
  nome text not null,
  criado_em timestamptz not null default now()
);

create or replace function public.is_operador()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (select 1 from public.operadores o where o.user_id = (select auth.uid()));
$$;

revoke all on function public.is_operador() from public;
grant execute on function public.is_operador() to authenticated;

-- ---------------------------------------------------------------------------
-- Campanhas
-- ---------------------------------------------------------------------------
create table public.campanhas (
  id uuid primary key default gen_random_uuid(),
  nome text not null,
  produto produto_t not null,
  nome_atendente text not null default 'assistente do Marcos',
  site_url text,
  objetivo text not null,
  roteiro text not null default '',
  limite_diario int not null default 20 check (limite_diario between 1 and 50),
  janela_inicio time not null default '09:00',
  janela_fim time not null default '18:00',
  pausa_almoco_inicio time default '12:00',
  pausa_almoco_fim time default '14:00',
  intervalo_min_seg int not null default 180 check (intervalo_min_seg >= 60),
  intervalo_max_seg int not null default 480,
  followup_dias int[] not null default '{2,5}',
  ativa boolean not null default false,
  instancia_evolution text not null,
  criado_em timestamptz not null default now(),
  atualizado_em timestamptz not null default now(),
  check (intervalo_max_seg >= intervalo_min_seg),
  check (janela_fim > janela_inicio)
);

-- ---------------------------------------------------------------------------
-- Leads
-- ---------------------------------------------------------------------------
create table public.leads (
  id uuid primary key default gen_random_uuid(),
  campanha_id uuid not null references public.campanhas (id) on delete restrict,
  nome text,
  telefone text not null unique check (telefone ~ '^\+[1-9][0-9]{7,14}$'),
  empresa text,
  cidade text,
  uf char(2),
  observacao text,
  status lead_status_t not null default 'novo',
  score int check (score between 0 and 100),
  qualificacao jsonb not null default '{}'::jsonb,
  resumo text,
  origem text not null default 'csv',
  abordado_em timestamptz,
  criado_em timestamptz not null default now(),
  atualizado_em timestamptz not null default now()
);
create index leads_campanha_status_idx on public.leads (campanha_id, status);

-- ---------------------------------------------------------------------------
-- Conversas e mensagens
-- ---------------------------------------------------------------------------
create table public.conversas (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null unique references public.leads (id) on delete cascade,
  modo conversa_modo_t not null default 'ia',
  respostas_ia int not null default 0,
  followups_enviados int not null default 0,
  ultima_mensagem_em timestamptz,
  ultima_entrada_em timestamptz,
  ultima_saida_em timestamptz,
  criado_em timestamptz not null default now()
);
create index conversas_modo_idx on public.conversas (modo, ultima_mensagem_em desc);

create table public.mensagens (
  id uuid primary key default gen_random_uuid(),
  conversa_id uuid not null references public.conversas (id) on delete cascade,
  direcao direcao_t not null,
  autor autor_t not null,
  texto text not null,
  evolution_id text unique,
  processada boolean not null default false,
  criado_em timestamptz not null default now()
);
create index mensagens_conversa_idx on public.mensagens (conversa_id, criado_em);
create index mensagens_pendentes_idx on public.mensagens (conversa_id)
  where direcao = 'entrada' and processada = false;

-- ---------------------------------------------------------------------------
-- Eventos, opt-out e uso de IA
-- ---------------------------------------------------------------------------
create table public.eventos (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid references public.leads (id) on delete cascade,
  tipo text not null,
  dados jsonb not null default '{}'::jsonb,
  criado_em timestamptz not null default now()
);
create index eventos_lead_idx on public.eventos (lead_id, criado_em desc);
create index eventos_tipo_idx on public.eventos (tipo, criado_em desc);

create table public.optout (
  telefone text primary key,
  motivo text,
  criado_em timestamptz not null default now()
);

create table public.uso_ia (
  id uuid primary key default gen_random_uuid(),
  conversa_id uuid references public.conversas (id) on delete set null,
  modelo text not null,
  tokens_entrada int not null default 0,
  tokens_saida int not null default 0,
  tokens_cache_leitura int not null default 0,
  tokens_cache_escrita int not null default 0,
  custo_usd numeric(12, 6) not null default 0,
  criado_em timestamptz not null default now()
);
create index uso_ia_data_idx on public.uso_ia (criado_em);

-- ---------------------------------------------------------------------------
-- atualizado_em automático
-- ---------------------------------------------------------------------------
create or replace function public.tocar_atualizado_em()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.atualizado_em := now();
  return new;
end;
$$;

create trigger campanhas_atualizado before update on public.campanhas
  for each row execute function public.tocar_atualizado_em();
create trigger leads_atualizado before update on public.leads
  for each row execute function public.tocar_atualizado_em();

-- ---------------------------------------------------------------------------
-- RLS: tudo fechado; operador logado lê e escreve pelo painel
-- ---------------------------------------------------------------------------
alter table public.operadores enable row level security;
alter table public.campanhas enable row level security;
alter table public.leads enable row level security;
alter table public.conversas enable row level security;
alter table public.mensagens enable row level security;
alter table public.eventos enable row level security;
alter table public.optout enable row level security;
alter table public.uso_ia enable row level security;

create policy operadores_proprio on public.operadores
  for select to authenticated using (user_id = (select auth.uid()));

create policy campanhas_operador on public.campanhas
  for all to authenticated using ((select public.is_operador())) with check ((select public.is_operador()));
create policy leads_operador on public.leads
  for all to authenticated using ((select public.is_operador())) with check ((select public.is_operador()));
create policy conversas_operador on public.conversas
  for all to authenticated using ((select public.is_operador())) with check ((select public.is_operador()));
create policy mensagens_operador on public.mensagens
  for select to authenticated using ((select public.is_operador()));
create policy eventos_operador on public.eventos
  for select to authenticated using ((select public.is_operador()));
create policy optout_operador on public.optout
  for select to authenticated using ((select public.is_operador()));
create policy uso_ia_operador on public.uso_ia
  for select to authenticated using ((select public.is_operador()));

-- Realtime para a caixa de conversas do painel (Fase 2)
alter publication supabase_realtime add table public.mensagens, public.conversas;
