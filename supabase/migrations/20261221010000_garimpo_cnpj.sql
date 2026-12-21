-- Prospector Axos Hub: garimpo pela base de CNPJ da Receita Federal (21/12/2026).
-- Cada produto escolhe a fonte: a Receita (dados abertos de CNPJ, sem custo por busca) ou o Google Maps.
-- A base guarda só as empresas ativas, com telefone, que servem ao filtro de algum produto
-- (atividades CNAE, atividade secundária e palavras no nome). O backend baixa o mês novo da Receita
-- sozinho (cerca de 7 GB) e troca a base no fim. O painel lê a situação; quem grava é o backend.

-- 1. Atividades econômicas (CNAE), com o nome, para o painel e para a IA. A migration traz só as
-- ligadas aos dois produtos; o backend completa a tabela inteira com o Cnaes.zip da Receita.
create table public.cnaes (
  codigo char(7) primary key check (codigo ~ '^[0-9]{7}$'),
  descricao text not null
);

insert into public.cnaes (codigo, descricao) values
  ('0910600', 'Atividades de apoio à extração de petróleo e gás natural'),
  ('2511000', 'Fabricação de estruturas metálicas'),
  ('2513600', 'Fabricação de obras de caldeiraria pesada'),
  ('2521700', 'Fabricação de tanques, reservatórios metálicos e caldeiras para aquecimento central'),
  ('2522500', 'Fabricação de caldeiras geradoras de vapor, exceto para aquecimento central e para veículos'),
  ('3011301', 'Construção de embarcações de grande porte'),
  ('3011302', 'Construção de embarcações para uso comercial e para usos especiais, exceto de grande porte'),
  ('3012100', 'Construção de embarcações para esporte e lazer'),
  ('3311200', 'Manutenção e reparação de tanques, reservatórios metálicos e caldeiras, exceto para veículos'),
  ('3312102', 'Manutenção e reparação de aparelhos e instrumentos de medida, teste e controle'),
  ('3314701', 'Manutenção e reparação de máquinas motrizes não-elétricas'),
  ('3317101', 'Manutenção e reparação de embarcações e estruturas flutuantes'),
  ('3317102', 'Manutenção e reparação de embarcações para esporte e lazer'),
  ('3321000', 'Instalação de máquinas e equipamentos industriais'),
  ('4292801', 'Montagem de estruturas metálicas'),
  ('4292802', 'Obras de montagem industrial'),
  ('4763605', 'Comércio varejista de embarcações e outros veículos recreativos; peças e acessórios'),
  ('5011401', 'Transporte marítimo de cabotagem - Carga'),
  ('5011402', 'Transporte marítimo de cabotagem - passageiros'),
  ('5012201', 'Transporte marítimo de longo curso - Carga'),
  ('5012202', 'Transporte marítimo de longo curso - Passageiros'),
  ('5021101', 'Transporte por navegação interior de carga, municipal, exceto travessia'),
  ('5021102', 'Transporte por navegação interior de carga, intermunicipal, interestadual e internacional, exceto travessia'),
  ('5022001', 'Transporte por navegação interior de passageiros em linhas regulares, municipal, exceto travessia'),
  ('5022002', 'Transporte por navegação interior de passageiros em linhas regulares, intermunicipal, interestadual e internacional, exceto travessia'),
  ('5030101', 'Navegação de apoio marítimo'),
  ('5030102', 'Navegação de apoio portuário'),
  ('5030103', 'Serviço de rebocadores e empurradores'),
  ('5091201', 'Transporte por navegação de travessia, municipal'),
  ('5091202', 'Transporte por navegação de travessia intermunicipal, interestadual e internacional'),
  ('5099801', 'Transporte aquaviário para passeios turísticos'),
  ('5099899', 'Outros transportes aquaviários não especificados anteriormente'),
  ('5231101', 'Administração da infra-estrutura portuária'),
  ('5231102', 'Atividades do Operador Portuário'),
  ('5231103', 'Gestão de terminais aquaviários'),
  ('5232000', 'Atividades de agenciamento marítimo'),
  ('5239701', 'Serviços de praticagem'),
  ('5239799', 'Atividades auxiliares dos transportes aquaviários não especificadas anteriormente'),
  ('7112000', 'Serviços de engenharia'),
  ('7119703', 'Serviços de desenho técnico relacionados à arquitetura e engenharia'),
  ('7119704', 'Serviços de perícia técnica relacionados à segurança do trabalho'),
  ('7119799', 'Atividades técnicas relacionadas à engenharia e arquitetura não especificadas anteriormente'),
  ('7120100', 'Testes e análises técnicas'),
  ('7719501', 'Locação de embarcações sem tripulação, exceto para fins recreativos'),
  ('7721700', 'Aluguel de equipamentos recreativos e esportivos'),
  ('8299799', 'Outras atividades de serviços prestados principalmente às empresas não especificadas anteriormente'),
  ('8591100', 'Ensino de esportes'),
  ('9311500', 'Gestão de instalações de esportes'),
  ('9312300', 'Clubes sociais, esportivos e similares'),
  ('9319101', 'Produção e promoção de eventos esportivos'),
  ('9319199', 'Outras atividades esportivas não especificadas anteriormente'),
  ('9329899', 'Outras atividades de recreação e lazer não especificadas anteriormente');

