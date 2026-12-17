# PROMPT-SIIS-CUTIAS-360-CLAUDE-CODE
## Roteiro-mestre para construir o SIIS Cutias 360 no Claude Code

**Projeto:** SIIS Cutias 360 – Sistema Integrado de Inteligência em Saúde
**Cliente:** Secretaria Municipal de Saúde de Cutias – AP (IBGE 1600212 · 4.461 hab. no Censo 2022 · 2.179 km²)
**Responsável:** Prof. Dr. Patrício Almeida – Epidemiologista · Gerente de Projetos – LICITME
**Documento-base:** "SIIS Cutias 360 – Concepção e Arquitetura" (v1.0, dez/2026)
**Versão do roteiro:** 4.0 (plataforma modular, Motor de Inteligência, Inteligência Preditiva, Sala de Inteligência e Compras/Fornecedores)

---

## COMO USAR ESTE ROTEIRO

1. Crie uma pasta vazia chamada `siis-cutias-360` e abra o Claude Code dentro dela.
2. Copie este arquivo para a pasta com o nome `ROTEIRO.md`.
3. Cole no Claude Code o **PROMPT DE ARRANQUE** (seção final).
4. O Claude Code executa **uma etapa por vez**, testa, mostra o resultado e **espera o seu "OK, próxima etapa"**.
5. Se algo der errado, diga: *"Volte à Etapa X, corrija Y e rode os testes de novo."*

---

## PARTE A – CONTEXTO PARA O CLAUDE CODE

### A.1 O que é o sistema

O SIIS Cutias 360 lê os dados dos sistemas de saúde que o Ministério da Saúde disponibiliza ao município (e os sistemas da própria prefeitura), junta tudo em um único banco organizado pelo **cidadão**, pelo **território** e pela **equipe**, calcula indicadores, usa IA para explicar, prever e gerar relatórios, e entrega ao gestor uma **visão 360° da saúde municipal**.

Não é só um dashboard: é uma **inteligência orgânica** que segue o ciclo
**SENTIR → ENTENDER → PENSAR → AGIR → APRENDER**:

| Etapa | No sistema |
|---|---|
| Sentir | Conectores coletam dados todos os dias |
| Entender | Índice mestre do cidadão liga os registros (CNS/CPF), microárea e equipe |
| Pensar | Camada semântica calcula indicadores; IA explica, prevê e detecta anomalias |
| Agir | Alertas, listas nominais de busca ativa e planos de ação registrados |
| Aprender | O sistema mede se a ação melhorou o indicador e reajusta as recomendações |

### A.2 Regras inegociáveis

1. **Fonte oficial primeiro.** O SIIS NÃO substitui o PEC nem os sistemas nacionais. Só lê.
2. **Somente leitura nas bases de origem.** Conexão ao banco do PEC apenas com usuário *read-only*. Nunca escrever, alterar ou apagar nada nas origens.
3. **Nada de burlar acesso.** Proibido automatizar login com captcha, raspar telas protegidas ou contornar regras de acesso dos sistemas do MS. Onde não houver API ou dado aberto, usar **importação de arquivo exportado pelo próprio gestor** (pasta de entrada / upload).
4. **Um número, uma fórmula.** Todo indicador vem de uma ficha técnica (YAML) com fonte, fórmula, periodicidade e meta. Nenhuma tela calcula indicador "por conta própria".
5. **Rastreabilidade.** Todo dado guarda `fonte`, `arquivo_origem`, `data_extracao` e `hash`. Todo número na tela permite ver de onde veio.
6. **LGPD (Lei 13.709/2018).** Dados de saúde são sensíveis: perfis de acesso, log de todo acesso a dado nominal, criptografia, e **a IA externa só recebe dados agregados ou pseudonimizados** – nunca nome, CPF, CNS ou endereço.
7. **IA sugere, humano decide.** Todo texto da IA mostra a fonte dos números e fica como *rascunho* até revisão humana.
8. **Custo zero ou quase zero.** Somente software livre e camadas gratuitas. A IA paga (API) é **opcional**: o sistema precisa funcionar sem ela, com textos por modelo (template).
9. **Funciona com internet fraca.** Frontend PWA leve, com cache offline e sincronização posterior.
10. **Linguagem simples.** Telas e relatórios em português claro, para gestores e equipes que não são da área de informática.
11. **Parâmetros, não código fixo.** Regras do cofinanciamento da APS, metas e limites ficam em tabelas/arquivos de parâmetro editáveis, porque mudam com frequência.
12. **Dados sintéticos para desenvolver.** Enquanto não houver acesso às bases reais, usar um gerador de dados fictícios do tamanho de Cutias. Os dados sintéticos nunca se misturam com os reais (banco/schema separado e marca visual "DEMONSTRAÇÃO").

