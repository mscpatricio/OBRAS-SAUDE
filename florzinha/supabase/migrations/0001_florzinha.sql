-- =====================================================================
-- Florzinha · controle de vendas, estoque e vitrine
-- Banco: Supabase (Postgres). Toda escrita sensível (vendas e estoque)
-- passa por funções; o navegador nunca altera o saldo diretamente.
-- =====================================================================

create schema if not exists private;
grant usage on schema private to authenticated;

-- ---------------------------------------------------------------------
-- Equipe e primeiro acesso
-- ---------------------------------------------------------------------
create table public.staff (
  user_id    uuid primary key references auth.users (id) on delete cascade,
  email      text not null,
  name       text not null default '',
  role       text not null default 'equipe' check (role in ('dono', 'equipe')),
  created_at timestamptz not null default now()
);

create table public.staff_invites (
  email      text primary key check (email = lower(email)),
  role       text not null default 'equipe' check (role in ('dono', 'equipe')),
  created_at timestamptz not null default now()
);

-- Código de instalação (guardado só como hash); usado uma única vez
-- para a primeira pessoa virar dona da loja.
create table private.setup (
  id         boolean primary key default true check (id),
  code_hash  text not null,
  claimed_at timestamptz
);

create function private.is_staff() returns boolean
language sql stable security definer set search_path = ''
as $$ select exists (select 1 from public.staff where user_id = (select auth.uid())) $$;

create function private.is_owner() returns boolean
language sql stable security definer set search_path = ''
as $$ select exists (select 1 from public.staff where user_id = (select auth.uid()) and role = 'dono') $$;

revoke all on function private.is_staff(), private.is_owner() from public;
grant execute on function private.is_staff(), private.is_owner() to authenticated;

-- ---------------------------------------------------------------------
-- Cadastro
-- ---------------------------------------------------------------------
create table public.store_settings (
  id             boolean primary key default true check (id),
  name           text not null default 'Florzinha',
  tagline        text not null default 'Maquiagem & beleza',
  whatsapp       text not null default '',
  instagram      text not null default '',
  address        text not null default '',
  hours          text not null default '',
  announcement   text not null default '',
  show_prices    boolean not null default true,
  show_sold_out  boolean not null default false,
  updated_at     timestamptz not null default now()
);
insert into public.store_settings (id) values (true);

create table public.categories (
  id         uuid primary key default gen_random_uuid(),
  name       text not null unique,
  sort       integer not null default 0,
  created_at timestamptz not null default now()
);

