-- Dados para o teste da Fase 1 (rodar depois da migration, no SQL Editor do Supabase).
--
-- ANTES DE RODAR, troque os 3 marcadores. Se o número ficar como está, o banco recusa o script
-- inteiro (foi o erro leads_telefone_check). Se o nome de uma instância ficar errado, o script roda,
-- mas a IA não responde nesse número.
--   +55DDDNUMERO     -> número de teste do Marcos, só dígitos depois do +. Ex.: +5512999998888
--   INSTANCIA_ATLAS  -> nome da instância da Evolution do número do Programa Atlas
--   INSTANCIA_AXOS   -> nome da instância da Evolution do número do Axos Relatórios
--
-- Um número (e uma instância) por produto, conforme a especificação de 19/12/2026.
-- As campanhas nascem desligadas (ativa = false). Ligue só a que for testar.
-- Limite inicial de 15 contatos por dia por número, para aquecer o chip.

insert into public.campanhas
  (nome, produto, nome_atendente, site_url, objetivo, roteiro, limite_diario, instancia_evolution, ativa)
values
(
  'Programa Atlas: marinas',
  'programa_atlas',
  'assistente do Marcos',
  'https://yachtsatlas.online',
  'agendar uma call de 15 minutos com o Marcos',
  $$Produto: Programa Atlas. É um cofre de conformidade digital para iates: cada barco tem um dossiê imutável de manutenção, vistorias e documentos, verificável por QR code.
Posicionamento: governança operacional e rastreabilidade do histórico das embarcações.
Público: marinas e clubes náuticos que recebem barcos acima de 45 pés.
Dores de entrada: o armador perde valor na revenda sem histórico confiável; a seguradora exige vistoria; a marina perde a memória dos barcos a cada troca de equipe.
Perguntas de qualificação, uma por vez:
1. A marina recebe barcos acima de 45 pés?
2. Quantos, aproximadamente?
3. Quem decide sobre ferramentas como essa (gerente, dono)?
4. Como guardam o histórico de manutenção hoje?
Fora do perfil: marina só com barcos pequenos ou sem vagas para barcos grandes.
Preço e condições: não fale valores. Diga que o Marcos explica as condições do programa na conversa de 15 minutos.$$,
  15,
  'INSTANCIA_ATLAS',
  false
),
(
  'Axos Relatórios: inspetores',
  'axos_relatorios',
  'assistente do Marcos',
  'https://axosrelatorios.com',
  'levar ao teste do app ou a uma demonstração de 15 minutos com o Marcos',
  $$Produto: Axos Relatórios. App de laudos técnicos com 16 métodos de inspeção, que funciona sem internet (offline-first).
Recursos que você pode citar: croqui técnico, revisão de nível 2 e nível 3, geração do Data Book, QR Code no laudo e portal do contratante em modo somente leitura.
Público: empresas e inspetores de ensaios não destrutivos e outras inspeções técnicas.
Dores de entrada: laudo feito no Word ou no papel, retrabalho, foto perdida, cliente desconfiando de laudo sem verificação.
Perguntas de qualificação, uma por vez:
1. Que tipo de inspeção você faz?
2. Quantos laudos por mês, mais ou menos?
3. Trabalha sozinho ou com equipe?
4. Que ferramenta usa hoje para montar os laudos?
Fora do perfil: quem não faz inspeção nem laudo técnico.
Preço e condições: não fale valores. Diga que o Marcos explica na demonstração.$$,
  15,
  'INSTANCIA_AXOS',
  false
);

-- Lead de teste: o número do Marcos, na campanha do Programa Atlas.
insert into public.leads (campanha_id, nome, telefone, empresa, cidade, uf, status, origem)
select id, 'Marcos (teste)', '+55DDDNUMERO', 'Marina Teste', 'Ilhabela', 'SP', 'na_fila', 'teste'
from public.campanhas where produto = 'programa_atlas' limit 1;