### A.3 Pilha tecnológica

| Camada | Tecnologia |
|---|---|
| Linguagem backend/ETL | Python 3.11+ |
| Banco | PostgreSQL 16 + PostGIS (Docker local; em produção, servidor da prefeitura ou nuvem nacional) |
| ETL e agendamento | Python + APScheduler (ou cron); pacotes `pandas`, `sqlalchemy`, `psycopg`, `pyreaddbc`/`pysus` para arquivos .dbc do DATASUS, `dbfread` para DBF |
| API | FastAPI + Pydantic + JWT; Alembic para migrações |
| Frontend | React + Vite + TypeScript, PWA (vite-plugin-pwa), Tailwind, Recharts, Leaflet (mapas) |
| IA – previsão | `statsmodels`/`prophet` (séries), `scikit-learn` (risco e anomalias) |
| IA – linguagem | Provedor configurável por `.env` (ex.: API da Anthropic). Sem chave → modo template |
| Relatórios | `python-docx` (Word) e `weasyprint` ou `reportlab` (PDF) |
| Testes | `pytest` (backend), `vitest` (frontend) |
| Infra | `docker-compose` (banco, api, web, worker) |

### A.4 Estrutura de pastas esperada

```
siis-cutias-360/
├── CLAUDE.md                 # regras do projeto (criado na Etapa 0)
├── ROTEIRO.md                # este arquivo
├── docker-compose.yml
├── .env.example
├── docs/                     # manual, dicionário de dados, decisões
├── parametros/
│   ├── indicadores/*.yaml    # fichas técnicas dos indicadores
│   ├── cofinanciamento_aps.yaml
│   └── municipio.yaml        # dados de Cutias (IBGE, unidades, equipes)
├── entrada/                  # arquivos exportados pelo gestor (SINAN, SIVEP etc.)
│   └── processados/
├── backend/
│   ├── app/                  # FastAPI (rotas, auth, serviços)
│   ├── etl/
│   │   ├── conectores/       # um arquivo por sistema
│   │   ├── transformacoes/   # bronze → prata → ouro
│   │   └── agendador.py
│   ├── ia/                   # assistente, resumos, previsões, anomalias
│   ├── relatorios/           # RDQA, RAG, PAS, notas técnicas (docx/pdf)
│   ├── sintetico/            # gerador de dados fictícios
│   └── tests/
└── frontend/
    └── src/ (paginas/, componentes/, servicos/)
```

---

## PARTE B – ETAPAS DE CONSTRUÇÃO

> Em cada etapa: (1) explicar em 3 linhas o que vai fazer, (2) construir, (3) rodar testes, (4) mostrar o resultado e os **critérios de aceite** marcados, (5) esperar OK.

### ETAPA 0 – Preparação do projeto
- Criar a estrutura de pastas da A.4, `git init`, `.gitignore` (inclui `.env`, `entrada/`, dumps de banco).
- Criar o `CLAUDE.md` com as 12 regras inegociáveis (A.2) e a pilha (A.3).
- `docker-compose.yml` com `db` (postgis), `api`, `worker` (ETL) e `web`.
- `.env.example` com: `DATABASE_URL`, `PEC_DB_URL` (read-only), `JWT_SECRET`, `IA_PROVEDOR`, `IA_CHAVE`, `MODO_DEMO=true`.
- `parametros/municipio.yaml`: nome, código IBGE 1600212, UF AP, população 2022 = 4461, área 2179,114 km².

**Aceite:** `docker compose up` sobe os 4 serviços; `GET /saude` da API responde `ok`.

