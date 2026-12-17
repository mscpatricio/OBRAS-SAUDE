-- =====================================================================
-- Florzinha · gestão inteligente
-- - dados de compra no produto (fornecedor, código no fornecedor, unidades por caixa)
-- - parâmetros da análise (meta de margem, prazo de entrega, cobertura, encalhe)
-- - pedidos de compra: rascunho → enviado → recebido (o recebimento dá entrada no estoque)
-- - consultora com IA: chave guardada fora do alcance do navegador e histórico das análises
-- =====================================================================

-- ---------------------------------------------------------------------
-- Produto: dados de compra
-- ---------------------------------------------------------------------
alter table public.products
  add column supplier      text    not null default '' check (length(supplier) <= 80),
  add column supplier_code text    not null default '' check (length(supplier_code) <= 40),
  add column pack_size     integer not null default 1  check (pack_size between 1 and 1000);

grant insert (supplier, supplier_code, pack_size), update (supplier, supplier_code, pack_size)
  on public.products to authenticated;

-- produtos já cadastrados: fornecedor = marca; código e caixa lidos da descrição
-- ("Cód. fornecedor X · caixa com N un.") ou do nome ("REF.S:707", "BX C/24")
update public.products
   set supplier      = left(coalesce(brand, ''), 80),
       supplier_code = coalesce(substring(description from 'Cód\. fornecedor ([^ ·]+)'),
                                left(substring(name from 'REF\.?S?:\s*([0-9][0-9.]*[0-9])'), 40), ''),
       pack_size     = least(1000, greatest(1, coalesce(substring(description from 'com ([0-9]+) un\.')::integer,
                                                       substring(name from '[Cc]/\s?([0-9]+)')::integer, 1)));

-- ---------------------------------------------------------------------
-- Parâmetros da análise (equipe lê, só a dona altera; a vitrine não vê)
-- ---------------------------------------------------------------------
create table public.analysis_settings (
  id             boolean primary key default true check (id),
  target_margin  numeric(5,2) not null default 50 check (target_margin >= 5 and target_margin <= 90),
  lead_time_days integer      not null default 7  check (lead_time_days between 0 and 120),
  cover_days     integer      not null default 30 check (cover_days between 7 and 180),
  stale_days     integer      not null default 60 check (stale_days between 15 and 365),
  updated_at     timestamptz  not null default now()
);
insert into public.analysis_settings (id) values (true);
revoke all on public.analysis_settings from anon, authenticated;
grant select on public.analysis_settings to authenticated;
grant update (target_margin, lead_time_days, cover_days, stale_days) on public.analysis_settings to authenticated;
alter table public.analysis_settings enable row level security;
create policy analysis_settings_read on public.analysis_settings for select to authenticated using ((select private.is_staff()));
create policy analysis_settings_update on public.analysis_settings for update to authenticated
  using ((select private.is_owner())) with check ((select private.is_owner()));

-- ---------------------------------------------------------------------
-- Pedidos de compra
-- ---------------------------------------------------------------------
create table public.purchase_orders (
  id               uuid primary key default gen_random_uuid(),
  number           bigint generated always as identity unique,
  supplier         text not null default '',
  status           text not null default 'rascunho' check (status in ('rascunho', 'enviado', 'recebido', 'cancelado')),
  note             text not null default '',
  created_at       timestamptz not null default now(),
  created_by       uuid references auth.users (id) on delete set null,
  author_name      text not null default '',
  sent_at          timestamptz,
  received_at      timestamptz,
  received_by_name text
);
create index purchase_orders_created_idx on public.purchase_orders (created_at desc);

create table public.purchase_order_items (
  id           uuid primary key default gen_random_uuid(),
  order_id     uuid not null references public.purchase_orders (id) on delete cascade,
  product_id   uuid references public.products (id) on delete set null,
  product_name text not null,
  qty          integer not null check (qty > 0),
  unit_cost    numeric(12,2) not null default 0 check (unit_cost >= 0),
  received_qty integer check (received_qty is null or received_qty >= 0)
);
create index purchase_order_items_order_idx on public.purchase_order_items (order_id);

revoke all on public.purchase_orders, public.purchase_order_items from anon, authenticated;
grant select on public.purchase_orders, public.purchase_order_items to authenticated;
alter table public.purchase_orders      enable row level security;
alter table public.purchase_order_items enable row level security;
create policy purchase_orders_read on public.purchase_orders      for select to authenticated using ((select private.is_staff()));
create policy purchase_items_read  on public.purchase_order_items for select to authenticated using ((select private.is_staff()));

