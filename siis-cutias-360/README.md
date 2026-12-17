# SIIS Cutias 360

Sistema Integrado de Inteligência em Saúde da Secretaria Municipal de Saúde de Cutias (AP).

O SIIS lê os dados que o Ministério da Saúde e a Prefeitura já produzem, junta tudo em um só lugar e mostra ao gestor, em português simples:
- o que está acontecendo;
- o que pede decisão nesta semana;
- se as decisões tomadas funcionaram.

Este repositório é o **MVP de demonstração**. Ele junta dois tipos de dado, sem nunca misturar os dois:
- **Dados públicos reais de Cutias**: IBGE, CNES, SISAB/e-Gestor, SINAN, SIM, SINASC, SIOPS/Siconfi, FNS e PNCP.
- **Dados fictícios**: listas nominais, estoque, frota, TFD, folha e planos. Aparecem sempre com a marca **DEMONSTRAÇÃO** ou "fictício".

O levantamento completo do que é real está em [`docs/dados_reais_disponiveis.md`](docs/dados_reais_disponiveis.md).

## Como rodar

### Opção 1: Docker (recomendado para o servidor da Prefeitura)

```bash
cp .env.example .env              # ajuste JWT_SECRET e SAL_CPF
mkdir -p entrada/processados && sudo chown -R 1000:1000 entrada
docker compose up -d --build
```

Depois:
1. Abra `http://localhost:8000`.
2. Entre com qualquer usuário da lista e a senha `demo`.

O compose sobe dois serviços:

| Serviço | O que faz |
|---|---|
| `api` | Telas e API, na porta 8000 |
| `rotina` | Lê a pasta `entrada/` a cada 15 minutos e faz o backup diário, com teste de restauração |

O guia completo está em [`docs/instalacao.md`](docs/instalacao.md).

### Opção 2: direto na máquina (desenvolvimento)

Requisitos: Python 3.11 ou mais novo e Node.js 20 ou mais novo.

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m sintetico.gerar                 # cria o banco de demonstração em dados/demo.sqlite
cd ../frontend && npm ci && npm run build # compila as telas em frontend/dist
cd ../backend && uvicorn app.main:app --port 8000
```

Para mexer nas telas com recarga automática, rode `npm run dev` em `frontend/`. Ele usa a API da porta 8000.

### Opção 3: versão de apresentação por link (sem servidor)

```bash
cd backend && python exportar_snapshot.py     # grava as respostas da API em frontend/public/snapshot
cd ../frontend && npm run build:estatico      # telas que leem o snapshot, sem API
```

A pasta `frontend/dist` pode então ser aberta em qualquer hospedagem estática. Nessa versão:
- a importação de arquivos roda no navegador e não grava nada;
- os planos criados ficam só no navegador de quem testou.

## Usuários de demonstração (senha `demo`)

| Usuário | Perfil | Vê nomes de pacientes? |
|---|---|---|
| `gestor` | Secretário(a) de Saúde | Sim |
| `coord_aps` | Coordenação da APS | Sim |
| `vigilancia` | Vigilância em Saúde | Sim |
| `equipe1`, `equipe2` | Equipe de Saúde da Família | Só os da própria equipe |
| `farmacia` | Assistência Farmacêutica | Não |
| `planejamento` | Planejamento | Não |
| `conselho` | Conselho Municipal de Saúde | Não, só totais |
| `ti` | Administração de TI | Não |

Toda abertura de lista com nomes fica registrada, com o motivo, em *Sistema › Acessos e cargas*.

## Módulos

O município contrata a Plataforma Base e escolhe os módulos. Um módulo desligado:
- some do menu e do Painel;
- tem as rotas da API respondendo 403;
- fica de fora do motor de alertas.

As licenças são assinadas: não dá para ativar um módulo editando o banco.

| Código | Módulo | Tela |
|---|---|---|
| BASE | Plataforma Base | Painel 360, Rede no mapa, Listas de cuidado, Qualidade dos dados, Importar dados, Relatórios |
| M1 | Vigilância em Saúde | Vigilância (com diagrama de controle dos agravos) |
| M2 | Financiamento da APS | Financiamento da APS |
| M3 | Assistência Farmacêutica | Farmácia |
| M4 | Pessoas e Produtividade | Equipes e produtividade |
| M5 | Custos, Frota e TFD | Custos, frota e TFD |
| M6 | Planejamento e Prestação de Contas | Planejamento e contas |
| M7 | Regulação e Rede de Atenção | Rede e regulação |
| M8 | Sala de Inteligência | Sala de inteligência |
| M9 | Compras, Contratos e Fornecedores | Compras e fornecedores |

## Onde fica cada coisa

```
backend/
  app/            API (FastAPI), configuração, segurança, banco, licenças
  etl/            leitura dos dados reais, importação de arquivos, rotina de fundo
  inteligencia/   indicadores, alertas (cruzamentos), previsões, custos, vigilância, planos
  modulos/        manifesto de cada módulo (BASE, M1 a M9)
  relatorios/     minutas em Word
  sintetico/      gerador dos dados fictícios e dos arquivos de exemplo
  tests/          testes de aceite (pytest)
frontend/         telas (React + Vite + Tailwind), instalável como aplicativo (PWA)
parametros/       TODOS os números ajustáveis: fichas de indicadores, cruzamentos,
                  layouts de importação, preços de exemplo, limites dos diagramas
dados/reais/      arquivos públicos baixados, cada pasta com FONTES.md
exemplos/         arquivos fictícios para testar a importação
entrada/          pasta onde o gestor deixa os arquivos exportados (não vai para o git)
docs/             manual do gestor, instalação, decisões, LGPD, checklist de virada
```

## Regras que o código segue

- **Só leitura.** O SIIS não altera nada nos sistemas de origem. Nada de login automatizado, captcha ou raspagem de tela.
- **Um número, uma fórmula.** Cada indicador tem uma ficha YAML em `parametros/indicadores/` com fórmula, fonte e meta. Nenhuma tela calcula por conta própria.
- **Rastreável.** Cada dado mostra a fonte, o arquivo, a data de extração e a impressão digital (SHA-256) do arquivo.
- **Meta oficial não se inventa.** O que depende de norma e não foi conferido aparece como `CONFERIR_NORMA`.
- **LGPD.**
  - Na importação, colunas de nome, CPF, CNS, endereço e telefone são apagadas.
  - A IA externa, se ligada, recebe só dados agregados.
- **Custo zero.** Só software livre; a IA paga é opcional e o sistema funciona sem ela.

## Testes

```bash
cd backend && python -m pytest -q                 # testes de aceite
cd frontend && npx tsc --noEmit && npm run build  # checagem de tipos e compilação
```

## Documentação

- [Manual do gestor](docs/manual_gestor.md): como usar, em linguagem simples.
- [Instalação no servidor da Prefeitura](docs/instalacao.md)
- [Decisões técnicas](docs/decisoes.md)
- [Guia de LGPD](docs/lgpd.md)
- [Checklist de virada para dados reais](docs/checklist_virada.md)
- [Dados reais disponíveis](docs/dados_reais_disponiveis.md)
- [Identidade visual](docs/identidade_visual.md)
- [Roteiro original](ROTEIRO.md)
