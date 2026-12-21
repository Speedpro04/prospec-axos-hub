-- Prospector Axos Hub: mídias das campanhas (21/12/2026)
--
-- Decisão do Marcos (21/12/2026): cada campanha tem a sua biblioteca de mídias (imagem, vídeo,
-- áudio e PDF). Só a IA envia, durante a conversa, depois que o lead responde e quando o
-- "quando usar" indica. A primeira mensagem continua só com texto.
--
-- 1. Bucket privado "midias" no Storage. Quem grava é o backend (chave secreta). O painel só lê,
--    para mostrar a prévia com um link assinado. A Evolution baixa o arquivo por um link assinado
--    que o backend gera na hora do envio.
-- 2. Tabela public.midias: um arquivo por linha, com o "quando usar" que vai para o prompt.
-- 3. public.mensagens.midia_id: a mensagem que levou um arquivo (o painel mostra o anexo e a IA
--    sabe o que já enviou, para não repetir).

-- 1. Storage
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('midias', 'midias', false, 16777216,
        array['image/jpeg', 'image/png', 'video/mp4', 'audio/mpeg', 'audio/ogg', 'audio/mp4', 'audio/aac',
              'application/pdf'])
on conflict (id) do nothing;

create policy midias_operador_le on storage.objects
  for select to authenticated
  using (bucket_id = 'midias' and (select public.is_operador()));

-- 2. Mídias da campanha
create table public.midias (
  id uuid primary key default gen_random_uuid(),
  campanha_id uuid not null references public.campanhas (id) on delete cascade,
  tipo text not null check (tipo in ('imagem', 'video', 'audio', 'documento')),
  nome text not null check (char_length(nome) between 1 and 120),
  quando_usar text not null check (char_length(quando_usar) between 5 and 300),
  caminho text not null unique,
  mime text not null,
  tamanho_bytes int not null check (tamanho_bytes between 1 and 16777216),
  criado_em timestamptz not null default now()
);
create index midias_campanha_idx on public.midias (campanha_id, criado_em);

alter table public.midias enable row level security;
create policy midias_operador on public.midias
  for select to authenticated using ((select public.is_operador()));

-- este projeto não dá permissão automática às tabelas novas (decisão de 20/12/2026)
grant select, insert, update, delete on public.midias to service_role;
grant select on public.midias to authenticated;
revoke all on public.midias from anon;
revoke insert, update, delete, truncate, trigger, references on public.midias from authenticated;

-- 3. Mensagem com anexo
alter table public.mensagens
  add column midia_id uuid references public.midias (id) on delete set null;
create index mensagens_midia_idx on public.mensagens (midia_id) where midia_id is not null;
