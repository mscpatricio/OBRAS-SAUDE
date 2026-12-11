# PROMPT-LICITME-EQUILIBRA-CLAUDE-CODE
## Roteiro-mestre para construir o EQUILIBRA·IA no Claude Code

> Cole este arquivo inteiro como primeira mensagem de uma sessão nova do Claude Code, numa pasta vazia chamada `licitme-equilibra`. Ele é autossuficiente: descreve o negócio, as regras de cálculo, a arquitetura, os prompts de IA, os testes e as fases de construção.

---

## 0. Missão e regras inegociáveis

Você vai construir o **EQUILIBRA·IA**, sistema **interno** da LICITME ADMTEC (Macapá-AP) que produz, para empresas contratadas pelo poder público, **dossiês de reequilíbrio econômico-financeiro prontos para protocolo** (repactuação, revisão, reajuste).

**Não é SaaS.** O cliente nunca acessa o sistema. Quem opera são os analistas da LICITME. O cliente envia documentos e recebe arquivos finais (PDF, XLSX, DOCX).

Regras que nenhum módulo pode quebrar:

1. **A IA nunca calcula.** Todo número sai do motor de cálculo em Python, com `Decimal`, testado. A IA só extrai dados de documentos, redige textos e confere coerência.
2. **A IA nunca inventa norma.** Toda citação legal, de acórdão ou de índice vem da **base curada** (tabela `normas` e `indices`). O redator recebe a lista permitida e é proibido de citar fora dela. O auditor reprova qualquer citação que não esteja na base.
3. **Revisão humana obrigatória.** Nenhum dossiê muda para `ENTREGUE` sem aprovação registrada de um analista (nome, registro CRC/Corecon, data e hora).
4. **Rastreabilidade.** Cada número da planilha final aponta para sua origem: documento + página + campo extraído, ou parâmetro da base curada, ou fórmula.
5. **Conflito de interesse bloqueia.** Antes de abrir um caso, o sistema checa o órgão contratante contra a lista de impedimentos da equipe. Se houver impedimento, o caso não abre.
6. **Prazo é o produto.** O pedido de reequilíbrio deve ser protocolado durante a vigência e **antes da prorrogação** (Lei 14.133/2021, art. 131, parágrafo único). O sistema calcula e exibe a data-limite de cada contrato em destaque.
7. **LGPD.** Folhas de pagamento têm dados pessoais. Criptografia em repouso, acesso por perfil, exclusão automática 12 meses após o encerramento do caso, chamadas à API de IA sem retenção para treino.

---

## 1. Contexto de negócio (o que o sistema precisa entregar)

| Código | Produto | Saída do sistema |
|---|---|---|
| P1 | Raio-X de Equilíbrio | Relatório PDF da carteira de contratos do cliente: instrumento cabível por contrato, acréscimo estimado, data-limite antes da prorrogação, prioridade |
| P2 | Dossiê de Repactuação | Planilha de custos nova (modelo IN SEGES 05/2017), quadro comparativo proposta × nova CCT, memória de cálculo, requerimento, checklist de anexos |
| P3 | Dossiê de Revisão 6x1 | Dimensionamento dos postos com folguistas da EC 141/2026, novo custo por posto, enquadramento (fato do príncipe), requerimento |
| P4 | Dossiê de Revisão Tributária | Carga tributária efetiva antes e depois de IBS/CBS (LC 214/2025, arts. 373 a 377), créditos, novo BDI, requerimento |
| P5 | Reajuste Expresso | Cálculo por índice, ofício de requerimento, minuta de apostilamento |
| P6 | Gestão Contínua | Relatório mensal da carteira com alertas de 90/60/30 dias e pleitos de reajuste |

Padrão de entrega de todo dossiê (pasta zip por caso):
- `01_Dossie_Protocolo.pdf` — PDF único, paginado, com sumário, requerimento, nota técnica, planilhas e anexos.
- `02_Planilha_Custos.xlsx` — editável, com fórmulas vivas e aba de memória de cálculo.
- `03_Requerimento.docx` — editável, para a empresa ajustar e assinar.
- `04_Resumo_Diretoria.pdf` — uma página: valor pedido, acréscimo mensal e anual, chance estimada, próximos prazos.

