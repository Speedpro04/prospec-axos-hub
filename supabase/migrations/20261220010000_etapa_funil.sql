-- Prospector Axos Hub: registro das etapas do funil (20/12/2026)
--
-- Pedido do Marcos: registrar as conversas de meio e de final de funil.
-- Etapa vem do status do lead:
--   topo      novo, na_fila, abordado, sem_resposta (ainda não respondeu)
--   meio      respondeu (conversa em andamento, em qualificação)
--   final     qualificado, agendado (perfil confirmado; falta ou já tem a call com o Marcos)
--   encerrada perdido, optout
-- Toda mudança de etapa grava um evento 'etapa' com a hora, venha da IA, do worker ou do painel.

create or replace function public.etapa_funil(s public.lead_status_t)
returns text
language sql
immutable
set search_path = ''
as $$
  select case
    when s = 'respondeu' then 'meio'
    when s in ('qualificado', 'agendado') then 'final'
    when s in ('perdido', 'optout') then 'encerrada'
    else 'topo'
  end;
$$;

create or replace function public.registrar_etapa_funil()
returns trigger
language plpgsql
set search_path = ''
as $$
declare
  de text := public.etapa_funil(old.status);
  para text := public.etapa_funil(new.status);
begin
  if de is distinct from para then
    insert into public.eventos (lead_id, tipo, dados)
    values (new.id, 'etapa', jsonb_build_object(
      'de', de, 'para', para, 'status_de', old.status, 'status_para', new.status));
  end if;
  return new;
end;
$$;

revoke all on function public.registrar_etapa_funil() from public, anon, authenticated;

create trigger leads_etapa_funil
  after update of status on public.leads
  for each row
  when (old.status is distinct from new.status)
  execute function public.registrar_etapa_funil();

-- Tempo real da tela de Conversas: status do lead muda a etapa na lista sem recarregar.
alter publication supabase_realtime add table public.leads;