### ETAPA 1 – Banco de dados e modelo único da saúde
Criar com Alembic os schemas:

- `bronze` – cópia fiel do dado de origem (uma tabela por fonte), com `fonte`, `arquivo_origem`, `data_extracao`, `hash_linha`.
- `prata` – dado limpo e padronizado:
  - `cidadao` (id interno, cns, cpf_hash, nome, data_nasc, sexo, nome_mae, raça/cor, microarea_id, equipe_id, situacao_cadastro, ultima_atualizacao)
  - `territorio_microarea`, `domicilio` (com geometria PostGIS quando houver)
  - `unidade` (CNES), `equipe` (INE, tipo eSF/eAP/eSB/eMulti), `profissional` (CNS, CBO, carga horária)
  - `atendimento`, `procedimento`, `vacinacao`, `visita_domiciliar`, `condicao_cronica`, `gestacao`
  - `notificacao` (SINAN), `malaria_notificacao` (SIVEP), `obito` (SIM), `nascido_vivo` (SINASC)
  - `producao_ambulatorial` (SIA), `internacao` (SIH), `regulacao_fila`
  - `estoque_movimento`, `medicamento`
  - `receita_despesa` (SIOPS/contábil), `repasse` (FNS), `folha`, `frota_viagem`, `contrato`
  - `instrumento_planejamento` (PMS, PAS, metas, RDQA, RAG)
- `ouro` – tabelas e views de indicadores prontos por período × equipe × unidade × microárea.
- `governanca` – `usuario`, `perfil`, `log_acesso`, `log_ia`, `alerta`, `plano_acao`, `execucao_etl`.
- CPF guardado **apenas como hash** (SHA-256 com sal) em `prata`; nomes visíveis só para perfis autorizados.

**Aceite:** migrações sobem do zero; diagrama ER gerado em `docs/modelo_dados.md`.

### ETAPA 2 – Gerador de dados sintéticos (modo demonstração)
- Script `backend/sintetico/gerar.py` que cria Cutias fictícia: ~4.500 cidadãos, ~1.300 domicílios, 2–3 UBS, eSF urbanas e ribeirinhas/rurais, microáreas, ACS, 24 meses de atendimentos, vacinas, gestantes, hipertensos/diabéticos, notificações (incluindo malária com sazonalidade), óbitos, nascimentos, estoque, folha, frota, receitas/despesas e repasses.
- Incluir de propósito **problemas reais** para a IA encontrar: cadastros duplicados, CNS inválido, gestantes sem consulta, queda vacinal, aumento de malária, medicamento perto de vencer, gasto de combustível fora do padrão.
- Tudo no schema/banco de demonstração, com marca `DEMONSTRAÇÃO`.

**Aceite:** comando `python -m sintetico.gerar` popula o banco em menos de 2 minutos; relatório de contagens.

### ETAPA 3 – Conector PEC e-SUS APS (leitura somente)
- Conectar ao PostgreSQL da instalação municipal do PEC com usuário *read-only* (`PEC_DB_URL`).
- **Não presumir nomes de tabelas:** primeiro rodar um *descobridor* que lista o esquema (`information_schema`) e gera `docs/mapa_pec.md`. O PEC costuma ter tabelas de fatos `tb_fat_*` e dimensões `tb_dim_*` (cadastro individual, domiciliar, atendimento individual, odontológico, procedimentos, vacinação, visita domiciliar); confirmar na versão instalada antes de mapear.
- Extração incremental noturna (por data de atualização), carga no `bronze`, transformação para `prata`.
- Plano B: importação de arquivos exportados pelo PEC, se o município não liberar a conexão.

**Aceite:** com o banco de teste, extração incremental não duplica registros; falha de conexão gera alerta em `execucao_etl` sem derrubar o sistema.

### ETAPA 4 – Conectores de dados públicos (DATASUS e IBGE)
- CNES, SIM, SINASC, SIA (PA) e SIH (RD) a partir dos arquivos públicos do DATASUS (.dbc), filtrando **município de residência = 160021** (código de 6 dígitos usado pelo DATASUS) e, quando fizer sentido, município de atendimento.
- IBGE: população e estimativas; malha municipal.
- SIGTAP: tabela de procedimentos e valores.
- Cache local dos arquivos baixados e registro da competência carregada.

