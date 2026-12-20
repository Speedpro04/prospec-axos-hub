-- Prospector Axos Hub: envio por campanha (20/12/2026)
--
-- Tela de Campanhas (PAINEL.md, seção 4.5) e anti-banimento (AGENT.md, seção 8):
--   dias_semana        dias em que a campanha envia (1 = segunda ... 7 = domingo); antes era fixo em dias úteis
--   aquecimento        liga o aumento automático do limite: começa em 15 por dia e sobe 10 por semana,
--                      até o limite_diario (que passa a ser o teto)
--   aquecimento_desde  dia em que o aquecimento começou a contar; volta para hoje quando é religado
-- Uma campanha ativa por instância: duas campanhas ativas no mesmo chip dobrariam os envios do dia.
-- uso_ia.campanha_id: custo da IA que não tem conversa (o simulador da aba Testar) também conta
-- nas Medições, no produto certo.

alter table public.campanhas
  add column dias_semana smallint[] not null default '{1,2,3,4,5}',
  add column aquecimento boolean not null default true,
  add column aquecimento_desde date not null default ((now() at time zone 'America/Sao_Paulo')::date);

alter table public.campanhas
  add constraint campanhas_dias_semana_check
    check (cardinality(dias_semana) between 1 and 7 and dias_semana <@ '{1,2,3,4,5,6,7}'::smallint[]),
  add constraint campanhas_followup_check
    check (cardinality(followup_dias) <= 2);

create unique index campanhas_uma_ativa_por_instancia
  on public.campanhas (instancia_evolution)
  where ativa;

alter table public.uso_ia
  add column campanha_id uuid references public.campanhas (id) on delete set null;

create index uso_ia_campanha_idx on public.uso_ia (campanha_id) where campanha_id is not null;
