-- Prospector Axos Hub: recomeçar a conversa com a IA sem apagar nada (21/12/2026)
--
-- Pedido do Marcos para os testes (21/12/2026, "Não apague"): a IA precisa poder começar uma
-- conversa do zero (entrada suave, pergunta do nome) sem apagar as mensagens antigas.
-- conversas.reiniciada_em marca o recomeço: a IA só lê as mensagens criadas depois dessa hora.
-- O painel continua mostrando a conversa inteira.

alter table public.conversas
  add column if not exists reiniciada_em timestamptz;

comment on column public.conversas.reiniciada_em is
  'Recomeço da conversa com a IA (botão "Recomeçar com a IA" no painel). A IA só lê mensagens posteriores.';