Identidade: LICITME ADMTEC — Licitações, contratos e reequilíbrio econômico-financeiro — Av. Silas Salgado, 3536, Santa Rita, Macapá-AP.

---

## 2. Stack

- **Python 3.12**, **FastAPI** (API interna), **SQLAlchemy 2** + **Alembic**.
- **PostgreSQL 16** em produção; **SQLite** em desenvolvimento.
- **Frontend interno:** Jinja2 + HTMX + Tailwind (sem build pesado). Telas para analistas, não para clientes.
- **Fila de tarefas:** RQ + Redis (extração e geração rodam em segundo plano).
- **IA:** API da Anthropic (SDK `anthropic`).
  - Extração estruturada e auditoria: `claude-sonnet-5-5`.
  - Redação da nota técnica e do requerimento: `claude-opus-5-5`.
  - Classificação rápida de documentos: `claude-haiku-5-5`.
  - Sempre com saída em JSON validada por **Pydantic**; em caso de JSON inválido, uma nova tentativa com a mensagem de erro, no máximo 2.
- **Documentos:** `pdfplumber` + `pytesseract` (OCR de PDF escaneado), `openpyxl` (XLSX com fórmulas), `python-docx` (DOCX), `weasyprint` (HTML → PDF), `pypdf` (junção e paginação).
- **Radar:** cliente HTTP `httpx` para a API pública de consulta do PNCP.
- **Testes:** `pytest`, cobertura mínima de 95% no pacote `motor/`.
- **Configuração:** `.env` com `ANTHROPIC_API_KEY`, `DATABASE_URL`, `REDIS_URL`, `FERNET_KEY`. Nunca versionar o `.env`.

---

## 3. Estrutura de pastas

```
licitme-equilibra/
├── app/
│   ├── main.py                 # FastAPI
│   ├── config.py
│   ├── db/ (models.py, session.py, migrations/)
│   ├── ingestao/               # M1
│   │   ├── classificador.py
│   │   ├── extrator.py
│   │   ├── schemas/ (contrato.py, planilha_proposta.py, cct.py, folha.py, nota_fiscal.py)
│   │   └── ocr.py
│   ├── motor/                  # M2 — só Python, sem IA
│   │   ├── planilha_in05.py
│   │   ├── repactuacao.py
│   │   ├── dimensionamento_6x1.py
│   │   ├── tributario.py
│   │   ├── reajuste.py
│   │   ├── prazos.py
│   │   └── estimativa_raiox.py
│   ├── redator/                # M3
│   │   ├── prompts/ (nota_tecnica.md, requerimento.md, resumo.md)
│   │   └── redator.py
│   ├── auditor/                # M4
│   │   ├── checagens.py        # determinísticas
│   │   └── auditor_ia.py
│   ├── entregaveis/            # M5
│   │   ├── templates/ (html e docx)
│   │   ├── xlsx.py, docx.py, pdf.py
│   │   └── pacote.py
│   ├── radar/                  # M6
│   │   ├── pncp.py
│   │   └── alertas.py
│   ├── painel/                 # M7 — telas internas
│   └── base_curada/            # M8 — seeds e manutenção
├── tests/
│   ├── motor/                  # casos numéricos fechados
│   └── fixtures/               # documentos fictícios
├── docs/ (METODO.md, NORMAS.md)
└── README.md
```

---

## 4. Modelo de dados (principais tabelas)

