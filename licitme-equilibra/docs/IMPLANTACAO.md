# Implantação em produção

Como pôr o EQUILIBRA·IA no ar num servidor da LICITME e deixá-lo pronto para o primeiro
dossiê de verdade. O pacote (`Dockerfile`, `docker-compose.yml`, `implantacao/`) sobe tudo
num servidor só: painel, worker da fila, agendador das rotinas, PostgreSQL 16, Redis e um
proxy com HTTPS automático.

> **O que foi testado e o que não foi.** Em 11/12/2026 a pilha inteira foi construída e
> ligada num ambiente de teste: migrações no PostgreSQL, login pelo proxy com HTTPS, worker
> recebendo tarefa pela fila, agendador rodando as três rotinas, cópia de segurança e
> restauração. **Não** foram testados ali: a emissão do certificado público (o teste usou
> `localhost`), a API real da IA (não havia chave), o envio de e-mail e o WhatsApp. O comando
> `verificar --tudo` (passo 5) testa a IA, o PNCP e o e-mail no seu servidor.

## 1. O que o servidor precisa

- Linux com Docker e o plugin Compose (`docker compose version`).
- Um domínio apontando para o servidor (ex.: `equilibra.licitme.com.br`) e as portas 80 e 443
  abertas — o proxy pede o certificado HTTPS sozinho.
- Disco cifrado, de preferência: o banco guarda dados pessoais (folhas de pagamento). Os
  arquivos enviados já ficam cifrados dentro do banco com a `FERNET_KEY`.
- Acesso de saída a `api.anthropic.com`, `pncp.gov.br`, `apisidra.ibge.gov.br` e ao servidor
  de e-mail.

## 2. Configuração (`.env`)

```bash
git clone <repositório> /opt/licitme-equilibra && cd /opt/licitme-equilibra/licitme-equilibra
cp .env.example .env && chmod 600 .env
```

Preencha no `.env` (o arquivo explica como gerar cada chave):

| Variável | O que é |
|---|---|
| `DOMINIO` | endereço do painel, sem `https://` |
| `POSTGRES_PASSWORD` | senha do banco (só letras e números, para caber no endereço de conexão) |
| `SECRET_KEY` | assinatura do cookie de sessão |
| `FERNET_KEY` | cifra dos documentos. **Guarde uma cópia fora do servidor**: sem ela os documentos não abrem, e ela não vai nas cópias de segurança |
| `ANTHROPIC_API_KEY` | chave da API da Anthropic. Crie no Console da Anthropic uma chave só para este sistema |
| `SMTP_*`, `WHATSAPP_*` | opcionais: sem eles os alertas ficam só no painel |

O `docker-compose.yml` já fixa o que produção exige e ignora o que estiver no `.env` para
estas: `AMBIENTE=producao`, `DATABASE_URL`, `REDIS_URL`, `FILA_MODO=rq`, `IA_MODO=anthropic`,
`PNCP_MODO=api`.

**O `.env` nunca vai para o repositório** (está no `.gitignore`) nem para a imagem (está no
`.dockerignore`).

**Dados enviados à IA.** Os documentos dos casos são enviados à API da Anthropic para
classificação e extração. Antes do primeiro caso real, confirme no contrato e nas
configurações da conta da Anthropic as condições de retenção e de não uso para treino
(regra 7 do roteiro) — isso é configuração da conta, não do sistema.

## 3. Subir

```bash
docker compose up -d --build
docker compose ps            # db e redis "healthy"; web, worker, agendador e proxy "running"
docker compose logs migracao # as migrações aplicadas
```

O serviço `migracao` aplica as migrações e termina; os outros esperam por ele.

## 4. Primeiro usuário

```bash
docker compose exec web python -m app.cli criar-usuario \
  --nome "Nome do Responsável" --email responsavel@licitme.com.br --perfil admin --registro "CRC-AP 000000/O"
```

A senha é pedida no terminal. Os demais usuários são criados na tela **Equipe**. Quem aprova
dossiê precisa de registro profissional (CRC/Corecon).

## 5. Verificar a prontidão

```bash
docker compose exec web python -m app.cli verificar          # servidor, base curada, equipe e rotinas
docker compose exec web python -m app.cli verificar --tudo   # idem, mais IA, PNCP e e-mail de verdade
```

O comando lista cada item como `OK`, `ATENÇÃO` ou `FALHA` e sai com código 1 se houver
falha. A mesma lista (sem os testes externos) fica no painel, em **Prontidão**.

- `--ia` faz uma chamada mínima a cada modelo configurado (classificação, extração, redação,
  auditoria), pelo mesmo caminho que a produção usa. Gasta poucos tokens e não envia dado
  de cliente. É o teste que confirma a chave e os nomes dos modelos (`IA_MODELO_*`).
- `--pncp` faz uma consulta leve à API pública.
- `--smtp` conecta e autentica no servidor de e-mail, sem enviar mensagem.

Depois de subir, a primeira `FALHA` esperada é **Normas**: a base curada começa vazia.

## 6. Carregar a base curada

Nenhum número, norma ou alíquota vem preenchido. Cada item é cadastrado com a fonte e só é
usado depois que uma pessoa marca **"Conferi na fonte"**. Ordem sugerida:

1. **Normas** (menu Base curada): a tela lista os dispositivos do roteiro que ainda faltam.
   Para cada um: resumo, vigência, endereço oficial, e conferência. Os códigos usados pelo
   Reajuste Expresso estão em `docs/NORMAS.md`.
2. **Índices**: para IPCA e INPC, use **Importar uma série → Buscar no IBGE** (ou
   `python -m app.cli importar-indices --email ... --ibge IPCA --meses 24`). Para IGP-M, INCC
   e IST, importe um CSV (`indice;competencia;numero;fonte`). A importação **só poupa a
   digitação**: os números entram como "aguardando conferência", cada um com o endereço da
   consulta; confira e marque (há conferência em lote para os meses marcados).
3. **Jornada** (P3): faixas de jornada e os três parâmetros legais.
4. **Alíquotas** (P4): por tributo e ano, e o prazo de decisão do órgão.
5. **Convenções coletivas**: as CCTs dos clientes em Gestão Contínua.

A tela **Prontidão** mostra, por produto (P2 a P5), o que ainda falta.

## 7. Rotinas agendadas

O serviço `agendador` roda sozinho, no fuso de `FUSO_HORARIO`:

| Rotina | Quando | O que faz |
|---|---|---|
| `lgpd-excluir` | todo dia, a partir das 3h | apaga os arquivos e textos dos casos encerrados há mais de 12 meses |
| `gestao-diaria` | todo dia, a partir das 6h | radar do PNCP, prazos, CCT nova e índice novo |
| `gestao-mensal` | todo mês, a partir das 7h do dia 1 | mensalidades e relatórios da Gestão Contínua |

Ele decide pelo log do sistema, não pelo relógio: se o servidor estava desligado na hora, a
rotina roda quando voltar. Uma falha é tentada de novo depois de uma hora. Acompanhe com
`docker compose logs agendador` e na tela **Prontidão** (última execução de cada rotina; a
`lgpd-excluir` parada há mais de dois dias vira `FALHA`).

Quem preferir o cron do servidor pode desligar o serviço `agendador` e agendar os mesmos
comandos (exemplo no topo de `app/cli.py`).

A primeira sincronização do radar de um órgão busca 12 meses e pode levar muito tempo; faça-a
à mão: `docker compose exec web python -m app.cli radar-sincronizar`.

## 8. Cópia de segurança

```bash
implantacao/backup.sh                              # grava em implantacao/copias/
DESTINO=/mnt/copias MANTER_DIAS=60 implantacao/backup.sh
# cron do servidor, todo dia às 2h:
0 2 * * * cd /opt/licitme-equilibra/licitme-equilibra && implantacao/backup.sh >> /var/log/equilibra-backup.log 2>&1
```

- A cópia é o banco inteiro (`pg_dump`), com os documentos **cifrados**. Ela contém dados
  pessoais: guarde em local de acesso restrito e leve uma via para fora do servidor.
- A `FERNET_KEY` **não** está na cópia. Guarde-a separada. Cópia sem chave não abre documento.
- `MANTER_DIAS` (padrão 30) apaga as cópias antigas. A exclusão de 12 meses da LGPD só é
  efetiva se as cópias antigas também forem apagadas — não guarde cópias além da política.
- Teste a restauração de tempos em tempos, num servidor à parte:

```bash
docker compose stop web worker agendador
implantacao/restaurar.sh implantacao/copias/equilibra-AAAAMMDD-HHMMSS.dump   # pede para digitar RESTAURAR
docker compose up -d
```

## 9. Atualizar o sistema

```bash
git pull
implantacao/backup.sh
docker compose up -d --build     # reconstrói a imagem e aplica as migrações novas
docker compose exec web python -m app.cli verificar
```

Trocar a `FERNET_KEY`: `FERNET_KEY=nova,antiga` (os documentos antigos continuam abrindo).

## 10. Segurança: o que o pacote faz e o que fica com a LICITME

**Faz:** HTTPS com certificado automático e HSTS; cookie de sessão `Secure`; contêiner da
aplicação sem root; banco e Redis sem porta publicada (só a rede interna do Compose);
documentos cifrados em repouso; log de eventos somente inserção, na aplicação e no banco
(migração 0007).

**Fica com a LICITME:**

- firewall do servidor (só 80, 443 e o SSH de quem administra) e atualizações do sistema;
- guarda da `FERNET_KEY`, do `.env` e das cópias de segurança;
- o login ainda **não** limita tentativas nem tem segundo fator: restrinja o acesso ao painel
  por rede (VPN ou lista de IPs no firewall) enquanto isso não existir;
- neste pacote a aplicação usa o usuário dono do banco. Os gatilhos do log barram comandos
  comuns, mas o dono da tabela consegue desligá-los; separar um usuário só de leitura e
  escrita para a aplicação é um endurecimento possível, não feito aqui;
- o termo de confidencialidade com o cliente e as condições de retenção da conta de IA.

## 11. Sem Docker

Também roda direto no servidor: Python 3.12+, PostgreSQL 16, Redis, Tesseract com português e
as bibliotecas do WeasyPrint (lista em `.env.example`). Os processos são os mesmos do Compose:

```bash
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers   # atrás de um proxy com HTTPS
rq worker equilibra --url $REDIS_URL
python -m app.cli agendador
```