-- Cria ou regrava um pedido que ainda não foi recebido.
-- p_items: [{ "product_id": uuid, "qty": int, "unit_cost": numeric }]
create function public.purchase_save(
  p_id       uuid,
  p_supplier text,
  p_note     text,
  p_items    jsonb
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff public.staff;
  v_po    public.purchase_orders;
  v_item  record;
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) = 0 then
    raise exception 'O pedido está sem itens.';
  end if;

  if p_id is null then
    insert into public.purchase_orders (supplier, note, created_by, author_name)
      values (left(btrim(coalesce(p_supplier, '')), 80), left(coalesce(p_note, ''), 500), v_staff.user_id, v_staff.name)
      returning * into v_po;
  else
    select * into v_po from public.purchase_orders where id = p_id for update;
    if not found then
      raise exception 'Pedido não encontrado.';
    end if;
    if v_po.status not in ('rascunho', 'enviado') then
      raise exception 'Este pedido já foi % e não pode mais ser alterado.', v_po.status;
    end if;
    update public.purchase_orders
       set supplier = left(btrim(coalesce(p_supplier, '')), 80), note = left(coalesce(p_note, ''), 500)
     where id = v_po.id;
    delete from public.purchase_order_items where order_id = v_po.id;
  end if;

  for v_item in
    select (e ->> 'product_id')::uuid as product_id,
           sum((e ->> 'qty')::integer)::integer as qty,
           max(coalesce((e ->> 'unit_cost')::numeric, 0)) as unit_cost
      from jsonb_array_elements(p_items) e
     group by 1
  loop
    if v_item.qty is null or v_item.qty <= 0 or v_item.unit_cost < 0 then
      raise exception 'Item inválido no pedido.';
    end if;
    insert into public.purchase_order_items (order_id, product_id, product_name, qty, unit_cost)
      select v_po.id, p.id, btrim(p.name || case when p.shade <> '' then ' · ' || p.shade else '' end),
             v_item.qty, round(v_item.unit_cost, 2)
        from public.products p where p.id = v_item.product_id;
    if not found then
      raise exception 'Produto não encontrado.';
    end if;
  end loop;

  return jsonb_build_object('ok', true, 'id', v_po.id, 'number', v_po.number);
end $$;

-- Marca como enviado ao fornecedor ou cancela.
create function public.purchase_set_status(p_id uuid, p_status text) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff public.staff;
  v_po    public.purchase_orders;
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if p_status not in ('enviado', 'cancelado', 'rascunho') then
    raise exception 'Situação inválida.';
  end if;
  select * into v_po from public.purchase_orders where id = p_id for update;
  if not found then
    raise exception 'Pedido não encontrado.';
  end if;
  if v_po.status in ('recebido', 'cancelado') then
    raise exception 'Este pedido já foi %.', v_po.status;
  end if;
  update public.purchase_orders
     set status = p_status, sent_at = case when p_status = 'enviado' then coalesce(sent_at, now()) else sent_at end
   where id = p_id;
  return jsonb_build_object('ok', true);
end $$;

-- Recebe a mercadoria: dá entrada no estoque com o custo pago (custo médio) e fecha o pedido.
-- p_items: [{ "item_id": uuid, "qty": int, "unit_cost": numeric }] (qty 0 = não veio)
create function public.purchase_receive(p_id uuid, p_items jsonb) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_staff public.staff;
  v_po    public.purchase_orders;
  v_line  record;
  v_prod  public.products;
  v_after integer;
  v_cost  numeric(12,2);
  v_units integer := 0;
  v_total numeric(12,2) := 0;
