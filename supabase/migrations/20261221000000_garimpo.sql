-- Prospector Axos Hub: garimpeiro de leads (20/12/2026).
-- Procura empresas no Google Maps (API oficial do Google Places), um estado por dia em rodízio,
-- para cada produto. A IA confere se a empresa tem o perfil, o backend confere se o número tem
-- WhatsApp, e quem passa entra em leads como "novo" (origem garimpo_maps) para o Marcos revisar.
-- O painel lê estas tabelas (RLS de operador) e grava pelo backend (/api/garimpo).

-- Configuração por produto
create table public.garimpo (
  produto produto_t primary key,
  ativo boolean not null default false,
  campanha_id uuid references public.campanhas (id) on delete set null,
  estados char(2)[] not null default '{}',
  termos text[] not null default '{}',
  buscas_por_dia smallint not null default 10 check (buscas_por_dia between 1 and 60),
  atualizado_em timestamptz not null default now(),
  atualizado_por text,
  check (cardinality(termos) <= 10),
  check (estados <@ array['AC','AL','AM','AP','BA','CE','DF','ES','GO','MA','MG','MS','MT','PA','PB','PE',
                          'PI','PR','RJ','RN','RO','RR','RS','SC','SE','SP','TO']::char(2)[])
);

insert into public.garimpo (produto, termos) values
  ('programa_atlas', array['marina', 'clube náutico', 'iate clube', 'garagem náutica']),
  ('axos_relatorios', array['ensaios não destrutivos', 'inspeção de solda', 'inspeção de equipamentos',
                            'ultrassom industrial']);

-- Uma linha por rodada (agendada ou pedida no painel)
create table public.garimpo_rodadas (
  id uuid primary key default gen_random_uuid(),
  produto produto_t not null,
  uf char(2) not null,
  fonte text not null default 'google_maps',
  origem text not null default 'agenda' check (origem in ('agenda', 'painel')),
  iniciada_em timestamptz not null default now(),
  terminada_em timestamptz,
  buscas int not null default 0,          -- chamadas cobradas pelo Google
  encontradas int not null default 0,
  novos int not null default 0,           -- entraram em leads
  repetidos int not null default 0,       -- já vistos antes ou já na base
  sem_telefone int not null default 0,
  sem_whatsapp int not null default 0,
  optout int not null default 0,
  fora_do_perfil int not null default 0,  -- a IA disse que não é cliente
  custo_ia_usd numeric(10, 6) not null default 0,
  erro text
);
create index garimpo_rodadas_produto_idx on public.garimpo_rodadas (produto, iniciada_em desc);
create index garimpo_rodadas_iniciada_idx on public.garimpo_rodadas (iniciada_em);

-- O que já foi visto, para não pagar de novo a avaliação nem a conferência do WhatsApp
create table public.garimpo_vistos (
  fonte text not null,
  id_externo text not null,
  produto produto_t not null,
  resultado text not null,
  visto_em timestamptz not null default now(),
  primary key (fonte, id_externo, produto)
);

alter table public.garimpo enable row level security;
alter table public.garimpo_rodadas enable row level security;
alter table public.garimpo_vistos enable row level security;

create policy garimpo_operador on public.garimpo
  for select to authenticated using ((select public.is_operador()));
create policy garimpo_rodadas_operador on public.garimpo_rodadas
  for select to authenticated using ((select public.is_operador()));
-- garimpo_vistos: só o backend (sem política para o painel)

-- este projeto não dá permissão automática às tabelas novas (decisão de 20/12/2026)
grant select, insert, update on public.garimpo to service_role;
grant select, insert, update on public.garimpo_rodadas to service_role;
grant select, insert, update, delete on public.garimpo_vistos to service_role;
grant select on public.garimpo, public.garimpo_rodadas to authenticated;
revoke all on public.garimpo, public.garimpo_rodadas, public.garimpo_vistos from anon;
revoke insert, update, delete, truncate, trigger, references
  on public.garimpo, public.garimpo_rodadas from authenticated;
revoke all on public.garimpo_vistos from authenticated;