**Aceite:** carga de uma competência de cada fonte; contagem conferida com o TabNet (anotar no relatório de teste).

### ETAPA 5 – Conectores por arquivo (importação assistida)
Para sistemas sem API aberta ao município, criar **importadores com validação de layout**, usando a pasta `entrada/` e uma tela de upload:

| Fonte | Arquivo esperado |
|---|---|
| SINAN | Exportação DBF/CSV da base municipal/estadual |
| SIVEP-Malária | Exportação da base (DBF/CSV) |
| SIAPS (antigo SISAB) | Relatórios de produção/validação e indicadores |
| e-Gestor AB | Relatórios de credenciamento, homologação e repasses |
| SI-PNI / doses | Relatórios de doses e coberturas |
| SISREG | Relatório de fila do perfil municipal |
| Hórus / BNAFAR | Exportação de estoque e movimentação |
| SIOPS | Demonstrativos e declaração |
| DigiSUS Gestor – Módulo Planejamento | PMS, PAS, metas, RDQA, RAG |
| FNS / InvestSUS | Consulta de repasses (CSV) |
| Prefeitura | Folha, almoxarifado, contratos, contabilidade (CSV/XLSX) |

- Cada importador: detecta o layout, valida colunas obrigatórias, mostra prévia, carrega no `bronze`, move o arquivo para `entrada/processados/` e registra o resultado.
- Layout desconhecido → mensagem clara ao usuário, sem quebrar.

**Aceite:** importar um arquivo de exemplo de cada fonte (gerar exemplos sintéticos com o mesmo layout); erro de layout tratado.

### ETAPA 6 – Índice mestre do cidadão e Qualidade dos Dados
- Ligação de registros entre fontes: CNS → CPF (hash) → nome normalizado + data de nascimento + nome da mãe (similaridade, com limiar configurável).
- Pares duvidosos vão para fila de revisão humana; nunca fundir automaticamente abaixo do limiar.
- **Módulo M9 – Qualidade dos Dados:** CNS inválido (validação do dígito), duplicidades, cidadão sem microárea, cadastro desatualizado (> 2 anos ou o prazo definido em parâmetro), produção não enviada/rejeitada, profissional no CNES sem produção.
- Nota de qualidade por equipe (0–100), mensal.

**Aceite:** no banco sintético, o sistema encontra os duplicados e CNS inválidos plantados na Etapa 2.

### ETAPA 7 – Camada semântica (fichas de indicadores)
- Cada indicador em `parametros/indicadores/<codigo>.yaml`:
  ```yaml
  codigo: APS_PRENATAL_6CONS
  nome: Gestantes com 6 ou mais consultas de pré-natal
  dimensao: Cuidado e qualidade
  fonte: [PEC]
  numerador: "..."     # SQL ou expressão sobre o schema prata
  denominador: "..."
  periodicidade: quadrimestral
  nivel: [municipio, equipe, unidade, microarea]
  meta: {valor: 0.0, origem: "parametros/cofinanciamento_aps.yaml"}
  polaridade: maior_melhor
  explicacao_simples: "..."
  ```
- Motor que lê as fichas, calcula e grava em `ouro`.
- Começar com ~30 indicadores das dimensões: acesso e cobertura; cuidado e qualidade; vigilância; rede e regulação; recursos; pessoas; gestão e controle social.
- **As metas e fórmulas oficiais do cofinanciamento devem ser preenchidas pelo responsável a partir da norma vigente** (Portaria GM/MS 3.493/2024 e alterações). Deixar campos marcados `CONFERIR_NORMA` e não inventar valores.

**Aceite:** recalcular todos os indicadores do banco sintético em menos de 1 minuto; cada valor exibe sua ficha.