create table public.products (
  id              uuid primary key default gen_random_uuid(),
  barcode         text unique check (barcode is null or barcode <> ''),
  name            text not null check (btrim(name) <> ''),
  brand           text not null default '',
  shade           text not null default '',
  description     text not null default '',
  category_id     uuid references public.categories (id) on delete set null,
  cost_price      numeric(12,2) not null default 0 check (cost_price >= 0),
  sale_price      numeric(12,2) not null default 0 check (sale_price >= 0),
  promo_price     numeric(12,2) check (promo_price is null or promo_price >= 0),
  stock_qty       integer not null default 0,
  min_stock       integer not null default 1 check (min_stock >= 0),
  image_url       text,
  show_in_catalog boolean not null default true,
  featured        boolean not null default false,
  active          boolean not null default true,
  -- o que a vitrine pode saber do estoque, sem revelar a quantidade exata
  availability    text generated always as (
                    case when stock_qty <= 0 then 'esgotado'
                         when stock_qty <= 2 then 'ultimas'
                         else 'disponivel' end) stored,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index products_category_idx on public.products (category_id);

create function private.touch_updated_at() returns trigger
language plpgsql set search_path = ''
as $$ begin new.updated_at := now(); return new; end $$;

create trigger products_touch before update on public.products
  for each row execute function private.touch_updated_at();
create trigger settings_touch before update on public.store_settings
  for each row execute function private.touch_updated_at();

-- ---------------------------------------------------------------------
-- Vendas e movimentações
-- ---------------------------------------------------------------------
create table public.sales (
  id              uuid primary key default gen_random_uuid(),
  number          bigint generated always as identity unique,
  created_at      timestamptz not null default now(),
  created_by      uuid references auth.users (id) on delete set null,
  seller_name     text not null default '',
  customer_name   text not null default '',
  customer_phone  text not null default '',
  payment_method  text not null check (payment_method in ('dinheiro', 'pix', 'debito', 'credito', 'outro')),
  subtotal        numeric(12,2) not null default 0,
  discount        numeric(12,2) not null default 0,
  total           numeric(12,2) not null default 0,
  cost_total      numeric(12,2) not null default 0,
  amount_received numeric(12,2),
  change_due      numeric(12,2),
  note            text not null default '',
  status          text not null default 'concluida' check (status in ('concluida', 'cancelada')),
  canceled_at     timestamptz,
  canceled_by     text,
  cancel_reason   text
);
create index sales_created_idx on public.sales (created_at desc);

create table public.sale_items (
  id           uuid primary key default gen_random_uuid(),
  sale_id      uuid not null references public.sales (id) on delete cascade,
  product_id   uuid references public.products (id) on delete set null,
  product_name text not null,
  barcode      text,
  qty          integer not null check (qty > 0),
  unit_price   numeric(12,2) not null check (unit_price >= 0),
  unit_cost    numeric(12,2) not null default 0,
  total        numeric(12,2) not null
);
create index sale_items_sale_idx on public.sale_items (sale_id);
create index sale_items_product_idx on public.sale_items (product_id);

create table public.stock_movements (
  id          uuid primary key default gen_random_uuid(),
  product_id  uuid not null references public.products (id) on delete cascade,
  kind        text not null check (kind in ('entrada', 'saida', 'ajuste', 'venda', 'cancelamento')),
  qty_delta   integer not null check (qty_delta <> 0),
  stock_after integer not null,
  unit_cost   numeric(12,2),
  reason      text not null default '',
  note        text not null default '',
  sale_id     uuid references public.sales (id) on delete set null,
  created_by  uuid references auth.users (id) on delete set null,
  author_name text not null default '',
  created_at  timestamptz not null default now()
);
create index stock_movements_product_idx on public.stock_movements (product_id, created_at desc);
create index stock_movements_created_idx on public.stock_movements (created_at desc);
create index stock_movements_sale_idx on public.stock_movements (sale_id);

-- ---------------------------------------------------------------------
-- Permissões: o visitante (anon) só lê a vitrine; a equipe lê tudo;
-- saldo, vendas e movimentações só mudam pelas funções abaixo.
-- ---------------------------------------------------------------------
revoke all on public.staff, public.staff_invites, public.store_settings, public.categories,
  public.products, public.sales, public.sale_items, public.stock_movements from anon, authenticated;

grant select on public.store_settings, public.categories to anon, authenticated;
grant select (id, name, brand, shade, description, category_id, sale_price, promo_price,
              image_url, featured, availability, created_at)
  on public.products to anon;

grant select on public.staff, public.staff_invites, public.products, public.sales,
  public.sale_items, public.stock_movements to authenticated;
grant insert, delete on public.staff_invites to authenticated;
grant update (name, role), delete on public.staff to authenticated;
grant update (name, tagline, whatsapp, instagram, address, hours, announcement, show_prices, show_sold_out)
  on public.store_settings to authenticated;
grant insert, update, delete on public.categories to authenticated;
grant insert (barcode, name, brand, shade, description, category_id, cost_price, sale_price, promo_price,
              min_stock, image_url, show_in_catalog, featured, active)
  on public.products to authenticated;
grant update (barcode, name, brand, shade, description, category_id, cost_price, sale_price, promo_price,
              min_stock, image_url, show_in_catalog, featured, active)
  on public.products to authenticated;

alter table public.staff           enable row level security;
alter table public.staff_invites   enable row level security;
alter table public.store_settings  enable row level security;
alter table public.categories      enable row level security;
alter table public.products        enable row level security;
alter table public.sales           enable row level security;
alter table public.sale_items      enable row level security;
alter table public.stock_movements enable row level security;

create policy staff_read   on public.staff for select to authenticated using ((select private.is_staff()));
create policy staff_update on public.staff for update to authenticated
  using ((select private.is_owner())) with check ((select private.is_owner()));
create policy staff_delete on public.staff for delete to authenticated
  using ((select private.is_owner()) and user_id <> (select auth.uid()));

create policy invites_read   on public.staff_invites for select to authenticated using ((select private.is_owner()));
create policy invites_insert on public.staff_invites for insert to authenticated with check ((select private.is_owner()));
create policy invites_delete on public.staff_invites for delete to authenticated using ((select private.is_owner()));

create policy settings_read   on public.store_settings for select to anon, authenticated using (true);
create policy settings_update on public.store_settings for update to authenticated
  using ((select private.is_owner())) with check ((select private.is_owner()));

create policy categories_read   on public.categories for select to anon, authenticated using (true);
create policy categories_insert on public.categories for insert to authenticated with check ((select private.is_staff()));
create policy categories_update on public.categories for update to authenticated
  using ((select private.is_staff())) with check ((select private.is_staff()));
create policy categories_delete on public.categories for delete to authenticated using ((select private.is_staff()));

create policy products_catalog on public.products for select to anon using (active and show_in_catalog);
create policy products_read    on public.products for select to authenticated using ((select private.is_staff()));
create policy products_insert  on public.products for insert to authenticated with check ((select private.is_staff()));
create policy products_update  on public.products for update to authenticated
  using ((select private.is_staff())) with check ((select private.is_staff()));

create policy sales_read      on public.sales           for select to authenticated using ((select private.is_staff()));
create policy sale_items_read on public.sale_items      for select to authenticated using ((select private.is_staff()));
create policy movements_read  on public.stock_movements for select to authenticated using ((select private.is_staff()));

-- ---------------------------------------------------------------------
-- Funções de acesso
-- ---------------------------------------------------------------------

-- Chamada logo após o login: diz se a pessoa é da equipe, aceita convite
-- pendente e avisa quando a loja ainda não tem dona (primeiro acesso).
create function public.enter_app() returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_uid   uuid := auth.uid();
  v_email text;
  v_ok    boolean;
  v_staff public.staff;
  v_inv   public.staff_invites;
begin
  if v_uid is null then
    return jsonb_build_object('status', 'anonimo');
  end if;
  select * into v_staff from public.staff where user_id = v_uid;
  if found then
    return jsonb_build_object('status', 'equipe', 'role', v_staff.role, 'name', v_staff.name, 'email', v_staff.email);
  end if;
  select lower(u.email), u.email_confirmed_at is not null into v_email, v_ok from auth.users u where u.id = v_uid;
  if not exists (select 1 from public.staff where role = 'dono') then
    return jsonb_build_object('status', 'instalar', 'email', v_email);
  end if;
  if v_ok then
    select * into v_inv from public.staff_invites where email = v_email;
    if found then
      insert into public.staff (user_id, email, name, role)
        values (v_uid, v_email, split_part(v_email, '@', 1), v_inv.role);
      delete from public.staff_invites where email = v_email;
      return jsonb_build_object('status', 'equipe', 'role', v_inv.role, 'name', split_part(v_email, '@', 1), 'email', v_email);
    end if;
  end if;
  return jsonb_build_object('status', 'sem_acesso', 'email', v_email);
end $$;

-- Primeiro acesso: quem informar o código de instalação vira dona da loja.
create function public.claim_store(p_code text, p_name text) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_uid   uuid := auth.uid();
  v_email text;
  v_setup private.setup;
begin
  if v_uid is null then
    raise exception 'Faça login primeiro.' using errcode = '42501';
  end if;
  perform pg_advisory_xact_lock(7106201);
  if exists (select 1 from public.staff where role = 'dono') then
    raise exception 'A loja já foi configurada. Peça um convite à dona da loja.';
  end if;
  select * into v_setup from private.setup where id;
  if not found or v_setup.code_hash <> encode(sha256(convert_to(upper(regexp_replace(coalesce(p_code, ''), '[^A-Za-z0-9]', '', 'g')), 'UTF8')), 'hex') then
    raise exception 'Código de instalação incorreto.';
  end if;
  select lower(email) into v_email from auth.users where id = v_uid;
  insert into public.staff (user_id, email, name, role)
    values (v_uid, v_email, coalesce(nullif(btrim(p_name), ''), split_part(v_email, '@', 1)), 'dono');
  update private.setup set claimed_at = now() where id;
  return jsonb_build_object('status', 'equipe', 'role', 'dono');
end $$;

create function public.set_my_name(p_name text) returns void
language sql security definer set search_path = ''
as $$ update public.staff set name = left(btrim(p_name), 60) where user_id = (select auth.uid()) and btrim(p_name) <> '' $$;

-- ---------------------------------------------------------------------
-- Estoque: entrada, saída e ajuste (contagem)
-- ---------------------------------------------------------------------
create function public.stock_move(
  p_product_id uuid,
  p_kind       text,              -- 'entrada' | 'saida' | 'ajuste'
  p_qty        integer,           -- entrada/saída: quantidade; ajuste: quantidade contada
  p_unit_cost  numeric default null,
  p_reason     text default '',
  p_note       text default ''
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff public.staff;
  v_prod  public.products;
  v_delta integer;
  v_after integer;
  v_cost  numeric(12,2);
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if p_kind not in ('entrada', 'saida', 'ajuste') then
    raise exception 'Tipo de movimentação inválido.';
  end if;
  if p_qty is null or p_qty < 0 or (p_kind <> 'ajuste' and p_qty = 0) then
    raise exception 'Quantidade inválida.';
  end if;
  if p_unit_cost is not null and p_unit_cost < 0 then
    raise exception 'Custo inválido.';
  end if;

  select * into v_prod from public.products where id = p_product_id for update;
  if not found then
    raise exception 'Produto não encontrado.';
  end if;

  if p_kind = 'entrada' then
    v_delta := p_qty;
  elsif p_kind = 'saida' then
    if v_prod.stock_qty < p_qty then
      raise exception 'Estoque insuficiente: há % un. de "%".', v_prod.stock_qty, v_prod.name;
    end if;
    v_delta := -p_qty;
  else
    v_delta := p_qty - v_prod.stock_qty;
    if v_delta = 0 then
      return jsonb_build_object('ok', true, 'stock_after', v_prod.stock_qty, 'changed', false);
    end if;
  end if;

  v_after := v_prod.stock_qty + v_delta;
  v_cost  := v_prod.cost_price;
  -- na entrada com custo informado, o custo do produto vira a média ponderada
  if p_kind = 'entrada' and p_unit_cost is not null then
    if v_prod.stock_qty > 0 then
      v_cost := round((v_prod.stock_qty * v_prod.cost_price + p_qty * p_unit_cost) / (v_prod.stock_qty + p_qty), 2);
    else
      v_cost := p_unit_cost;
    end if;
  end if;

  update public.products set stock_qty = v_after, cost_price = v_cost where id = v_prod.id;
  insert into public.stock_movements (product_id, kind, qty_delta, stock_after, unit_cost, reason, note, created_by, author_name)
    values (v_prod.id, p_kind, v_delta, v_after,
            case when p_kind = 'entrada' then coalesce(p_unit_cost, v_prod.cost_price) else v_prod.cost_price end,
            left(coalesce(p_reason, ''), 80), left(coalesce(p_note, ''), 300), v_staff.user_id, v_staff.name);
  return jsonb_build_object('ok', true, 'stock_after', v_after, 'changed', true, 'cost_price', v_cost);
end $$;

-- ---------------------------------------------------------------------
-- Venda: grava a venda, os itens e baixa o estoque numa única transação
-- ---------------------------------------------------------------------
create function public.create_sale(
  p_items           jsonb,        -- [{ "product_id": uuid, "qty": int, "unit_price": numeric }]
  p_payment_method  text,
  p_discount        numeric default 0,
  p_amount_received numeric default null,
  p_customer_name   text default '',
  p_customer_phone  text default '',
  p_note            text default '',
  p_allow_negative  boolean default false
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff    public.staff;
  v_prod     public.products;
  v_item     record;
  v_sale_id  uuid;
  v_number   bigint;
  v_subtotal numeric(12,2) := 0;
  v_cost     numeric(12,2) := 0;
  v_discount numeric(12,2) := round(coalesce(p_discount, 0), 2);
  v_total    numeric(12,2);
  v_after    integer;
  v_short    jsonb := '[]'::jsonb;
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if p_payment_method not in ('dinheiro', 'pix', 'debito', 'credito', 'outro') then
    raise exception 'Forma de pagamento inválida.';
  end if;
  if p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) = 0 then
    raise exception 'A venda está sem itens.';
  end if;

  -- 1ª passada: trava os produtos (sempre na mesma ordem) e confere o estoque
  for v_item in
    select (e ->> 'product_id')::uuid as product_id,
           sum((e ->> 'qty')::integer)::integer as qty,
           max((e ->> 'unit_price')::numeric) as unit_price
      from jsonb_array_elements(p_items) e
     group by 1 order by 1
  loop
    if v_item.qty is null or v_item.qty <= 0 or v_item.unit_price is null or v_item.unit_price < 0 then
      raise exception 'Item inválido na venda.';
    end if;
    select * into v_prod from public.products where id = v_item.product_id for update;
    if not found then
      raise exception 'Produto não encontrado.';
    end if;
    if v_prod.stock_qty < v_item.qty then
      v_short := v_short || jsonb_build_object('product_id', v_prod.id, 'name', v_prod.name,
                                               'stock', v_prod.stock_qty, 'wanted', v_item.qty);
    end if;
    v_subtotal := v_subtotal + round(v_item.unit_price * v_item.qty, 2);
  end loop;

  if jsonb_array_length(v_short) > 0 and not coalesce(p_allow_negative, false) then
    return jsonb_build_object('ok', false, 'error', 'estoque_insuficiente', 'items', v_short);
  end if;
  if v_discount < 0 or v_discount > v_subtotal then
    raise exception 'Desconto inválido.';
  end if;
  v_total := v_subtotal - v_discount;

  insert into public.sales (created_by, seller_name, customer_name, customer_phone, payment_method,
                            subtotal, discount, total, amount_received, change_due, note)
    values (v_staff.user_id, v_staff.name, left(coalesce(p_customer_name, ''), 80), left(coalesce(p_customer_phone, ''), 30),
            p_payment_method, v_subtotal, v_discount, v_total,
            case when p_payment_method = 'dinheiro' then p_amount_received end,
            case when p_payment_method = 'dinheiro' and p_amount_received >= v_total then p_amount_received - v_total end,
            left(coalesce(p_note, ''), 300))
    returning id, number into v_sale_id, v_number;

  -- 2ª passada: itens, baixa e histórico
  for v_item in
    select (e ->> 'product_id')::uuid as product_id,
           sum((e ->> 'qty')::integer)::integer as qty,
           max((e ->> 'unit_price')::numeric) as unit_price
      from jsonb_array_elements(p_items) e
     group by 1 order by 1
  loop
    select * into v_prod from public.products where id = v_item.product_id;
    insert into public.sale_items (sale_id, product_id, product_name, barcode, qty, unit_price, unit_cost, total)
      values (v_sale_id, v_prod.id,
              btrim(v_prod.name || case when v_prod.shade <> '' then ' · ' || v_prod.shade else '' end),
              v_prod.barcode, v_item.qty, round(v_item.unit_price, 2), v_prod.cost_price,
              round(v_item.unit_price * v_item.qty, 2));
    update public.products set stock_qty = stock_qty - v_item.qty where id = v_prod.id returning stock_qty into v_after;
    insert into public.stock_movements (product_id, kind, qty_delta, stock_after, unit_cost, reason, sale_id, created_by, author_name)
      values (v_prod.id, 'venda', -v_item.qty, v_after, v_prod.cost_price, 'Venda nº ' || v_number, v_sale_id, v_staff.user_id, v_staff.name);
    v_cost := v_cost + round(v_prod.cost_price * v_item.qty, 2);
  end loop;

  update public.sales set cost_total = v_cost where id = v_sale_id;
  return jsonb_build_object('ok', true, 'sale_id', v_sale_id, 'number', v_number, 'total', v_total);
end $$;

-- Cancelamento (estorno): devolve os itens ao estoque
create function public.cancel_sale(p_sale_id uuid, p_reason text default '') returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff public.staff;
  v_sale  public.sales;
  v_item  record;
  v_after integer;
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  select * into v_sale from public.sales where id = p_sale_id for update;
  if not found then
    raise exception 'Venda não encontrada.';
  end if;
  if v_sale.status = 'cancelada' then
    raise exception 'Esta venda já foi cancelada.';
  end if;
  for v_item in
    select product_id, qty from public.sale_items
     where sale_id = p_sale_id and product_id is not null order by product_id
  loop
    update public.products set stock_qty = stock_qty + v_item.qty where id = v_item.product_id returning stock_qty into v_after;
    if found then
      insert into public.stock_movements (product_id, kind, qty_delta, stock_after, reason, sale_id, created_by, author_name)
        values (v_item.product_id, 'cancelamento', v_item.qty, v_after, 'Cancelamento da venda nº ' || v_sale.number,
                p_sale_id, v_staff.user_id, v_staff.name);
    end if;
  end loop;
  update public.sales
     set status = 'cancelada', canceled_at = now(), canceled_by = v_staff.name, cancel_reason = left(coalesce(p_reason, ''), 200)
   where id = p_sale_id;
  return jsonb_build_object('ok', true);
end $$;

revoke all on function public.enter_app(), public.claim_store(text, text), public.set_my_name(text),
  public.stock_move(uuid, text, integer, numeric, text, text),
  public.create_sale(jsonb, text, numeric, numeric, text, text, text, boolean),
  public.cancel_sale(uuid, text) from public, anon;
grant execute on function public.enter_app(), public.claim_store(text, text), public.set_my_name(text),
  public.stock_move(uuid, text, integer, numeric, text, text),
  public.create_sale(jsonb, text, numeric, numeric, text, text, text, boolean),
  public.cancel_sale(uuid, text) to authenticated;

-- ---------------------------------------------------------------------
-- Fotos dos produtos (bucket público; só a equipe envia)
-- ---------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
  values ('produtos', 'produtos', true, 3145728, array['image/jpeg', 'image/png', 'image/webp'])
  on conflict (id) do nothing;

create policy "florzinha fotos insert" on storage.objects for insert to authenticated
  with check (bucket_id = 'produtos' and (select private.is_staff()));
create policy "florzinha fotos update" on storage.objects for update to authenticated
  using (bucket_id = 'produtos' and (select private.is_staff()))
  with check (bucket_id = 'produtos' and (select private.is_staff()));
create policy "florzinha fotos delete" on storage.objects for delete to authenticated
  using (bucket_id = 'produtos' and (select private.is_staff()));

-- ---------------------------------------------------------------------
-- Categorias iniciais
-- ---------------------------------------------------------------------
insert into public.categories (name, sort) values
  ('Rosto', 10), ('Olhos', 20), ('Lábios', 30), ('Sobrancelhas', 40), ('Pincéis e esponjas', 50),
  ('Skincare', 60), ('Unhas', 70), ('Cabelos', 80), ('Perfumaria', 90), ('Kits e presentes', 100);
