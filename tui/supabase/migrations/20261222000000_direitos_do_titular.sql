-- Direitos do titular (LGPD art. 18, VI): eliminar tudo sobre um jovem.
-- A auditoria antiga usava "on delete set null", o que deixaria registros
-- de uso com detalhes do jovem depois da eliminação. Agora a função apaga
-- esses registros e deixa só um, sem identificação, com a data e a contagem.

create or replace function eliminar_dados_do_jovem(p_crianca uuid)
returns integer
language plpgsql security definer set search_path = public as $$
declare
  v_familia uuid;
  v_auditoria integer;
begin
  select familia_id into v_familia from crianca where id = p_crianca;
  if v_familia is null then
    return 0;
  end if;
  -- só alguém da própria família pode pedir
  if not eh_da_familia(v_familia) then
    raise exception 'sem permissão' using errcode = '42501';
  end if;

  delete from auditoria
   where crianca_id = p_crianca
      or sessao_id in (select id from sessao where crianca_id = p_crianca);
  get diagnostics v_auditoria = row_count;

  delete from crianca where id = p_crianca; -- o resto sai em cascata

  insert into auditoria (tipo, detalhe) values ('eliminacao_a_pedido', jsonb_build_object('registros_de_uso', v_auditoria));
  return v_auditoria;
end;
$$;

revoke all on function eliminar_dados_do_jovem(uuid) from public;
grant execute on function eliminar_dados_do_jovem(uuid) to authenticated;