- `clientes` (id, razao_social, cnpj, porte, contato, whatsapp, email, regime_tributario, criado_em)
- `contratos` (id, cliente_id, orgao, esfera [federal/estadual/municipal], numero, processo, objeto, categoria [mao_obra_dedicada, saude, concessao, obra, fornecimento], valor_mensal, valor_global, data_assinatura, data_orcamento, inicio_vigencia, fim_vigencia, prorrogavel, indice_reajuste, data_base_cct, sindicato_laboral, id_pncp)
- `postos` (id, contrato_id, funcao, cbo, quantidade, jornada_semanal, escala [6x1, 5x2, 12x36, outra], dias_cobertura_semana, horas_cobertura_semana, salario_base, adicionais_json)
- `casos` (id, cliente_id, contrato_id, produto [P1..P6], status, analista_id, data_limite_protocolo, valor_pedido_mensal, valor_pedido_anual, valor_concedido_mensal, data_aditivo, criado_em)
- `documentos` (id, caso_id, tipo, arquivo_cifrado, hash_sha256, paginas, ocr, extraido_json, confianca)
- `campos_extraidos` (id, documento_id, campo, valor, pagina, trecho_origem, confianca, validado_por)
- `calculos` (id, caso_id, modulo, entrada_json, saida_json, versao_motor, criado_em)
- `textos` (id, caso_id, tipo [nota_tecnica, requerimento, resumo], conteudo_md, modelo_ia, prompt_hash, versao)
- `auditorias` (id, caso_id, tipo [deterministica, ia], resultado [aprovado, reprovado], achados_json)
- `aprovacoes` (id, caso_id, analista_id, registro_profissional, decisao, observacao, data_hora)
- `entregas` (id, caso_id, arquivos_json, enviado_em, canal)
- `cobrancas` (id, caso_id, tipo [fixo, exito, mensalidade], base_calculo, percentual, valor, parcelas, vencimentos_json, status)
- `impedimentos` (id, membro_equipe, orgao, motivo, inicio, fim) — conflito de interesse
- `normas` (id, codigo, dispositivo, texto_resumo, url_oficial, vigente_desde, vigente_ate, tags) — base curada
- `indices` (id, nome [IPCA, INPC, IGP-M, INCC, IST], competencia, valor_numero_indice, fonte)
- `ccts` (id, sindicato_laboral, sindicato_patronal, uf, municipio, categoria, data_base, vigencia, pisos_json, beneficios_json, arquivo, registro_mediador)
- `aliquotas_tributarias` (id, tributo [ISS, PIS, COFINS, CBS, IBS], ano, aliquota, municipio, observacao, fonte)
- `eventos` (log de auditoria: quem fez o quê e quando)

Status do caso: `RASCUNHO → AGUARDANDO_DOCUMENTOS → EXTRAINDO → VALIDACAO_CAMPOS → CALCULANDO → REDIGINDO → AUDITANDO → REVISAO_HUMANA → ENTREGUE → PROTOCOLADO → EM_DILIGENCIA → DEFERIDO | DEFERIDO_PARCIAL | INDEFERIDO → ADITIVO_PUBLICADO → EXITO_COBRADO`.

---

## 5. Módulos

### M1 · Ingestão e extração
1. Upload (painel) ou recepção por e-mail dedicado; arquivos cifrados com Fernet.
2. `classificador.py` (Haiku) identifica o tipo: contrato, aditivo, planilha da proposta, CCT, folha, escala, nota fiscal, edital, outro.
3. `ocr.py` aplica OCR quando o PDF não tem camada de texto.
4. `extrator.py` (Sonnet) preenche o schema Pydantic do tipo, **com página e trecho de origem para cada campo** e confiança de 0 a 1.
5. Campos com confiança abaixo de 0,85 vão para a tela **Validação de campos**, onde o analista confirma ou corrige lado a lado com o PDF.
6. Schemas mínimos:
   - Contrato: número, órgão, objeto, valor mensal e global, vigência, data do orçamento estimado, cláusula de reajuste (índice e periodicidade), cláusula de repactuação, matriz de riscos (se houver), cláusula de prorrogação.
   - Planilha da proposta: por posto — módulos 1 a 6 da IN 05/2017 (remuneração, encargos e benefícios, provisão para rescisão, custo de reposição do profissional ausente, insumos, custos indiretos, tributos e lucro), percentuais e valores.
   - CCT: sindicatos, data-base, vigência, pisos por função, adicionais, vale-alimentação, plano de saúde, outras verbas, cláusulas de jornada e escala.
   - Folha: por empregado — função, salário, adicionais, horas extras, jornada, escala, posto (dados pessoais mascarados após o vínculo ao posto).