### ETAPA 8 – API, autenticação, perfis e LGPD
- FastAPI com JWT; senha forte + segundo fator (TOTP) opcional; previsão de login gov.br no futuro.
- Perfis: `gestor`, `coord_aps`, `vigilancia`, `farmacia`, `planejamento`, `equipe` (só sua equipe), `conselho` (só agregados), `admin_ti`, `publico` (portal de transparência).
- Todo acesso a dado nominal grava `log_acesso` (quem, quando, o quê, por quê).
- Rotas: indicadores, séries, mapas, listas nominais, alertas, cruzamentos, planos de ação, importação, central de relatórios, sala de inteligência.
- Documentação automática em `/docs`.

**Aceite:** testes provando que `conselho` não vê nome/CNS e que `equipe` só vê a própria equipe.

### ETAPA 9 – Frontend PWA: Painel 360 e módulos
Telas (simples, semáforo verde/amarelo/vermelho, explicação em cada gráfico):

1. **M1 – Painel 360:** cartões de população cadastrada, cobertura, atendimentos, cofinanciamento, alertas de vigilância, estoque crítico, execução orçamentária, pendências de prestação de contas + "Resumo da semana" (IA).
2. **M2 – Território e Vigilância:** mapa (Leaflet) de microáreas, domicílios, UBS; casos por agravo; diagrama de controle; cobertura vacinal e lista de faltosos.
3. **M3 – Financiamento da APS:** prévia por equipe e simulador (Etapa 10).
4. **M4 – Farmácia e Logística:** estoque, validade, ruptura, sugestão de compra.
5. **M5 – Pessoas e Produtividade:** CNES × produção × folha.
6. **M6 – Custos e Eficiência:** custo por atendimento, frota/TFD, gastos fora do padrão.
7. **M7 – Planejamento e Prestação de Contas:** metas da PAS, prazos de RDQA/RAG, aplicação em saúde (%), geração de minutas.
8. **Central de Relatórios:** lista de relatórios, boletins e mapas gerados, com filtro por período e botão de gerar sob demanda (Word/PDF).
8b. **M8 – Sala de Inteligência Integrada:** modo telão (tela cheia, fonte grande, rotação automática de painéis), pauta da reunião semanal, plano de ação e registro de decisões.
9. **M9 – Qualidade dos Dados.**
10. **Importar dados**, **Alertas e Planos de Ação**, **Administração**.

- Modo offline (cache das últimas consultas) e aviso de "dados de [data]".
- Faixa fixa "DEMONSTRAÇÃO" quando `MODO_DEMO=true`.

**Aceite:** navegação completa no celular (tela de 380 px) e no computador; Lighthouse PWA aprovado.

### ETAPA 10 – Módulo de Financiamento da APS (M3)
- Ler `parametros/cofinanciamento_aps.yaml` com os componentes (fixo; vínculo e acompanhamento territorial; qualidade; demais incentivos), indicadores, metas, faixas de classificação e valores por tipo de equipe — **tudo marcado para conferência com a norma vigente**.
- Prévia por equipe antes do fechamento do período, com tendência.
- Simulador: "se a equipe X atingir a meta Y, quanto o município deixa de perder".
- Conciliação: repasse esperado × repasse recebido (FNS).
- Lista do que fazer: cadastros a corrigir, pessoas a buscar, produção a validar.

**Aceite:** alterar um valor no YAML muda o cálculo sem mexer em código.

### ETAPA 11 – Motor de Inteligência Integrada e Central de Relatórios (parte da BASE)
Não existe "módulo de IA". A inteligência é transversal: está na Base e serve a todos os módulos ativos. Pasta `backend/inteligencia/`:

1. **Motor de cruzamentos:** cada cruzamento é um arquivo `parametros/cruzamentos/<codigo>.yaml` com: fontes, chaves de ligação (cidadão, microárea, localidade, equipe, período), regra, saída (alerta, lista, mapa ou indicador) e módulos exigidos. O motor só executa cruzamentos cujos módulos estão ativos. Começar com: malária × visitas ACS × estoque de antimaláricos; gestantes × consultas × fila SISREG; indicadores do cofinanciamento × produção por equipe; vacinação × território; óbitos/internações evitáveis × acompanhamento APS; custo × produção × pessoal; metas da PAS × resultados.
2. **Inteligência preditiva e apoio à decisão** (`backend/inteligencia/preditiva/`):
   - Previsões com faixa de incerteza (3–12 meses): atendimentos, casos por localidade (com sazonalidade de chuvas), indicadores do cofinanciamento no fechamento, consumo por item, despesas e combustível, receitas/despesas/saldos do Fundo Municipal de Saúde, vencimento de contratos e atas.
   - **Recomendação padronizada** (`governanca.recomendacao`): situação · o que acontece se nada for feito · opções (2 a 4) com custo, prazo e efeito estimados · opção recomendada · fontes. O gestor escolhe; a escolha vira item do plano de ação.
   - **Simulador de cenários** ("e se?"): alterar parâmetros (ex.: comprar 3 ou 6 meses, contratar mais um profissional, abrir horário estendido) e ver o impacto estimado em custo e indicadores.
   - **Compras antecipadas:** por item, consumo previsto, estoque de segurança e ponto de pedido considerando o tempo de licitação ou adesão a ata (parâmetro por modalidade); gera o Plano de Compras Antecipadas e a base do Plano de Contratações Anual (Lei 14.133/2021).
   - **Contas em ordem:** projeção mensal do FMS por conta/bloco, alerta de recurso parado acima de X dias, projeção do percentual de aplicação em saúde até dezembro (meta 15%).
   - Validação: back-test mensal dos modelos (erro médio registrado e exibido); previsões sempre mostradas como faixa, nunca como número exato.
3. **Anomalias e alertas:** diagrama de controle (média ± 2 DP ou quartis) para agravos, com destaque para malária; anomalias em despesas, combustível e horas extras. Alertas priorizados por impacto.
4. **Estratificação de risco:** pontuação simples e explicável para crônicos, gestantes e crianças.
5. **Central de Relatórios, Boletins e Mapas** (`backend/relatorios/`), no padrão de documento oficial (capa institucional, texto justificado, tabelas e mapas com fonte e data, marca "MINUTA – REVISAR"):
   - Plano de Compras Antecipadas (M3+M9) · Projeção Financeira do FMS (M6) · Relatório de Fornecedores e Contratos (M9) · Cenários de decisão (sob demanda)
   - Resumo do Gestor (semanal, 1 página) · Relatório Gerencial (mensal) · Mapas temáticos (Leaflet + exportação PNG/PDF) · Boletim Epidemiológico (M1) · Relatório do Financiamento (M2) · Estoque (M3) · Custos e TFD (M5) · Minutas de RDQA/RAG/PAS (M6) · Nota técnica sob demanda · Painel público de transparência (só agregados).
   - Agendador gera os periódicos automaticamente e avisa os destinatários.
6. **Textos:** gerados por template; um provedor de linguagem (opcional, por `.env`) apenas melhora a redação, recebendo **só dados agregados**. Todo uso grava `log_ia`.

**Aceite:** no banco sintético o motor detecta o aumento de malária cruzado com estoque baixo de antimalárico, a queda vacinal por microárea e o combustível fora do padrão; o Resumo do Gestor, o Boletim e o RDQA de demonstração saem em .docx abrindo sem erro; com um módulo desligado, seus cruzamentos e relatórios não aparecem.

### ETAPA 11-B – M8 Sala de Inteligência Integrada
- Modo telão: tela cheia, fonte grande, rotação de painéis (mapa integrado, indicadores-chave, alertas da semana, metas da PAS, plano de ação).
- Reunião semanal: pauta gerada automaticamente (alertas novos, o que mudou desde a última reunião, ações vencidas).
- Plano de ação: responsável, prazo, situação e verificação automática se o indicador melhorou.
- Registro de decisões (ata simples exportável em Word).
- Modo sala de situação para emergências (surto, enchente, desabastecimento) com painel dedicado.
- Acesso remoto (PWA) para equipes nas comunidades.


