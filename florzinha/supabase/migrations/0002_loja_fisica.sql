-- =====================================================================
-- Florzinha · loja física
-- Caixa (abertura, sangria, suprimento, fechamento com conferência),
-- códigos de barras internos e dados do comprovante impresso.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Comprovante
-- ---------------------------------------------------------------------
alter table public.store_settings
  add column cnpj         text not null default '',
  add column receipt_note text not null default 'Obrigada pela preferência!';
grant update (cnpj, receipt_note) on public.store_settings to authenticated;

-- ---------------------------------------------------------------------
-- Código de barras interno (EAN-13 com prefixo 200, faixa de uso interno)
-- ---------------------------------------------------------------------
create sequence private.internal_barcode_seq;

create function private.ean13_check(p12 text) returns integer
language sql immutable set search_path = ''
as $$
  select (10 - (sum(substr(p12, i, 1)::integer * case when i % 2 = 0 then 3 else 1 end) % 10)) % 10
    from generate_series(1, 12) i
$$;

create function public.next_internal_barcode() returns text
language plpgsql security definer set search_path = ''
as $$
declare
  v_base text;
  v_code text;
begin
  if not private.is_staff() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  loop
    v_base := '200' || lpad(nextval('private.internal_barcode_seq')::text, 9, '0');
    v_code := v_base || private.ean13_check(v_base)::text;
    exit when not exists (select 1 from public.products where barcode = v_code);
  end loop;
  return v_code;
end $$;

-- ---------------------------------------------------------------------
-- Caixa
-- ---------------------------------------------------------------------
create table public.cash_sessions (
  id              uuid primary key default gen_random_uuid(),
  number          bigint generated always as identity unique,
  status          text not null default 'aberto' check (status in ('aberto', 'fechado')),
  opened_at       timestamptz not null default now(),
  opened_by       uuid references auth.users (id) on delete set null,
  opened_by_name  text not null default '',
  opening_amount  numeric(12,2) not null default 0 check (opening_amount >= 0),
  opening_note    text not null default '',
  closed_at       timestamptz,
  closed_by_name  text,
  expected_amount numeric(12,2),
  counted_amount  numeric(12,2),
  closing_note    text not null default ''
);
-- um caixa aberto por vez
create unique index cash_sessions_one_open on public.cash_sessions (status) where status = 'aberto';
create index cash_sessions_opened_idx on public.cash_sessions (opened_at desc);

create table public.cash_movements (
  id          uuid primary key default gen_random_uuid(),
  session_id  uuid not null references public.cash_sessions (id) on delete cascade,
  kind        text not null check (kind in ('sangria', 'suprimento')),
  amount      numeric(12,2) not null check (amount > 0),
  note        text not null default '',
  created_by  uuid references auth.users (id) on delete set null,
  author_name text not null default '',
  created_at  timestamptz not null default now()
);
create index cash_movements_session_idx on public.cash_movements (session_id, created_at);

alter table public.sales add column cash_session_id uuid references public.cash_sessions (id) on delete set null;
create index sales_cash_session_idx on public.sales (cash_session_id);

-- toda venda feita com o caixa aberto entra nele
create function private.sale_link_cash() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  if new.cash_session_id is null then
    select id into new.cash_session_id from public.cash_sessions where status = 'aberto';
  end if;
  return new;
end $$;
create trigger sales_link_cash before insert on public.sales
  for each row execute function private.sale_link_cash();

revoke all on public.cash_sessions, public.cash_movements from anon, authenticated;
grant select on public.cash_sessions, public.cash_movements to authenticated;
alter table public.cash_sessions  enable row level security;
alter table public.cash_movements enable row level security;
create policy cash_sessions_read  on public.cash_sessions  for select to authenticated using ((select private.is_staff()));
create policy cash_movements_read on public.cash_movements for select to authenticated using ((select private.is_staff()));

-- dinheiro que deveria estar na gaveta
create function private.cash_expected(p_session uuid) returns numeric
language sql stable security definer set search_path = ''
as $$
  select s.opening_amount
       + coalesce((select sum(total) from public.sales
                    where cash_session_id = s.id and status = 'concluida' and payment_method = 'dinheiro'), 0)
       + coalesce((select sum(amount) from public.cash_movements where session_id = s.id and kind = 'suprimento'), 0)
       - coalesce((select sum(amount) from public.cash_movements where session_id = s.id and kind = 'sangria'), 0)
    from public.cash_sessions s where s.id = p_session
$$;

create function public.cash_summary(p_session uuid default null) returns jsonb
language plpgsql stable security definer set search_path = ''
as $$
declare
  v_s public.cash_sessions;
