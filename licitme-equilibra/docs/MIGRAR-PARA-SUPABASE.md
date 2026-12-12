# Trocar o banco do EQUILIBRA·IA para o Supabase

Roteiro para **executar numa sessão do Claude**. Cole este arquivo inteiro na conversa (ou peça
"execute `licitme-equilibra/docs/MIGRAR-PARA-SUPABASE.md`") e o Claude segue os passos na ordem.

**Para que serve.** O sistema está publicado na Render (serviço web `equilibra-ia`) usando o
PostgreSQL gratuito da Render (`equilibra-db`), que a Render **apaga 30 dias depois de criado**.
Este roteiro leva o banco para um projeto do Supabase, que não tem data para ser apagado.

| Peça | Plano gratuito | Expira? |
|---|---|---|
| Serviço web na Render | adormece após 15 min sem acesso | não |
| PostgreSQL da Render | 1 GB | **sim, 30 dias após a criação** |
| Banco no Supabase | 500 MB, sem cópia de segurança automática | não; **pausa após 1 semana sem uso** (passo 6) |

**O que já está pronto no código** (nada a programar): conexão pelo pooler do Supabase, criação
das tabelas na partida, trava contra a API de dados do Supabase (`blindar-banco`), criação do
administrador a partir de `ADMIN_EMAIL`/`ADMIN_SENHA` e a rota `/saude`. Detalhes na seção 13 de
[IMPLANTACAO.md](IMPLANTACAO.md).

> **O que foi testado.** Em 12/12/2026, contra um PostgreSQL 16 com os papéis e permissões padrão
> do Supabase, atrás de um pooler em modo transação: migrações, trava, Prontidão e 320 testes.
> **Não** foi executado contra um projeto real do Supabase. O caminho 3B abaixo também não.

---

## Regras para o Claude que executa

1. **Segredos nunca aparecem na conversa.** Não escreva, não peça e não repita senha do banco,
   endereço completo de conexão nem chaves. Se a pessoa colar um segredo, não o repita e avise
   que ele ficou no histórico.
2. **Na Render, altere só `DATABASE_URL`.** Não mexa em `FERNET_KEY` (é a chave que decifra os
   documentos guardados no banco), `SECRET_KEY`, `ANTHROPIC_API_KEY` nem em outra variável. Se
   usar o conector da Render, nunca use a opção de **substituir** todas as variáveis.
3. **Não apague nada** (banco antigo, projetos, serviços) sem a pessoa pedir com essas palavras
   depois de o passo 4 estar conferido.
4. **Não contrate plano pago.** Se alguma tela ou ferramenta cotar valor diferente de zero, pare
   e pergunte.
5. **Só o projeto `equilibra` do Supabase.** Não toque nos outros projetos da conta.
6. Identifique os recursos pelo **nome** (`equilibra-ia`, `equilibra-db`, `equilibra`) e descubra
   os identificadores na hora. Não os grave em arquivos do repositório, que é público.
7. Ao final, entregue o relatório do passo 8, dizendo o que foi conferido e o que não foi.

---

## Passo 1 — Levantamento (só leitura)

Com os conectores da Render e do Supabase (ou pelo painel, se não houver conector):

- **Render:** o serviço `equilibra-ia` existe e a última publicação está ativa; liste os **nomes**
  das variáveis e confirme que existem `ADMIN_EMAIL`, `ADMIN_SENHA`, `FERNET_KEY`, `SECRET_KEY`
  e `DATABASE_URL`. Se `ADMIN_SENHA` não existir, pare: a pessoa precisa criá-la no painel da
  Render (mínimo de 10 caracteres), porque o banco novo começa sem usuário.
- **Banco atual (`equilibra-db`):** conte as linhas das tabelas. Em 12/12/2026 havia só o
  administrador e eventos de login. Se houver **casos, clientes, contratos ou documentos**, faça
  o passo 5 (cópia dos dados) **antes** do passo 3.

  ```sql
  select relname, n_live_tup from pg_stat_user_tables
  where schemaname = 'public' and n_live_tup > 0 order by 2 desc;
  ```
- **Supabase:** o projeto `equilibra` existe, na região `sa-east-1`, com situação
  `ACTIVE_HEALTHY`.
  - Se não existir, crie-o (nome `equilibra`, região `sa-east-1`), somente com custo zero.
  - Se estiver pausado (`INACTIVE`), peça para a pessoa reativá-lo no painel e espere.
  - Ele deve estar **vazio** (`select count(*) from pg_tables where schemaname='public'` = 0)
    ou conter só as tabelas do próprio sistema, de uma tentativa anterior. Se tiver tabelas de
    outra coisa, pare.

## Passo 2 — Publicar a versão atual do código