### M2 · Motor de cálculo (Python puro, `Decimal`, arredondamento ROUND_HALF_UP com 2 casas só na saída)

**2.1 Planilha IN 05/2017** (`planilha_in05.py`)
- Recalcula os módulos 1 a 6 por posto a partir dos parâmetros. Percentuais de encargos, provisões e reposição vêm da planilha original do cliente (manter a proposta), salvo itens alterados por lei ou CCT.
- Saída: custo mensal por empregado, por posto e total do contrato, e a árvore de origem de cada célula.

**2.2 Repactuação** (`repactuacao.py`)
- Entrada: planilha vigente + CCT nova.
- Só variam os itens afetados pela CCT (pisos, benefícios e reflexos). Os demais ficam como na proposta.
- Calcula o acréscimo mensal, o anual e o retroativo desde a data-base da CCT até a data provável do aditivo.
- Verifica o interregno mínimo de 1 ano (da data da proposta ou da última repactuação) e alerta se não foi cumprido.

**2.3 Dimensionamento 6x1 → 5x2** (`dimensionamento_6x1.py`)
- Parâmetros da base curada (editáveis): jornada máxima semanal por período de transição (44 h, 42 h, 40 h e as datas de vigência de cada uma), dias de trabalho por semana (5), regra especial para terceirizados do poder público (prazo de 12 meses após a promulgação).
- Para cada posto: `trabalhadores_necessarios = max(horas_cobertura_semana / jornada_maxima, dias_cobertura_semana / 5)`.
- Acréscimo de força de trabalho = `trabalhadores_necessarios − trabalhadores_atuais`; custo = acréscimo × custo mensal por empregado (2.1).
- Cenário alternativo: cobertura por horas extras (adicional da CCT ou 50%), apenas para comparação. O dossiê adota o cenário de menor custo **que respeite a nova jornada**, e a nota técnica explica a escolha.
- Postos em 12x36 ou em outra escala sem mudança: marcar “sem impacto” e não pedir nada.
- Gera a tabela posto a posto: escala atual, escala nova, trabalhadores antes e depois, custo antes e depois.

**2.4 Tributário IBS/CBS** (`tributario.py`)
- Carga efetiva antes: ISS + PIS + Cofins conforme o regime do cliente e o que consta na planilha da proposta.
- Carga efetiva depois: CBS + IBS do ano de referência da transição (tabela `aliquotas_tributarias`) **menos** os créditos sobre insumos tributados (materiais, equipamentos, serviços de terceiros). Folha de salários não gera crédito.
- Ajuste do preço = diferença de carga efetiva aplicada sobre a base. O resultado pode ser positivo ou negativo: o sistema mostra os dois casos e nunca esconde redução.
- **Todas as alíquotas são parâmetros da base curada, com fonte e data de conferência.** Se o ano de referência não tiver alíquota cadastrada, o cálculo para e pede cadastro.

**2.5 Reajuste por índice** (`reajuste.py`)
- `valor_novo = valor_atual × (indice_final / indice_inicial)`, com data-base vinculada à data do orçamento estimado ou à data prevista no contrato.
- Verifica a anualidade e calcula o retroativo.

**2.6 Desconto do que já foi pago**
- Em revisão por fato extraordinário, desconta a parcela da variação já coberta por reajuste ou repactuação concedidos (sem duplicidade). Mostrar o desconto numa linha própria da memória de cálculo.

**2.7 Prazos** (`prazos.py`)
- Data-limite de protocolo = véspera do fim da vigência ou da assinatura prevista da prorrogação, o que vier antes. Alertas de 90, 60 e 30 dias.
- Prazo de decisão do órgão para pedidos tributários: 90 dias (LC 214/2025, art. 376, § 1º), contado do protocolo.