begin
  select * into v_staff from public.staff where user_id = auth.uid();
  if not found then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  select * into v_po from public.purchase_orders where id = p_id for update;
  if not found then
    raise exception 'Pedido não encontrado.';
  end if;
  if v_po.status in ('recebido', 'cancelado') then
    raise exception 'Este pedido já foi %.', v_po.status;
  end if;
  if p_items is null or jsonb_typeof(p_items) <> 'array' then
    raise exception 'Informe o que chegou.';
  end if;

  for v_line in
    select i.id, i.product_id, coalesce((e ->> 'qty')::integer, i.qty) as qty,
           round(coalesce((e ->> 'unit_cost')::numeric, i.unit_cost), 2) as unit_cost
      from public.purchase_order_items i
      left join jsonb_array_elements(p_items) e on (e ->> 'item_id')::uuid = i.id
     where i.order_id = p_id
     order by i.product_id
  loop
    if v_line.qty < 0 or v_line.unit_cost < 0 then
      raise exception 'Quantidade ou custo inválido.';
    end if;
    update public.purchase_order_items set received_qty = v_line.qty, unit_cost = v_line.unit_cost where id = v_line.id;
    continue when v_line.qty = 0 or v_line.product_id is null;

    select * into v_prod from public.products where id = v_line.product_id for update;
    continue when not found;
    v_after := v_prod.stock_qty + v_line.qty;
    v_cost := case when v_prod.stock_qty > 0
                   then round((v_prod.stock_qty * v_prod.cost_price + v_line.qty * v_line.unit_cost) / v_after, 2)
                   else v_line.unit_cost end;
    update public.products set stock_qty = v_after, cost_price = v_cost where id = v_prod.id;
    insert into public.stock_movements (product_id, kind, qty_delta, stock_after, unit_cost, reason, created_by, author_name)
      values (v_prod.id, 'entrada', v_line.qty, v_after, v_line.unit_cost,
              left('Pedido de compra nº ' || v_po.number || case when v_po.supplier <> '' then ' · ' || v_po.supplier else '' end, 80),
              v_staff.user_id, v_staff.name);
    v_units := v_units + v_line.qty;
    v_total := v_total + v_line.qty * v_line.unit_cost;
  end loop;

  update public.purchase_orders
     set status = 'recebido', received_at = now(), received_by_name = v_staff.name
   where id = p_id;
  return jsonb_build_object('ok', true, 'units', v_units, 'total', v_total);
end $$;

-- ---------------------------------------------------------------------
-- Consultora com IA
-- ---------------------------------------------------------------------
create table private.ai_config (
  id         boolean primary key default true check (id),
  api_key    text,
  updated_at timestamptz not null default now()
);
insert into private.ai_config (id) values (true);

-- Histórico das análises (gravado só pela função do servidor)
create table public.ai_reports (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz not null default now(),
  kind        text not null check (kind in ('analise', 'pergunta')),
  question    text not null default '',
  content     jsonb not null,
  model       text not null default '',
  created_by  uuid references auth.users (id) on delete set null,
  author_name text not null default ''
);
create index ai_reports_created_idx on public.ai_reports (created_at desc);
revoke all on public.ai_reports from anon, authenticated;
grant select on public.ai_reports to authenticated;
alter table public.ai_reports enable row level security;
create policy ai_reports_read on public.ai_reports for select to authenticated using ((select private.is_owner()));

-- A dona grava (ou apaga, com texto vazio) a chave. Ninguém lê a chave pelo navegador.
create function public.ai_set_key(p_key text) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare v_key text := nullif(btrim(coalesce(p_key, '')), '');
begin
  if not (select private.is_owner()) then
    raise exception 'Só a dona da loja pode configurar a IA.' using errcode = '42501';
  end if;
  if v_key is not null and (length(v_key) < 20 or length(v_key) > 300 or v_key ~ '\s') then
    raise exception 'Essa chave não parece válida. Copie a chave inteira, sem espaços.';
  end if;
  update private.ai_config set api_key = v_key, updated_at = now();
  return jsonb_build_object('ok', true, 'configured', v_key is not null);
end $$;

create function public.ai_status() returns jsonb
language sql stable security definer set search_path = ''
as $$
  select case when (select private.is_owner()) then jsonb_build_object(
    'configured', (select api_key is not null from private.ai_config),
    'used_today', (select count(*) from public.ai_reports where created_at > now() - interval '24 hours'),
    'daily_limit', 30)
  else jsonb_build_object('configured', false, 'used_today', 0, 'daily_limit', 0) end
$$;

-- Usada só pela função do servidor (service role): lê a chave e confere o limite diário.
create function public.ai_server_config() returns jsonb
language sql stable security definer set search_path = ''
as $$
  select jsonb_build_object(
    'api_key', (select api_key from private.ai_config),
    'used_today', (select count(*) from public.ai_reports where created_at > now() - interval '24 hours'),
    'daily_limit', 30)
$$;

revoke all on function public.purchase_save(uuid, text, text, jsonb), public.purchase_set_status(uuid, text),
  public.purchase_receive(uuid, jsonb), public.ai_set_key(text), public.ai_status(), public.ai_server_config()
  from public, anon, authenticated;
grant execute on function public.purchase_save(uuid, text, text, jsonb), public.purchase_set_status(uuid, text),
  public.purchase_receive(uuid, jsonb), public.ai_set_key(text), public.ai_status() to authenticated;
grant execute on function public.ai_server_config() to service_role;
grant select, insert on public.ai_reports to service_role;
