-- Prospector Axos Hub: ensaio do scheduler no número de teste (22/12/2026)
--
-- Pedido do Marcos: ver o scheduler abordando como numa prospecção de verdade, 5 vezes antes e 5 depois
-- do almoço, só no número de teste. O telefone do lead é único, então o ensaio aborda o mesmo lead várias
-- vezes: a cada linha a conversa recomeça do zero (sem apagar nada) e sai a primeira mensagem.
-- O backend só executa com o modo de teste ligado e com o telefone na lista de permitidos.

create table if not exists public.ensaios (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null references public.leads(id) on delete cascade,
  quando timestamptz not null,
  feito_em timestamptz,
  resultado text,
  criado_em timestamptz not null default now(),
  unique (lead_id, quando)
);

comment on table public.ensaios is
  'Abordagens de ensaio no número de teste. Só o backend usa. Apagar as linhas sem feito_em cancela o ensaio.';

create index if not exists ensaios_pendentes on public.ensaios (quando) where feito_em is null;

-- Sem política: com RLS ligado, só o backend (service_role) lê e grava.
alter table public.ensaios enable row level security;
revoke all on public.ensaios from public, anon, authenticated;
grant select, insert, update, delete on public.ensaios to service_role;