**2.8 Estimativa do Raio-X** (`estimativa_raiox.py`)
- Com dados mínimos (valor mensal, número e escala de postos, data da CCT, índice), estima faixas (mínimo, provável, máximo) do acréscimo por instrumento. Rotular sempre como **estimativa**.

### M3 · Redator IA
- Recebe: JSON dos cálculos, dados do contrato, lista de normas permitidas (ids da base curada) e o modelo do órgão, se houver.
- Produz, em Markdown: (a) nota técnica, com seções Objeto, Fatos, Fundamentação, Metodologia, Resultado e Pedido; (b) requerimento formal de uma a duas páginas; (c) resumo para a diretoria.
- **Números entram por marcadores** (`{{acrescimo_mensal}}`, `{{posto_3_custo_novo}}`), nunca digitados pela IA. O sistema substitui os marcadores pelos valores do motor depois da redação.
- Linguagem técnica, objetiva e sem adjetivos. Nada de pedido genérico: cada valor pedido aponta para sua linha na memória de cálculo.

### M4 · Auditor
**Checagens determinísticas** (`checagens.py`) — reprovam o dossiê:
- Marcador sem valor, ou valor no texto diferente do motor.
- Norma citada fora da base curada ou com vigência incompatível com a data.
- Data-limite de protocolo vencida ou a menos de 5 dias úteis (alerta vermelho).
- Soma dos postos diferente do total; arredondamento divergente acima de R$ 0,01.
- Anexo obrigatório faltando (contrato, CCT, planilha original, planilha nova, documentos de comprovação).
- Impedimento de conflito de interesse ativo.

**Auditor IA** (`auditor_ia.py`, Sonnet) — aponta e não corrige:
- Contradições entre fatos narrados e documentos extraídos.
- Argumentos frágeis: pedido sem nexo causal demonstrado, álea ordinária tratada como extraordinária.
- Trechos que pareçam inventados ou sem fonte.
- Saída: lista de achados com gravidade (bloqueante, importante, sugestão) e trecho afetado.

### M5 · Gerador de entregáveis
- `xlsx.py`: uma aba por posto (modelo IN 05), aba Resumo, aba Comparativo (proposta × nova), aba Memória de Cálculo com origem de cada número. **Fórmulas vivas**, células de entrada em azul, protegidas as de fórmula.
- `docx.py`: requerimento em DOCX com o cabeçalho da empresa cliente (logotipo enviado por ela) e campos de assinatura do representante legal.
- `pdf.py`: HTML → PDF com capa, sumário, numeração “página X de Y”, requerimento, nota técnica, tabelas e anexos juntados com `pypdf`.
- `pacote.py`: gera o zip do caso com os 4 arquivos e um `LEIA-ME.txt` com o passo a passo de protocolo e o prazo.

### M6 · Radar
- `pncp.py`: consulta contratos publicados por CNPJ do fornecedor e por órgão; grava em `contratos` com `id_pncp`.
- Uso comercial: para um CNPJ prospectado, gera o one-pager do Raio-X gratuito de 1 contrato (estimativa da 6x1 e da CCT).
- Uso na Gestão Contínua: job diário que recalcula prazos, detecta CCT nova cadastrada para o sindicato do contrato e índice novo publicado, e abre caso de reajuste ou repactuação automaticamente em `RASCUNHO`.
- `alertas.py`: e-mail e WhatsApp (via provedor configurável) para o analista responsável; relatório mensal PDF por cliente (produto P6).

### M7 · Painel interno
Telas:
1. **Fila de produção:** casos por status, analista e data-limite (ordenar pela menor data-limite).
2. **Caso:** documentos, campos extraídos (validação lado a lado com o PDF), cálculos, textos, auditoria, aprovação e entrega.
3. **Carteira do cliente:** contratos, prazos e histórico.
4. **Comercial (CRM simples):** prospects do radar, etapa do funil, Raio-X enviado, proposta, fechamento.
5. **Financeiro:** cobrança da parte fixa na entrega, êxito após `ADITIVO_PUBLICADO` (8% × acréscimo mensal concedido × 12, parcelado em até 3 vezes, mais o mesmo percentual sobre o retroativo), mensalidades da Gestão Contínua, comissão de 5% do comercial e 15% do êxito ao advogado parceiro.
6. **Base curada:** cadastro e conferência de normas, índices, CCTs e alíquotas, com campo obrigatório “fonte” e “conferido em”.
7. **Impedimentos:** cadastro da equipe e dos órgãos com vínculo.
8. **Indicadores:** dossiês por mês, tempo médio por etapa, taxa de deferimento, valor concedido, receita por linha.