### ETAPA 11-C – M9 Compras, Contratos e Fornecedores
- Conectores: sistema de compras/contratos municipal (importação), contabilidade, **PNCP** (API pública de contratações), **Compras.gov.br / Painel de Preços** (dados abertos), **Banco de Preços em Saúde – BPS** (importação de consulta), **Portal da Transparência – CEIS/CNEP** (API com chave gratuita, guardada no `.env`).
- Ficha única do fornecedor: contratos, atas, empenhos e pagamentos, entregas (no prazo, atrasadas, parciais), ocorrências, sanções.
- Preço praticado × referência (mediana PNCP/BPS do mesmo item, unidade e período), com alerta de sobrepreço acima de limite configurável.
- Contratos e atas: vigência, saldo, aditivos, alerta 120/90/60 dias antes do vencimento.
- Nota de desempenho do fornecedor (pontualidade, completude, preço, ocorrências) — fórmula em `parametros/fornecedor_score.yaml`.
- Concentração de gastos por fornecedor e por item.

**Aceite:** com dados sintéticos, o sistema aponta o item comprado acima da referência, o contrato que vence em 90 dias e o fornecedor cujos atrasos coincidem com a falta no estoque.

### ETAPA 12 – Ciclo "Agir e Aprender", implantação e entrega
- **Alertas → Plano de ação:** cada alerta pode virar plano (responsável, prazo, ação); o sistema acompanha o indicador depois e marca "funcionou / não funcionou".
- **Agendador:** ETL diário (noite), indicadores após cada carga, resumo semanal, verificação de prazos (RDQA quadrimestral, RAG anual, audiência pública da LC 141/2012).
- **Backup** diário do banco com teste de restauração documentado.
- **Testes:** cobertura mínima de 70% no backend; teste ponta a ponta do fluxo importar → calcular → alertar → relatório.
- **Documentação** em `docs/`: manual do gestor (linguagem simples), manual técnico, dicionário de dados, guia de instalação no servidor da prefeitura, guia de LGPD (bases legais, perfis, encarregado), checklist de virada do modo demo para dados reais.
- **Implantação:** script de instalação; `MODO_DEMO=false` só depois do checklist assinado.

**Aceite:** instalação do zero em máquina limpa seguindo só o guia; checklist de entrega completo.

---

## PARTE C – CHECKLIST DE VIRADA PARA DADOS REAIS

- [ ] Ato da Secretaria autorizando o tratamento de dados para fins de gestão
- [ ] Encarregado de dados (LGPD) designado
- [ ] Usuário *read-only* criado no banco do PEC pela TI municipal
- [ ] Credenciais do gestor nos sistemas nacionais em posse da Secretaria (nunca no código)
- [ ] Parâmetros do cofinanciamento conferidos com a norma vigente
- [ ] Perfis de usuários criados e termos de confidencialidade assinados
- [ ] Backup testado
- [ ] Dados sintéticos removidos do ambiente de produção

---

## PARTE D – PLATAFORMA MODULAR (LICENCIAMENTO POR MÓDULO)

> Esta parte vale para TODAS as etapas. O sistema é vendido por módulos: o município contrata a **Plataforma Base** e escolhe os módulos que quiser. Construa tudo já preparado para isso.

### D.1 Catálogo

| Código | Módulo | Conectores próprios | Requer |
|---|---|---|---|
| BASE | Plataforma Base (obrigatória) | PEC, CNES, IBGE | — |
| M1 | Vigilância em Saúde | SINAN, SIVEP-Malária, SIM, SINASC, SI-PNI/RNDS | BASE |
| M2 | Financiamento da APS | SIAPS, e-Gestor AB, FNS | BASE |
| M3 | Assistência Farmacêutica e Logística | Hórus/BNAFAR, almoxarifado | BASE |
| M4 | Pessoas e Produtividade | Folha municipal | BASE |
| M5 | Custos, Frota e TFD | Contabilidade, contratos, frota | BASE |
| M6 | Planejamento e Prestação de Contas | SIOPS, DigiSUS Gestor (DGMP), FNS | BASE (recomenda M2, M8) |
| M7 | Regulação e Rede de Atenção | SISREG, SIA, SIH, SIGTAP | BASE |
| M8 | Sala de Inteligência Integrada | — (usa e cruza os dados dos módulos ativos) | BASE |
| M9 | Compras, Contratos e Fornecedores | Compras/contratos municipais, PNCP, Painel de Preços, BPS, CEIS/CNEP | BASE (recomenda M3, M5) |