A rota `/saude` e a trava do Supabase precisam estar no ar. Confirme que a última publicação da
Render é do commit mais recente do ramo ligado ao serviço. Se não for, peça para a pessoa clicar
em **Manual Deploy → Deploy latest commit**, ou dispare a publicação pelo conector.

## Passo 3 — Endereço de conexão em `DATABASE_URL`

Use o caminho **3A**. O **3B** só vale se a pessoa pedir que o Claude faça sozinho e a sessão
tiver terminal.

### 3A — A pessoa cola o endereço (caminho garantido)

Peça para a pessoa fazer, sem colar nada na conversa:

1. Supabase → projeto `equilibra` → **Database → Settings → Reset database password**. Senha só
   com **letras e números** (símbolos quebram o endereço).
2. No topo do projeto, **Connect → Session pooler** → copiar a URI. Ela tem este formato:
   `postgresql://postgres.<projeto>:[YOUR-PASSWORD]@aws-<n>-sa-east-1.pooler.supabase.com:5432/postgres`.
   Trocar `[YOUR-PASSWORD]` pela senha.
   - **Não** usar a conexão direta (`db.<projeto>.supabase.co`): no plano gratuito ela só
     responde por IPv6 e a Render não a alcança.
3. Render → `equilibra-ia` → **Environment** → editar `DATABASE_URL` → colar → **Save, rebuild,
   and deploy**.
4. Avisar "pronto" na conversa.

### 3B — O Claude cria um usuário próprio do banco (não testado em projeto real)

Vantagem: a senha do usuário `postgres` não é usada e as tabelas não recebem as permissões
padrão que o Supabase dá à API. Se qualquer etapa falhar, volte ao 3A.

1. No terminal, gere a senha e o verificador SCRAM. A senha fica só num arquivo temporário fora
   do repositório e não é impressa:

   ```python
   import base64, hashlib, hmac, os, secrets, string
   senha = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
   sal, voltas = os.urandom(16), 4096
   salgada = hashlib.pbkdf2_hmac("sha256", senha.encode(), sal, voltas)
   chave_cliente = hmac.new(salgada, b"Client Key", "sha256").digest()
   chave_servidor = hmac.new(salgada, b"Server Key", "sha256").digest()
   b64 = lambda b: base64.b64encode(b).decode()
   verificador = f"SCRAM-SHA-256${voltas}:{b64(sal)}${b64(hashlib.sha256(chave_cliente).digest())}:{b64(chave_servidor)}"
   open("senha.txt", "w").write(senha)          # arquivo temporário, apagar no fim
   print(verificador)                            # o verificador pode aparecer; a senha, não
   ```
2. No Supabase (SQL), crie o usuário com o **verificador** no lugar da senha:

   ```sql
   create role equilibra_app login password '<VERIFICADOR>';
   grant usage, create on schema public to equilibra_app;
   ```
3. Monte o endereço, sem exibi-lo:
   `postgresql://equilibra_app.<ref-do-projeto>:<senha>@<host-do-pooler>:5432/postgres`.
   O `<host-do-pooler>` aparece em **Connect → Session pooler** (não é segredo: peça para a
   pessoa ler só o host). Sem essa informação, tente `aws-1-sa-east-1.pooler.supabase.com` e
   depois `aws-0-sa-east-1.pooler.supabase.com`; host errado aparece nos registros da partida
   como `Tenant or user not found`.
4. Grave **só** `DATABASE_URL` na Render pelo conector (modo de mesclar, que já dispara a
   publicação) e apague `senha.txt`.

## Passo 4 — Conferir a publicação

1. **Publicação:** situação `live`. Se falhar, leia os registros; o serviço anterior continua
   no ar com o banco antigo enquanto a nova publicação não sobe.

   | Mensagem nos registros | Causa provável |
   |---|---|
   | `password authentication failed` | senha errada no endereço |
   | `Tenant or user not found` | host do pooler ou nome do usuário errado |
   | `Network is unreachable` / erro de IPv6 | foi usada a conexão direta em vez do pooler |
   | `prepared statement ... does not exist` | pooler em modo transação sem a porta 6543 no endereço |
2. **Registros da partida** devem conter:
   - `Supabase: 31 tabelas fechadas para a API de dados (RLS ligado, sem permissão para …)`;
   - `Administrador inicial criado: …` (ou `Já existe usuário cadastrado`, numa segunda partida).
   Se aparecer `Banco sem a API de dados do Supabase: nada a fechar`, o serviço **não** está no
   Supabase: `DATABASE_URL` não foi trocada.