Perfis: `admin`, `analista`, `comercial`, `financeiro`. Somente `analista` aprova dossiê.

### M8 · Base curada (seeds iniciais — conferir cada item antes de usar)
- Constituição Federal, art. 37, XXI.
- Lei 14.133/2021: art. 6º, LVIII e LIX; art. 25, § 7º; art. 92, V; art. 124, II, “d”; art. 131 e parágrafo único; art. 135.
- EC 141/2026 (fim da escala 6x1), inclusive o art. 9º sobre contratos públicos e as regras de transição.
- LC 214/2025, arts. 373 a 377.
- IN SEGES/ME 05/2017 (anexos de planilha de custos).
- Orientações do TCU sobre pedido antes da prorrogação e desconto da variação já coberta por índice.
- Índices: IPCA, INPC, IGP-M (séries históricas para importação).
- CCTs do Amapá: asseio e conservação, vigilância, apoio administrativo, saúde (cadastrar com arquivo e registro no Mediador).

---

## 6. Prompts de IA (arquivos em `app/*/prompts/`)

### 6.1 Extrator (system)
```
Você extrai dados de documentos de contratos públicos brasileiros.
Responda SOMENTE com JSON válido no schema fornecido.
Para cada campo: valor, pagina, trecho_origem (até 200 caracteres copiados do documento) e confianca (0 a 1).
Se o campo não existir no documento, use valor null e confianca 0. Nunca deduza nem complete valores.
Datas em AAAA-MM-DD. Valores monetários como string decimal com ponto ("12345.67").
```

### 6.2 Redator (system)
```
Você redige notas técnicas e requerimentos de reequilíbrio econômico-financeiro para empresas contratadas pela Administração Pública.
Regras:
1. Use APENAS as normas da lista NORMAS_PERMITIDAS, citando pelo código fornecido. Não cite nenhuma outra norma, acórdão ou doutrina.
2. NUNCA escreva números. Use somente os marcadores fornecidos em MARCADORES, exatamente como estão.
3. Estrutura da nota técnica: Objeto; Fatos; Fundamentação; Metodologia; Resultado; Pedido.
4. Demonstre o nexo causal entre o fato e o aumento de custo. Distinga álea ordinária de extraordinária.
5. Tom técnico, frases curtas, sem adjetivos, sem ameaças, sem juízo sobre o órgão.
6. Mencione que o pedido é feito durante a vigência e antes da prorrogação.
Saída: Markdown.
```

### 6.3 Auditor (system)
```
Você audita um dossiê de reequilíbrio antes da revisão humana. Não reescreva nada.
Compare o TEXTO com os DADOS_EXTRAIDOS e os CALCULOS.
Liste em JSON: achados[] com {gravidade: bloqueante|importante|sugestao, trecho, problema, evidencia}.
Considere bloqueante: fato sem documento de suporte, nexo causal ausente, pedido genérico, citação fora da lista permitida, contradição com os dados.
Se não houver achados, retorne achados: [].
```

---

## 7. Testes obrigatórios (pasta `tests/motor/`)

Crie casos fictícios fechados, com resultado esperado calculado à mão e comentado no teste:

1. **Repactuação simples:** 10 serventes, piso de R$ 1.600,00 → R$ 1.720,00 (+7,5%), vale-alimentação de R$ 400 → R$ 440; demais itens constantes. Conferir acréscimo mensal, anual e retroativo de 3 meses.
2. **6x1 → 5x2:** posto de portaria de segunda a sábado (6 dias, 44 h de cobertura), 1 trabalhador em 6x1; jornada nova de 42 h. Esperado: `max(44/42, 6/5) = 1,2` trabalhador → acréscimo de 0,2 trabalhador por posto.
3. **12x36 sem impacto:** posto 24 h com 4 vigilantes em 12x36 → nenhum acréscimo, marcado “sem impacto”.
4. **Tributário com crédito:** serviço com 70% de folha e 30% de insumos tributados; conferir que o crédito só incide sobre os 30%.
5. **Reajuste IPCA:** índice inicial e final fictícios; conferir anualidade e retroativo.
6. **Desconto de índice:** revisão em que 4% já foram concedidos por reajuste; conferir que só o excedente é pedido.
7. **Prazos:** contrato com vigência terminando em 30 dias → alerta vermelho e data-limite correta.
8. **Arredondamento:** soma de 37 postos com centavos → diferença máxima de R$ 0,01 entre a soma e o total.

Testes de integração: um caso completo do upload ao zip, com documentos fictícios em `tests/fixtures/` e a API de IA simulada (mock) devolvendo JSON fixo.

---

## 8. Segurança e LGPD
- Arquivos cifrados com Fernet; chave fora do banco.
- Mascaramento de CPF e nome na folha depois do vínculo empregado → posto; o dossiê usa só função, salário e quantidade.
- Log de eventos imutável (quem viu, baixou, aprovou).
- Rotina diária de exclusão dos documentos de casos encerrados há mais de 12 meses (o dossiê final fica guardado; os brutos saem).
- Termo de confidencialidade do cliente registrado no caso antes do upload.

---

## 9. Fases de construção e critérios de aceite

**Fase 1 — Fundação (semana 1)**
Projeto, banco, migrações, autenticação por perfil, cadastro de clientes, contratos, postos e impedimentos, painel com fila de produção.
*Aceite:* criar cliente, contrato e caso; caso bloqueado quando há impedimento.

**Fase 2 — Motor de cálculo (semanas 2 e 3)**
Módulos 2.1 a 2.7 com todos os testes da seção 7 passando e cobertura acima de 95%.
*Aceite:* `pytest tests/motor` verde; memória de cálculo com origem de cada número.

**Fase 3 — Ingestão (semana 4)**
Upload, OCR, classificador, extrator com schemas, tela de validação lado a lado.
*Aceite:* com os documentos de exemplo, 90% dos campos extraídos com confiança ≥ 0,85 e os demais corrigíveis na tela.

**Fase 4 — Redação, auditoria e entregáveis (semanas 5 e 6)**
Redator com marcadores, checagens determinísticas, auditor IA, XLSX com fórmulas, DOCX, PDF paginado, zip.
*Aceite:* caso completo de repactuação gera os 4 arquivos; adulterar um número no texto faz a auditoria reprovar.

**Fase 5 — Radar, Gestão Contínua e financeiro (semanas 7 e 8)**
PNCP, alertas, relatório mensal, one-pager do Raio-X, cobranças e indicadores.
*Aceite:* para um CNPJ de teste, o radar lista contratos e gera o one-pager; aditivo publicado gera a cobrança do êxito com parcelas.

**Fase 6 — Módulos 6x1 e tributário em produção (semana 9)**
Templates específicos da nota técnica para P3 e P4, base curada conferida.
*Aceite:* dossiês de exemplo de P3 e P4 aprovados pelo analista responsável.

---

## 10. Como começar (primeiros comandos para o Claude Code)

1. Leia este roteiro inteiro e responda com um plano curto da Fase 1 e as dúvidas que bloqueiam.
2. Crie a estrutura de pastas da seção 3, o `README.md`, o `.env.example` e o `docs/METODO.md` copiando para ele as regras do motor da seção 5 (M2).
3. Implemente a Fase 1 e pare para revisão.
4. Só avance de fase quando os critérios de aceite da fase atual estiverem cumpridos e demonstrados.

Ao fim de cada fase, entregue: o que foi feito, como testar, o que ficou pendente e os riscos encontrados.