A Base inclui: lago de dados, cadastro único do cidadão, Painel 360 geral da APS, Qualidade dos Dados, perfis/LGPD, PWA offline, **Motor de Inteligência Integrada** (cruzamentos, alertas), **Inteligência Preditiva e Apoio à Decisão** (previsões, cenários, recomendações) e **Central de Relatórios, Boletins e Mapas**.

### D.2 Regras de construção modular

1. **Cada módulo é um pacote** em `backend/modulos/<codigo>/` com: `manifest.yaml` (código, nome, versão, dependências, conectores, indicadores, rotas, telas, regras de alerta), `conectores/`, `indicadores/*.yaml`, `rotas.py`, `alertas.py`, `cruzamentos/*.yaml`, `relatorios/`; e no frontend `frontend/src/modulos/<codigo>/`.
2. **Registro de módulos:** um `registry` carrega os manifestos ao iniciar; a tabela `governanca.licenca` guarda `municipio`, `modulo`, `ativo`, `inicio`, `fim`, `assinatura` (HMAC com chave do fornecedor, para impedir ativação indevida).
3. **Módulo inativo = invisível e desligado:** não aparece no menu nem no Painel 360, suas rotas respondem 403 com a mensagem "Módulo não contratado", seus conectores não rodam e o Motor de Inteligência ignora seus cruzamentos e relatórios.
4. **Dados compartilhados:** todos os módulos leem e escrevem no mesmo modelo único (schemas `prata` e `ouro`). Um módulo novo NUNCA duplica tabelas da Base.
5. **Ativar depois não perde histórico:** ao ativar um módulo, rodar a carga histórica dos seus conectores (padrão: 24 meses).
6. **Dependências checadas:** o registry recusa ativar um módulo sem os pré-requisitos.
7. **Painel 360 dinâmico:** os cartões do painel vêm dos manifestos dos módulos ativos.
8. **Vitrine:** tela "Módulos" mostrando os ativos e os disponíveis (com descrição), para o gestor conhecer o que pode contratar — sem preços no sistema.
9. **Modo demonstração:** com `MODO_DEMO=true`, todos os módulos podem ser ligados para apresentação, com a faixa "DEMONSTRAÇÃO".

### D.3 Ordem de construção recomendada

Etapas 0 a 8 constroem a **BASE** e a infraestrutura de módulos. Depois, cada módulo vira uma etapa própria, nesta ordem: **M2 → M1 → M6 → M8 → M3 → M9 → M5 → M4 → M7** (a Etapa 10 do roteiro é o M2; a Etapa 11 é o Motor de Inteligência da Base e a 11-B é o M8 e a 11-C é o M9).

**Aceite da Parte D:** testes provando que (a) um módulo desligado some do menu, do painel e da API; (b) ativar M1 depois da Base carrega o histórico sem duplicar cidadãos; (c) ao ativar M3 com M1 já ativo, o cruzamento malária × estoque passa a rodar sozinho.

---

## PROMPT DE ARRANQUE (cole no Claude Code)

```
Você vai construir o SIIS Cutias 360, um sistema integrado de inteligência em saúde
para a Secretaria Municipal de Saúde de Cutias – AP. Leia o arquivo ROTEIRO.md
inteiro antes de começar.

Regras:
1. Siga as 12 regras inegociáveis da seção A.2 o tempo todo.
2. O sistema é MODULAR: siga a PARTE D (licenciamento por módulo) em todas as etapas.
   Execute UMA etapa por vez, começando pela Etapa 0.
3. Em cada etapa: explique em 3 linhas o que vai fazer, construa, rode os testes,
   mostre os critérios de aceite marcados e PARE esperando meu "OK, próxima etapa".
4. Nunca invente metas, valores ou fórmulas oficiais do Ministério da Saúde:
   deixe marcados como CONFERIR_NORMA.
5. Nunca presuma nomes de tabelas do PEC: descubra o esquema primeiro.
6. Use apenas software livre; a IA paga é opcional e o sistema deve funcionar sem ela.
7. Responda e documente sempre em português do Brasil, em linguagem simples.

Comece agora pela Etapa 0.
```

---
*LICITME · Prof. Dr. Patrício Almeida · Macapá – AP · dezembro de 2026*
