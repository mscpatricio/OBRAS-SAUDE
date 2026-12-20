-- TUÍ — modelo de dados núcleo (Seção 11). Postgres/Supabase com RLS.
-- Princípios: minimização (sem áudio/vídeo bruto aqui), toda decisão guarda
-- a versão das regras e os dados que a motivaram, acesso só da própria família.

create extension if not exists pgcrypto;

create table familia (
  id uuid primary key default gen_random_uuid(),
  municipio_ibge text,
  criado_em timestamptz not null default now()
);

create table membro_familia (
  familia_id uuid not null references familia(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  primary key (familia_id, user_id)
);

create or replace function eh_da_familia(f uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from membro_familia m where m.familia_id = f and m.user_id = auth.uid());
$$;

create table crianca (
  id uuid primary key default gen_random_uuid(),
  familia_id uuid not null references familia(id) on delete cascade,
  apelido text not null,
  nascimento_mes date not null,             -- só mês e ano (dia 1)
  falar text not null default 'geral',      -- camada de variação regional
  linguas_da_casa text[] not null default '{português}',
  criado_em timestamptz not null default now()
);

create table cuidador (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  nome text not null,
  relacao text not null
);

create type tipo_consentimento as enum ('uso_do_servico', 'camera_na_consulta', 'guardar_trechos_de_video', 'corpus_de_pesquisa');

create table consentimento (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  cuidador_id uuid not null references cuidador(id),
  tipo tipo_consentimento not null,
  concedido boolean not null,
  texto_lido text not null,
  resposta_transcrita text not null,
  em timestamptz not null default now(),
  revogado_em timestamptz
);

create table anamnese (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  respostas jsonb not null,
  em timestamptz not null default now()
);

create table avaliacao (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  inicio timestamptz not null default now(),
  fim timestamptz
);

create table medida (
  id uuid primary key default gen_random_uuid(),
  avaliacao_id uuid references avaliacao(id) on delete cascade,
  crianca_id uuid not null references crianca(id) on delete cascade,
  dominio text not null,
  valor jsonb not null,
  confianca numeric(3,2) not null check (confianca between 0 and 1),
  contexto text,
  em timestamptz not null default now()
);

create table perfil_comunicacao (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  resumo_familia text not null,
  em timestamptz not null default now()
);

create table hipotese (
  id uuid primary key default gen_random_uuid(),
  perfil_id uuid not null references perfil_comunicacao(id) on delete cascade,
  texto text not null,
  certeza numeric(3,2) not null,
  regra_origem text not null,
  regras_versao text not null
);

create table mapa_fonologico (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  mapa jsonb not null,
  regras_versao text not null,
  em timestamptz not null default now()
);

create table amostra_linguagem (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  enunciados jsonb not null,
  eme_p numeric(4,2),
  em timestamptz not null default now()
);

create table plano (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  abordagem text not null,
  explicacao jsonb not null,
  regras_versao text not null,
  em timestamptz not null default now()
);

create table alvo (
  id uuid primary key default gen_random_uuid(),
  plano_id uuid not null references plano(id) on delete cascade,
  codigo text not null,
  descricao text not null,
  motivo text not null,
  regra text not null,
  criterio text not null
);

create table sessao (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  data date not null,
  inicio timestamptz not null default now(),
  fim timestamptz,
  minutos_ativos int not null default 0,
  dia_de_medir boolean not null default false,
  estado text not null check (estado in ('aberta', 'encerrada', 'interrompida')),
  resumo text,
  semaforo_do_dia jsonb
);
-- uma consulta concluída por dia
create unique index sessao_uma_por_dia on sessao (crianca_id, data) where estado = 'encerrada';

create table tentativa (
  id uuid primary key default gen_random_uuid(),
  sessao_id uuid not null references sessao(id) on delete cascade,
  alvo_codigo text not null,
  estimulo text not null,
  degrau text not null,
  pista text not null,
  ouvido jsonb,
  visao jsonb,
  julgamento text not null check (julgamento in ('certo', 'aproximado', 'diferente', 'nao_julgado')),
  em timestamptz not null default now()
);

-- Áudio cifrado, retenção curta (apagado por rotina), só com finalidade declarada.
create table clip_audio (
  id uuid primary key default gen_random_uuid(),
  tentativa_id uuid references tentativa(id) on delete cascade,
  caminho_storage text not null,
  apagar_em timestamptz not null default now() + interval '30 days',
  finalidade text not null check (finalidade in ('reamostragem', 'corpus_de_pesquisa'))
);

create table interacao_ponto (
  id uuid primary key default gen_random_uuid(),
  sessao_id uuid not null references sessao(id) on delete cascade,
  indice jsonb not null,
  dicas_dadas jsonb not null default '[]'
);

create table atividade (
  id text primary key,                      -- código da ficha do Receituário
  titulo text not null,
  ficha jsonb not null,
  evidencia text not null,
  aprovada boolean not null default false,
  revisores text[] not null default '{}'
);

create table prescricao_casa (
  id uuid primary key default gen_random_uuid(),
  sessao_id uuid not null references sessao(id) on delete cascade,
  crianca_id uuid not null references crianca(id) on delete cascade,
  atividade_id text not null references atividade(id),
  instrucao text not null,
  data date not null
);

create table execucao_casa (
  id uuid primary key default gen_random_uuid(),
  prescricao_id uuid not null references prescricao_casa(id) on delete cascade,
  feita boolean not null,
  comentario text,
  em timestamptz not null default now()
);

create table reavaliacao (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  ciclo int not null,
  sondas jsonb not null,
  em timestamptz not null default now()
);

create table decisao (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  tipo text not null check (tipo in ('avancar', 'manter', 'mudar_estrategia', 'encerrar_com_manutencao', 'encaminhar')),
  justificativa jsonb not null,
  dados jsonb not null,
  regras_versao text not null,
  em timestamptz not null default now()
);

create table alerta (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  codigo text not null,
  cor text not null check (cor in ('amarelo', 'vermelho')),
  urgencia text not null,
  fonte text not null,
  evidencia text not null,
  restricoes text[] not null,
  regras_versao text not null,
  resolvido boolean not null default false,
  em timestamptz not null default now()
);

create table encaminhamento (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  motivos jsonb not null,
  carta_storage text,
  efetivado boolean,                        -- a família conta depois se conseguiu atendimento
  em timestamptz not null default now()
);

create table passaporte (
  id uuid primary key default gen_random_uuid(),
  crianca_id uuid not null references crianca(id) on delete cascade,
  pdf_storage text not null,
  em timestamptz not null default now()
);

create table auditoria (
  id bigint generated always as identity primary key,
  crianca_id uuid references crianca(id) on delete set null,
  sessao_id uuid references sessao(id) on delete set null,
  tipo text not null,
  detalhe jsonb,
  em timestamptz not null default now()
);

-- RLS: tudo fechado por padrão; a família lê e grava só o que é dela.
do $$
declare t text;
begin
  foreach t in array array['familia','membro_familia','crianca','cuidador','consentimento','anamnese','avaliacao','medida',
    'perfil_comunicacao','hipotese','mapa_fonologico','amostra_linguagem','plano','alvo','sessao','tentativa','clip_audio',
    'interacao_ponto','atividade','prescricao_casa','execucao_casa','reavaliacao','decisao','alerta','encaminhamento','passaporte','auditoria']
  loop
    execute format('alter table %I enable row level security', t);
  end loop;
end $$;

create policy familia_propria on familia for select using (eh_da_familia(id));
create policy membro_proprio on membro_familia for select using (user_id = auth.uid());
create policy crianca_da_familia on crianca for all using (eh_da_familia(familia_id)) with check (eh_da_familia(familia_id));

-- tabelas ligadas diretamente à criança
do $$
declare t text;
begin
  foreach t in array array['cuidador','consentimento','anamnese','avaliacao','medida','perfil_comunicacao','mapa_fonologico',
    'amostra_linguagem','plano','sessao','prescricao_casa','reavaliacao','decisao','alerta','encaminhamento','passaporte']
  loop
    execute format(
      'create policy %I on %I for select using (exists (select 1 from crianca c where c.id = crianca_id and eh_da_familia(c.familia_id)))',
      t || '_leitura_familia', t);
  end loop;
end $$;

-- Escrita clínica (plano, decisão, alerta, tentativa…) é só do servidor (service role), nunca do aparelho.
-- O Receituário é público para leitura (só fichas aprovadas).
create policy atividade_aprovada on atividade for select using (aprovada);