-- 2. Configuração por produto: fonte, atividades, palavras e empresas por dia
alter table public.garimpo
  add column fonte text not null default 'cnpj' check (fonte in ('cnpj', 'google_maps')),
  add column cnaes char(7)[] not null default '{}',
  add column cnae_secundaria boolean not null default false,
  add column palavras text[] not null default '{}',
  add column empresas_por_dia smallint not null default 100 check (empresas_por_dia between 10 and 500),
  add constraint garimpo_cnaes_max check (cardinality(cnaes) <= 20),
  add constraint garimpo_palavras_max check (cardinality(palavras) <= 20);

update public.garimpo set
  cnaes = array['9329899', '9312300', '3317102', '5099801', '5239799']::char(7)[],
  palavras = array['marina', 'náutic', 'iate', 'yacht', 'boat', 'barco']
where produto = 'programa_atlas';
update public.garimpo set cnaes = array['7120100']::char(7)[] where produto = 'axos_relatorios';

-- 3. Cada atualização da base (a última que terminou sem erro é a que vale)
create table public.cnpj_importacoes (
  id uuid primary key default gen_random_uuid(),
  referencia char(7) check (referencia ~ '^[0-9]{4}-[0-9]{2}$'),  -- mês da Receita (AAAA-MM)
  origem text not null default 'agenda' check (origem in ('agenda', 'painel', 'linha_de_comando')),
  cnaes char(7)[] not null default '{}',
  filtros jsonb not null default '{}',      -- o filtro de cada produto com que a base foi montada
  iniciada_em timestamptz not null default now(),
  terminada_em timestamptz,
  empresas int not null default 0,
  estatisticas jsonb not null default '{}',
  erro text
);
create index cnpj_importacoes_iniciada_idx on public.cnpj_importacoes (iniciada_em desc);

-- 4. A base: empresas da Receita que servem a algum produto
create table public.cnpj_empresas (
  cnpj char(14) primary key check (cnpj ~ '^[0-9]{14}$'),
  razao_social text,
  nome_fantasia text,
  nome_busca text not null,                -- razão social e nome fantasia em maiúsculas, sem acento
  matriz boolean not null default true,
  cnae_principal char(7) not null,
  cnaes_secundarios char(7)[] not null default '{}',
  uf char(2) not null,
  cidade text,
  endereco text,
  cep text,
  telefones text[] not null check (cardinality(telefones) between 1 and 2),
  natureza char(4),
  porte char(2),
  inicio date,
  referencia char(7) not null,
  importacao uuid not null references public.cnpj_importacoes (id) on delete cascade,
  atualizado_em timestamptz not null default now()
);
create index cnpj_empresas_uf_cnae_idx on public.cnpj_empresas (uf, cnae_principal);
create index cnpj_empresas_secundarios_idx on public.cnpj_empresas using gin (cnaes_secundarios);
create index cnpj_empresas_importacao_idx on public.cnpj_empresas (importacao);

alter table public.cnaes enable row level security;
alter table public.cnpj_importacoes enable row level security;
alter table public.cnpj_empresas enable row level security;

create policy cnaes_operador on public.cnaes
  for select to authenticated using ((select public.is_operador()));
create policy cnpj_importacoes_operador on public.cnpj_importacoes
  for select to authenticated using ((select public.is_operador()));
