# Instalação no servidor da Prefeitura

Este guia é para a TI municipal. Ele foi seguido do zero, em uma máquina limpa com Docker, para subir o SIIS em modo demonstração.

## 1. O que é preciso

| Item | Mínimo | Observação |
|---|---|---|
| Sistema | Linux (Ubuntu 22.04 ou mais novo) ou Windows com Docker Desktop | |
| Memória | 2 GB | 4 GB com folga |
| Disco | 5 GB | Cresce com as cargas e os backups (14 cópias diárias) |
| Programas | Docker 24 ou mais novo, com o plugin `docker compose` | Software livre, sem custo |
| Rede | Acesso à internet só para instalar | O uso diário funciona na rede interna |

O sistema não precisa de licença paga de banco, de sistema operacional nem de IA.

## 2. Instalar

```bash
# 1. Copiar o código (git clone ou pendrive) e entrar na pasta
cd siis-cutias-360

# 2. Configuração
cp .env.example .env
# Edite o .env: troque JWT_SECRET e SAL_CPF por textos longos e aleatórios.
# Para gerar um:  python3 -c "import secrets; print(secrets.token_urlsafe(48))"

# 3. Pasta onde o gestor deixa os arquivos exportados
#    O contêiner roda com o usuário 1000; ele precisa poder mover os arquivos lidos.
mkdir -p entrada/processados
sudo chown -R 1000:1000 entrada

# 4. Montar e subir
docker compose up -d --build
```

A primeira montagem leva alguns minutos. Para conferir:

```bash
docker compose ps                       # api "healthy" e rotina "Up"
curl http://localhost:8000/api/saude    # {"status":"ok","modo_demo":true}
```

Abra `http://IP-DO-SERVIDOR:8000` no navegador. Na demonstração, a senha de todos os usuários é `demo`.

Para usar outra porta, mude `PORTA` no `.env`.

## 3. O que fica onde

| Onde | O que é | Precisa de backup? |
|---|---|---|
| Volume `banco` (`/app/dados/banco` no contêiner) | Os bancos (`demo.sqlite` e, depois da virada, `producao.sqlite`) e a pasta `backups/` | Sim, copie `backups/` para outro disco |
| `./entrada/` | Arquivos que o gestor deixa para importar | Não |
| `./entrada/processados/` | Arquivos já lidos | Sim, enquanto a política de retenção exigir. Contêm dados pessoais: acesso restrito |
| `.env` | Segredos e configuração | Sim, guarde em local seguro e fora do git |

## 4. Rotina automática

O serviço `rotina` faz, sem ninguém mandar:
- a cada `ROTINA_MINUTOS` (padrão 15), lê os arquivos da pasta `entrada/`. Cada arquivo é reconhecido, validado, carregado e movido para `entrada/processados/`. Um arquivo com problema não impede os outros; o erro aparece em *Sistema › Importar dados › Últimas importações*;
- uma vez por dia, faz o **backup** do banco e logo abre a cópia para conferir se ela está íntegra (teste de restauração). Mantém as últimas `BACKUP_MANTER` cópias (padrão 14).

Para rodar um ciclo na hora:

```bash
docker compose exec rotina python -m etl.rotina --uma-vez
```

Sem Docker, agende no cron do servidor:

```
*/15 * * * *  cd /opt/siis-cutias-360/backend && .venv/bin/python -m etl.rotina --uma-vez
```

## 5. Restaurar um backup

```bash
docker compose stop api rotina
docker compose run --rm --entrypoint sh api -c \
  "cp /app/dados/banco/backups/producao/siis-AAAAMMDD-HHMMSS-XXXXXX.sqlite /app/dados/banco/producao.sqlite"
docker compose start api rotina
```

No modo demonstração, troque `producao` por `demo` nos dois lugares. Teste a restauração pelo menos uma vez antes de usar dados reais. Esse teste é item do [checklist de virada](checklist_virada.md).

## 6. Atualizar para uma versão nova

```bash
git pull                     # ou copie a pasta nova por cima, mantendo o .env e a pasta entrada/
docker compose up -d --build
```

O banco fica no volume e não se perde na atualização.

## 7. Passar de demonstração para dados reais

Só depois do [checklist de virada](checklist_virada.md) assinado:
1. Mude `MODO_DEMO=false` no `.env`. O banco de produção é outro arquivo (`producao.sqlite`), com backups em outra pasta: os dados fictícios não vão junto.
2. Rode `docker compose up -d`.
3. Carregue os dados reais pela tela *Importar dados* ou pela pasta `entrada/`.

## 8. Problemas comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| Arquivo fica parado em `entrada/` e o histórico diz "não conseguiu mover o arquivo" | A pasta não pertence ao usuário 1000 | `sudo chown -R 1000:1000 entrada` |
| Tela "Não reconheci este arquivo" | O relatório exportado tem colunas diferentes do layout | Ajuste os sinônimos em `parametros/layouts_importacao.yaml` (vale na hora, sem reiniciar). Com Docker, monte a pasta `parametros/` como volume ou reconstrua a imagem |
| `api` não fica "healthy" | Porta ocupada ou `.env` com erro | `docker compose logs api` |
| Página abre, mas sem dados | Banco vazio em modo produção | Carregue os dados reais (item 7) |
