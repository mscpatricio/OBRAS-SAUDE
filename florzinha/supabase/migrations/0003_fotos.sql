-- Florzinha · várias fotos por produto
-- A gestão envia até 6 fotos; a primeira é a capa (image_url continua
-- existindo e é mantida igual a images[1] para listas, carrinho e vitrine).

alter table public.products
  add column images text[] not null default '{}'
    constraint products_images_max check (cardinality(images) <= 6);

update public.products set images = array[image_url]
  where image_url is not null and cardinality(images) = 0;

create or replace function private.product_cover()
returns trigger language plpgsql set search_path = '' as $$
begin
  new.images := coalesce(array_remove(new.images, null), '{}');
  if tg_op = 'UPDATE' and new.images is not distinct from old.images
     and new.image_url is distinct from old.image_url then
    -- quem alterou só a capa (cliente antigo): a lista acompanha
    new.images := case when new.image_url is null then '{}'
                       else array[new.image_url] || array_remove(old.images, new.image_url) end;
  elsif tg_op = 'INSERT' and cardinality(new.images) = 0 and new.image_url is not null then
    new.images := array[new.image_url];
  end if;
  if cardinality(new.images) > 6 then new.images := new.images[1:6]; end if;
  new.image_url := new.images[1];
  return new;
end $$;

create trigger products_cover before insert or update on public.products
  for each row execute function private.product_cover();

grant select (images) on public.products to anon;
grant insert (images), update (images) on public.products to authenticated;