-- cnpj_empresas: só o backend (tem telefones; o painel vê os leads que saem dela)

-- este projeto não dá permissão automática às tabelas novas (decisão de 20/12/2026)
grant select, insert, update on public.cnaes to service_role;
grant select, insert, update on public.cnpj_importacoes to service_role;
grant select, insert, update, delete on public.cnpj_empresas to service_role;
grant select on public.cnaes, public.cnpj_importacoes to authenticated;
revoke all on public.cnaes, public.cnpj_importacoes, public.cnpj_empresas from anon;
revoke insert, update, delete, truncate, trigger, references
  on public.cnaes, public.cnpj_importacoes from authenticated;
revoke all on public.cnpj_empresas from authenticated;

-- 5. Funções que o backend chama (a regra do filtro é a mesma de app/garimpo/filtro.py)
create function public.garimpo_cnpj_candidatas(
  p_produto public.produto_t, p_uf char(2), p_cnaes char(7)[], p_secundaria boolean,
  p_palavras text[], p_limite int)
returns table (
  cnpj char(14), razao_social text, nome_fantasia text, cnae_principal char(7), atividade text,
  outras_atividades text[], uf char(2), cidade text, endereco text, telefones text[], porte char(2),
  matriz boolean)
language sql stable security invoker set search_path = ''
as $$
  select e.cnpj, e.razao_social, e.nome_fantasia, e.cnae_principal,
         (select c.descricao from public.cnaes c where c.codigo = e.cnae_principal),
         array(select c.descricao from public.cnaes c
               where c.codigo = any (e.cnaes_secundarios)
               order by (c.codigo = any (p_cnaes)) desc, c.codigo limit 8),
         e.uf, e.cidade, e.endereco, e.telefones, e.porte, e.matriz
  from public.cnpj_empresas e
  where e.uf = p_uf
    and (e.cnae_principal = any (p_cnaes) or (p_secundaria and e.cnaes_secundarios && p_cnaes))
    and (cardinality(p_palavras) = 0
         or e.nome_busca like any (array(select '%' || w || '%' from unnest(p_palavras) w)))
    and not exists (select 1 from public.garimpo_vistos v
                    where v.fonte = 'cnpj' and v.id_externo = e.cnpj and v.produto = p_produto)
  order by (e.cnae_principal = any (p_cnaes)) desc, e.matriz desc, e.cnpj
  limit greatest(0, least(p_limite, 500));
$$;

create function public.garimpo_cnpj_restantes(
  p_produto public.produto_t, p_cnaes char(7)[], p_secundaria boolean, p_palavras text[])
returns table (uf char(2), total bigint)
language sql stable security invoker set search_path = ''
as $$
  select e.uf, count(*)
  from public.cnpj_empresas e
  where (e.cnae_principal = any (p_cnaes) or (p_secundaria and e.cnaes_secundarios && p_cnaes))
    and (cardinality(p_palavras) = 0
         or e.nome_busca like any (array(select '%' || w || '%' from unnest(p_palavras) w)))
    and not exists (select 1 from public.garimpo_vistos v
                    where v.fonte = 'cnpj' and v.id_externo = e.cnpj and v.produto = p_produto)
  group by e.uf;
$$;

create function public.garimpo_cnpj_apagar_antigas(p_importacao uuid)
returns int
language sql volatile security invoker set search_path = ''
as $$
  with apagadas as (
    delete from public.cnpj_empresas where importacao <> p_importacao returning 1
  )
  select count(*)::int from apagadas;
$$;

revoke all on function public.garimpo_cnpj_candidatas(public.produto_t, char, char[], boolean, text[], int)
  from public, anon, authenticated;
revoke all on function public.garimpo_cnpj_restantes(public.produto_t, char[], boolean, text[])
  from public, anon, authenticated;
revoke all on function public.garimpo_cnpj_apagar_antigas(uuid) from public, anon, authenticated;
grant execute on function public.garimpo_cnpj_candidatas(public.produto_t, char, char[], boolean, text[], int)
  to service_role;
grant execute on function public.garimpo_cnpj_restantes(public.produto_t, char[], boolean, text[])
  to service_role;
grant execute on function public.garimpo_cnpj_apagar_antigas(uuid) to service_role;
