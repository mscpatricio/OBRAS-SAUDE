-- Retaguarda humana do município: sinais vermelhos de famílias que aceitaram
-- o aviso à rede vão para uma fila que um profissional de saúde trata.
-- Ver docs/conformidade/ripd.md (novos dados: cidade e telefone; novo destinatário).

alter type tipo_consentimento add value if not exists 'aviso_a_rede';

alter table crianca add column if not exists municipio text check (char_length(municipio) <= 80);
alter table cuidador add column if not exists telefone text check (telefone ~ '^[1-9][0-9]{9,10}$');

create type estado_retaguarda as enum ('aguardando', 'em_contato', 'concluido');
create type acao_retaguarda as enum ('contato_feito', 'sem_contato', 'concluido');

-- presente só para alertas que foram à retaguarda
alter table alerta add column if not exists retaguarda estado_retaguarda;
-- texto fixo que a família ouviu, para o profissional não repetir nem contradizer
alter table alerta add column if not exists fala text;

create table retaguarda_acao (
  id uuid primary key default gen_random_uuid(),
  alerta_id uuid not null references alerta(id) on delete cascade,
  em timestamptz not null default now(),
  acao acao_retaguarda not null,
  profissional text not null check (char_length(profissional) between 2 and 80),
  nota text check (char_length(nota) <= 500)
);
create index on retaguarda_acao (alerta_id, em);

-- Profissionais da retaguarda: contas do município, separadas das famílias e do painel.
create table profissional_retaguarda (
  user_id uuid primary key references auth.users(id) on delete cascade,
  nome text not null,
  ativo boolean not null default true
);

create or replace function eh_da_retaguarda() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from profissional_retaguarda where user_id = auth.uid() and ativo);
$$;

alter table retaguarda_acao enable row level security;
alter table profissional_retaguarda enable row level security;

-- a família vê o registro de contato do próprio jovem (direito de acesso)
create policy retaguarda_acao_da_familia on retaguarda_acao for select using (
  exists (select 1 from alerta a join crianca c on c.id = a.crianca_id where a.id = alerta_id and eh_da_familia(c.familia_id))
);
-- o profissional vê e registra ações só de alertas que estão na retaguarda
create policy retaguarda_acao_profissional_ler on retaguarda_acao for select using (eh_da_retaguarda());
create policy retaguarda_acao_profissional_gravar on retaguarda_acao for insert with check (
  eh_da_retaguarda() and exists (select 1 from alerta a where a.id = alerta_id and a.retaguarda is not null)
);
create policy profissional_proprio on profissional_retaguarda for select using (user_id = auth.uid());

-- Fila da retaguarda: o mínimo para ligar. Cada leitura deve ser auditada pela API que a chama.
create or replace view fila_retaguarda with (security_invoker = false) as
select a.id as alerta_id, a.codigo, a.em, a.retaguarda as estado, a.fala as orientacao_dada, a.evidencia,
       c.apelido, c.nascimento, c.municipio,
       (select jsonb_agg(jsonb_build_object('nome', u.nome, 'relacao', u.relacao, 'telefone', u.telefone)) from cuidador u where u.crianca_id = c.id) as adultos
  from alerta a join crianca c on c.id = a.crianca_id
 where a.retaguarda is not null and eh_da_retaguarda();
revoke all on fila_retaguarda from anon;