begin
  if not private.is_staff() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if p_session is null then
    select * into v_s from public.cash_sessions where status = 'aberto';
  else
    select * into v_s from public.cash_sessions where id = p_session;
  end if;
  if not found then
    return null;
  end if;
  return jsonb_build_object(
    'session', to_jsonb(v_s),
    'expected', private.cash_expected(v_s.id),
    'payments', coalesce((select jsonb_agg(jsonb_build_object('method', payment_method, 'count', n, 'total', t) order by t desc)
                            from (select payment_method, count(*) n, sum(total) t from public.sales
                                   where cash_session_id = v_s.id and status = 'concluida' group by 1) x), '[]'::jsonb),
    'sales_count', (select count(*) from public.sales where cash_session_id = v_s.id and status = 'concluida'),
    'sales_total', coalesce((select sum(total) from public.sales where cash_session_id = v_s.id and status = 'concluida'), 0),
    'discounts', coalesce((select sum(discount) from public.sales where cash_session_id = v_s.id and status = 'concluida'), 0),
    'canceled_count', (select count(*) from public.sales where cash_session_id = v_s.id and status = 'cancelada'),
    'movements', coalesce((select jsonb_agg(to_jsonb(m) order by m.created_at) from public.cash_movements m where m.session_id = v_s.id), '[]'::jsonb)
  );
end $$;

create function public.cash_open(p_amount numeric, p_note text default '') returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff public.staff;
  v_id    uuid;
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if p_amount is null or p_amount < 0 then
    raise exception 'Informe o valor inicial do caixa.';
  end if;
  if exists (select 1 from public.cash_sessions where status = 'aberto') then
    raise exception 'Já existe um caixa aberto.';
  end if;
  insert into public.cash_sessions (opened_by, opened_by_name, opening_amount, opening_note)
    values (v_staff.user_id, v_staff.name, round(p_amount, 2), left(coalesce(p_note, ''), 200))
    returning id into v_id;
  return jsonb_build_object('ok', true, 'id', v_id);
exception when unique_violation then
  raise exception 'Já existe um caixa aberto.';
end $$;

create function public.cash_move(p_kind text, p_amount numeric, p_note text default '') returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff public.staff;
  v_s     public.cash_sessions;
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if p_kind not in ('sangria', 'suprimento') then
    raise exception 'Tipo inválido.';
  end if;
  if p_amount is null or p_amount <= 0 then
    raise exception 'Informe o valor.';
  end if;
  select * into v_s from public.cash_sessions where status = 'aberto' for update;
  if not found then
    raise exception 'O caixa está fechado.';
  end if;
  if p_kind = 'sangria' and round(p_amount, 2) > private.cash_expected(v_s.id) then
    raise exception 'A retirada é maior que o dinheiro esperado na gaveta (R$ %).', replace(to_char(private.cash_expected(v_s.id), 'FM9999990.00'), '.', ',');
  end if;
  insert into public.cash_movements (session_id, kind, amount, note, created_by, author_name)
    values (v_s.id, p_kind, round(p_amount, 2), left(coalesce(p_note, ''), 200), v_staff.user_id, v_staff.name);
  return jsonb_build_object('ok', true, 'expected', private.cash_expected(v_s.id));
end $$;

create function public.cash_close(p_counted numeric, p_note text default '') returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff    public.staff;
  v_s        public.cash_sessions;
  v_expected numeric(12,2);
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if p_counted is null or p_counted < 0 then
    raise exception 'Informe o dinheiro contado na gaveta.';
  end if;
  select * into v_s from public.cash_sessions where status = 'aberto' for update;
  if not found then
    raise exception 'O caixa já está fechado.';
  end if;
  v_expected := private.cash_expected(v_s.id);
  update public.cash_sessions
     set status = 'fechado', closed_at = now(), closed_by_name = v_staff.name,
         expected_amount = v_expected, counted_amount = round(p_counted, 2), closing_note = left(coalesce(p_note, ''), 200)
   where id = v_s.id;
  return jsonb_build_object('ok', true, 'id', v_s.id, 'expected', v_expected, 'counted', round(p_counted, 2),
                            'difference', round(p_counted, 2) - v_expected);
end $$;

revoke all on function public.next_internal_barcode(), public.cash_summary(uuid), public.cash_open(numeric, text),
  public.cash_move(text, numeric, text), public.cash_close(numeric, text) from public, anon;
grant execute on function public.next_internal_barcode(), public.cash_summary(uuid), public.cash_open(numeric, text),
  public.cash_move(text, numeric, text), public.cash_close(numeric, text) to authenticated;
revoke all on function private.ean13_check(text), private.cash_expected(uuid), private.sale_link_cash() from public;
