-- Prospector Axos Hub: permissões das tabelas (20/12/2026)
--
-- Este projeto do Supabase não dá permissão automática às tabelas novas para os
-- papéis da API. Sem estas concessões, o backend (chave secreta = service_role)
-- e o painel (usuário logado = authenticated) recebem "permission denied".
--
-- Regra: toda migration que criar tabela nova deve trazer os seus "grant".

-- Backend: lê e grava tudo (a chave secreta ignora o RLS).
grant select, insert, update, delete on
  public.operadores, public.campanhas, public.leads, public.conversas,
  public.mensagens, public.eventos, public.optout, public.uso_ia
to service_role;

-- Painel: por enquanto só lê. O RLS limita a quem está em public.operadores
-- (e, em operadores, só a própria linha). Escrita entra quando as telas de
-- Conversas e Campanhas precisarem, numa migration própria.
grant select on
  public.operadores, public.campanhas, public.leads, public.conversas,
  public.mensagens, public.eventos, public.optout, public.uso_ia
to authenticated;

-- Visitante sem login (publishable key): nada. Tira também privilégios que não
-- servem ao painel e que o padrão do projeto deixou (TRUNCATE ignora o RLS).
revoke truncate, trigger, references on
  public.operadores, public.campanhas, public.leads, public.conversas,
  public.mensagens, public.eventos, public.optout, public.uso_ia
from anon, authenticated;