3. **No Supabase (SQL):**

   ```sql
   select count(*) as tabelas, count(*) filter (where rowsecurity) as com_rls
   from pg_tables where schemaname = 'public';            -- 31 e 31
   select count(*) from usuarios;                         -- 1
   select count(*) from information_schema.role_table_grants
   where table_schema = 'public' and grantee in ('anon', 'authenticated', 'service_role');  -- 0
   ```
   Consulte também os avisos de segurança do projeto. Tabelas com RLS ligado e sem política
   aparecem como aviso informativo: é o esperado, o sistema não usa a API de dados.
4. **Endereço do sistema:** `/saude` responde `ok` e `/login` abre.
5. **A pessoa entra** com `ADMIN_EMAIL`/`ADMIN_SENHA` e abre **Prontidão**: "Banco de dados",
   "Migrações" e "API de dados do Supabase" devem estar **Ok**.

## Passo 5 — Dados do banco antigo (só se houver; vem antes do passo 3)

O banco novo começa vazio. Se o levantamento do passo 1 mostrou dados a manter, copie-os
**antes de apontar o serviço para o Supabase**, para o sistema já subir com tudo, inclusive os
usuários e o registro de eventos (que só aceita inserção e não deve ser recriado à mão).

Precisa de um terminal com acesso de rede aos dois bancos (o computador da pessoa serve; uma
sessão do Claude na nuvem normalmente não alcança bancos), com este repositório, `pg_dump` na
versão do banco de origem ou mais nova, e os dois endereços em variáveis de ambiente que a
pessoa define no terminal dela, fora da conversa: `ORIGEM` (**External Database URL** do
`equilibra-db` na Render) e `DESTINO` (o endereço do Supabase, passo 3A itens 1 e 2).

```bash
# 1. ninguém usando o sistema; criar as tabelas vazias no Supabase
cd licitme-equilibra
DATABASE_URL="$DESTINO" alembic upgrade head

# 2. copiar só os dados (as tabelas já existem; a versão das migrações também)
pg_dump "$ORIGEM" --data-only --no-owner --no-privileges \
  --exclude-table=alembic_version -f dados.sql
psql "$DESTINO" -v ON_ERROR_STOP=1 --single-transaction -f dados.sql
rm dados.sql
```

- Confira as contagens das tabelas nos dois lados antes de seguir para o passo 3.
- `FERNET_KEY` tem de continuar **a mesma** na Render: é ela que decifra os documentos copiados.
- `dados.sql` contém dados pessoais: fica fora do repositório e é apagado no fim.
- Com os dados copiados, na partida o sistema registra `Já existe usuário cadastrado` (o
  administrador é o do banco antigo) e a contagem de `usuarios` do passo 4 é a do banco antigo.
- Esta cópia não foi ensaiada entre a Render e o Supabase. Se o `psql` parar com erro, nada
  fica gravado (transação única): leia o erro, não insista às cegas.

## Passo 6 — Para o banco não ser pausado

O Supabase gratuito pausa o projeto depois de cerca de uma semana sem uso, e o serviço da
Render adormece sem acessos. Para manter os dois de pé, cadastre um monitor gratuito (por
exemplo UptimeRobot ou cron-job.org) chamando, a cada 5 minutos:

```
https://<endereço-do-serviço>/saude
```

A rota não exige login, não devolve dado algum e faz uma consulta mínima ao banco (`ok`, ou
`503` se o banco não responder). O Supabase não publica o critério exato de inatividade: a
consulta periódica é a prática usual, sem garantia. Se o projeto for pausado mesmo assim, ele
volta por **Restore** no painel do Supabase; depois de 90 dias pausado, só por cópia de
segurança.

Como o plano gratuito **não faz cópia de segurança**, siga a seção 8 de
[IMPLANTACAO.md](IMPLANTACAO.md) e guarde uma cópia semanal fora do Supabase.

## Passo 7 — Arremate (com a pessoa)

- Trocar a senha em **Minha senha** e apagar `ADMIN_SENHA` na Render.
- No Supabase, desligar a API de dados (**Integrations → Data API**): o sistema não a usa.
- Só depois de alguns dias de uso sem problema, e se a pessoa pedir: apagar o `equilibra-db`
  na Render. Até lá ele é o caminho de volta.

## Voltar atrás

Render → `equilibra-db` → **Connect → Internal Database URL** → colar em `DATABASE_URL` do
`equilibra-ia` → **Save, rebuild, and deploy**. Vale enquanto o `equilibra-db` existir (a Render
o apaga 30 dias depois de criado). O que foi cadastrado no Supabase nesse intervalo não volta
junto.

## Passo 8 — Relatório final

Diga, em poucas linhas:

- o que mudou (só `DATABASE_URL`) e onde o banco está agora;
- o resultado de cada conferência do passo 4, uma por uma, e as que **não** foram feitas;
- se houve cópia de dados e as contagens;
- se o monitor do passo 6 foi cadastrado;
- o que ficou pendente com a pessoa (passo 7) e que o `equilibra-db` não foi apagado.
