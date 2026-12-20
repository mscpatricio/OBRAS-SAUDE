-- Prazos de guarda (docs/conformidade/ripd.md §7). Rodar uma vez por dia
-- (por exemplo com pg_cron). Valores provisórios até a decisão do controlador.

create or replace function aplicar_retencao(p_auditoria_dias integer default 90, p_inatividade_dias integer default null)
returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_detalhes integer;
  v_audios integer;
  v_jovens integer := 0;
  v_id uuid;
begin
  -- registros de uso antigos ficam só com tipo e data
  update auditoria set detalhe = null
   where detalhe is not null and em < now() - make_interval(days => p_auditoria_dias)
     and tipo not in ('eliminacao_a_pedido', 'retencao');
  get diagnostics v_detalhes = row_count;

  -- áudio com prazo vencido (o objeto no Storage precisa ser apagado pela rotina que chama esta função)
  delete from clip_audio where apagar_em < now();
  get diagnostics v_audios = row_count;

  -- jovens sem atividade: só com prazo configurado
  if p_inatividade_dias is not null then
    for v_id in
      select c.id from crianca c
       where greatest(c.criado_em, coalesce((select max(s.inicio) from sessao s where s.crianca_id = c.id), c.criado_em))
             < now() - make_interval(days => p_inatividade_dias)
    loop
      delete from auditoria where crianca_id = v_id or sessao_id in (select id from sessao where crianca_id = v_id);
      delete from crianca where id = v_id;
      v_jovens := v_jovens + 1;
    end loop;
  end if;

  insert into auditoria (tipo, detalhe)
  values ('retencao', jsonb_build_object('detalhes_apagados', v_detalhes, 'audios', v_audios, 'jovens_eliminados', v_jovens));
  return jsonb_build_object('detalhes_apagados', v_detalhes, 'audios', v_audios, 'jovens_eliminados', v_jovens);
end;
$$;

revoke all on function aplicar_retencao(integer, integer) from public;
