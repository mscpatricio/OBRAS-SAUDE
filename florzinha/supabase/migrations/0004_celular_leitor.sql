-- Florzinha · celular como leitor do balcão
-- O celular e o balcão conversam por um canal privado do Supabase Realtime
-- chamado "leitor:<código do balcão>". Só quem é da equipe entra, lê e envia.

create policy "florzinha leitor receber" on realtime.messages
  for select to authenticated
  using (
    (select private.is_staff())
    and realtime.topic() like 'leitor:%'
    and realtime.messages.extension = 'broadcast'
  );

create policy "florzinha leitor enviar" on realtime.messages
  for insert to authenticated
  with check (
    (select private.is_staff())
    and realtime.topic() like 'leitor:%'
    and realtime.messages.extension = 'broadcast'
  );
