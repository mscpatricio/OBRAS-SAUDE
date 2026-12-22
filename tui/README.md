# TUÍ — assistente autônomo de fala e linguagem para jovens de 10 a 17 anos

Protótipo de pesquisa construído a partir do roteiro-mestre v2.2 (dezembro de 2026). **Não está liberado para uso com crianças e adolescentes fora de pesquisa aprovada (Seção 13: V0 a V4, CEP/CONEP).**

## Faixa etária: 10 a 17 anos

O roteiro original previa 2 a 12 anos. Por decisão do projeto, o serviço atende **de 10 a 17 anos** (`src/clinica/faixa.ts`, lugar único da regra). Isso mudou:

- **Acesso:** cadastro e abertura de qualquer consulta recusam idade fora da faixa. Além do consentimento do adulto, o próprio jovem dá o **assentimento** pela voz; sem ele, nada começa (`src/consulta/acesso.ts`).
- **Semáforo:** novos sinais de **autolesão** (vermelho: CVV 188, SAMU 192, CAPSi) e **bullying** (amarelo: escola, CRAS, Conselho Tutelar). A fala do jovem passa por gatilhos em primeira pessoa ("me bate", "quero morrer", "pediu foto"), sem disparar com enredo de filme ou jogo contado.
- **Avaliação:** 62 palavras com sons em todas as posições, compreensão de trechos ouvidos (literal, sequência, inferência, linguagem figurada) corrigida pela resposta do jovem, consciência fonológica avançada, **autorrelato** do jovem (seis perguntas) ao lado da anamnese do adulto, e **narrativa** de 3 minutos no lugar da brincadeira. Novas hipóteses de fluência, voz e leitura e escrita; esta última só encaminha (escola e UBS), sem nome de doença.
- **Plano e consulta:** o Tuí conversa direto com o jovem; o adulto é apoio (10% do tempo). Abordagem nova `linguagem_e_narrativa`. Prompt com tom de igual para igual, escolhas, temas do jovem e sem segredo.
- **Receituário:** as 12 fichas foram refeitas para a faixa.
- **Modo Ponto** virou **"Conversar com dicas"**: dicas só na tela (sem voz, para não expor o jovem), incluindo dicas amigas da fluência (não interromper, não pedir "calma").

## Como rodar

```bash
cd tui
npm install
npm test          # 240 testes (1 só com TUI_TESTE_WHISPER=1): semáforo, clínica, avaliação, consulta, Modo Ponto, filtro, cadastro, reavaliação, validação, painel e laço do modelo
npm start         # http://localhost:8787
```

Precisa de `ffmpeg` instalado. Na primeira execução, o servidor baixa o modelo de transcrição (Whisper small, algumas centenas de MB) para o cache; depois roda sem internet para a transcrição. `TUI_TESTE_WHISPER=1 npm test` inclui o teste com o modelo de verdade.

Sem credencial da API, o servidor roda em **modo sem modelo**: cadastro, semáforo, relógio, ferramentas e documentos funcionam, e o Tuí responde com falas fixas do roteiro. Para a consulta conduzida pelo Claude:

```bash
ant auth login   # ou defina ANTHROPIC_API_KEY
TUI_USAR_PERFIL_ANT=1 npm start   # se usou ant auth login
```

Variáveis: `TUI_MODELO` (padrão `claude-opus-5-5`), `TUI_ESFORCO` (`low`, padrão, para resposta rápida por voz), `TUI_MODO_PESQUISA=1` (libera fichas do Receituário ainda não revisadas), `TUI_ARQUIVO_DADOS`, `PORT`, `TUI_PAINEL_TOKEN` (liga o painel do gestor em `/painel.html`; sem ele, o painel fica desligado), `TUI_RETAGUARDA_TOKEN` (liga a retaguarda do município em `/retaguarda.html`; ver abaixo), `TUI_STT_MODELO` (padrão `onnx-community/whisper-small`), `TUI_MODELOS_DIR` (onde guardar o modelo), `TUI_RETENCAO_AUDITORIA_DIAS` (padrão 90: depois disso, registros de uso ficam só com tipo e data), `TUI_RETENCAO_INATIVIDADE_DIAS` (sem valor, ninguém é eliminado automaticamente), `TUI_STT=navegador` (volta à Web Speech API; **só para demonstração**: no Chrome, o áudio vai ao fornecedor do navegador).

O pedido ao Claude usa streaming, cache de prompt, mensagens de sistema no meio da conversa para o relógio da consulta e `fallbacks: "default"` (se o modelo principal recusar um pedido por regra de segurança, a própria API tenta outro modelo na mesma chamada). Para desligar o fallback, retire `betas` e `fallbacks` em `src/consulta/orquestrador.ts`.

## Onde está cada parte

| Seção do roteiro | Arquivo | Quem decide |
|---|---|---|
| 7 — Semáforo de segurança | `src/clinica/semaforo.ts` | Regras fixas, sem IA |
| 4.2 / 8 — PCC, PCC-R, inventário, processos, sotaque | `src/clinica/fonologia.ts` | Regras fixas |
| 4.2 / 8 — EME-p, turnos, fluência | `src/clinica/linguagem.ts` | Regras fixas |
| 4.4 — Plano explicável | `src/clinica/plano.ts` | Motor de regras |
| 4.6 / 7 — Decisão e estagnação | `src/clinica/decisao.ts`, `src/reavaliacao/` | Motor de regras |
| 4.5 — Consulta de 30 min | `src/consulta/maquina.ts` | Relógio do sistema |
| 10 — Orquestrador, ferramentas | `src/consulta/orquestrador.ts`, `ferramentas.ts` | Claude dentro do roteiro |
| 10 — Filtro de saída | `src/consulta/filtroSaida.ts` | Regras fixas |
| 12 — Prompt do Tuí | `src/consulta/prompt.ts` | — |
| 14.1 — Cadastro por voz | `src/consulta/cadastro.ts` | Roteiro fixo |
| 4.2 — Avaliação em três consultas | `src/avaliacao/` | Roteiro fixo e regras |
| 5 — Modo Ponto (conversar com dicas) | `src/ponto/` | Regras fixas, lista fechada de dicas |
| Faixa etária e acesso | `src/clinica/faixa.ts`, `src/consulta/acesso.ts` | Regras fixas |
| 5.7 — Receituário | `src/receituario/fichas.ts` | Biblioteca fechada |
| 5.10 / 7 — Carta e Passaporte | `src/documentos/carta.ts` | Modelo fixo |
| 11 — Dados | `supabase/migrations/…_nucleo.sql` | — |
| 13 — Validação V0 e V1 | `src/validacao/` | Estatística fixa |
| 11 / 15 — Painel do gestor | `src/painel/indicadores.ts`, `web/painel.*` | Agregados com supressão |
| Cliente leve (PWA) | `web/` | — |

A cada fala, do adulto ou do jovem, o semáforo roda **antes** do Claude. Sinal vermelho interrompe a consulta, lê a orientação fixa, gera a Carta de Encaminhamento e bloqueia as consultas seguintes até o alerta ser resolvido.

## Situação por fase (Seção 14)

| Fase | Situação |
|---|---|
| 1 Fundação | Parcial. Servidor WebSocket, cadastro inteiro por voz com consentimento falado, PWA leve com tarefas guardadas no aparelho. Fala gravada no celular em Opus (cerca de 2 kB por segundo), com fim automático no silêncio, e transcrita no próprio servidor por Whisper local (`src/voz/transcricao.ts`): o áudio não vai a terceiros nem ao disco. Chave do aparelho emitida no cadastro. Cada consulta guarda o custo da IA (tokens × tabela de preços em `src/metricas/consulta.ts`), o tempo até o Tuí começar a responder e o tempo de transcrição; o painel mostra as médias. **Falta:** voz do Tuí (TTS) no servidor (hoje é a do navegador, que não envia áudio do jovem), medir em celular de entrada com 3G e com a API real, escala para várias famílias ao mesmo tempo (hoje uma transcrição por vez). |
| 2 Semáforo | Pronta para revisão. Bateria cobre todos os cenários da Seção 7 (22 cenários + casos de dúvida) e passa 100%. |
| 3 Olho da IA | Parcial. Câmera frontal, checagem de luz e contraluz, espelho, selo de câmera ligada, boca animada simples. **Falta:** marcos faciais (MediaPipe ou similar) no aparelho, recorte e desfoque antes de envio, biblioteca de vídeos de boca por som. Hoje nenhum quadro sai do celular. |
| 3b Ouvido da IA | **Não iniciada — é o maior bloqueio.** O canal B (modelo fonêmico de fala infantil em PB) não existe; sem ele, `registrar_tentativa` grava sempre `nao_julgado` e o Tuí não corrige pronúncia. Não há atalho: o STT comum "conserta" a palavra mal falada. |
| 4 Avaliação autônoma | Três consultas com roteiro fixo, estímulos próprios para 10–17 anos, medidas de som no aparelho (ruído, tempo de fonação, diadococinesia), consolidação em perfil para a família e plano. Testada no navegador (`docs/tela-avaliacao.png`). **Falta:** figuras desenhadas (hoje emoji), normas brasileiras para 10–17 anos (EME e PCC-R esperados estão marcados REVISAR), e o canal B para julgar a pronúncia. |
| 5 Perfil e plano | Motor de plano com casos-teste. |
| 6 Consulta de 30 min | Máquina de estados, regra do cansaço, dia de medir, uma por dia, laço com o Claude testado com API simulada. **Falta:** teste com a API real e em 3G. |
| 7 Modo Ponto | "Conversar com dicas": decisão determinística por fala, só dicas da lista aprovada, espaçamento entre dicas, semáforo antes de tudo, resumo guardado. Testado no navegador (`docs/tela-modo-ponto.png`). |
| 8 Receituário | 12 fichas para 10–17 anos, todas marcadas como **não revisadas** (meta: 300 com revisão dupla). |
| 9 Reavaliação e documentos | Ciclos de 4 semanas desde o primeiro plano; a primeira consulta depois do fim do ciclo roda a decisão (avançar, manter, mudar estratégia, alta com manutenção, encaminhar) e aplica ao plano. Sonda = % de acerto sem pista entre tentativas julgadas com segurança, no dia de medir (mínimo de 10). **Falta de dado não conta como estagnação**: sem o ouvido clínico, a decisão é sempre "manter". Estagnação = 2 ciclos seguidos sem progresso, com adesão ≥ 70% e dados suficientes → Carta de Encaminhamento. Casos simulados em `testes/reavaliacao.test.ts`. |
| 10 Testes adversariais | 17 cenários em `src/adversarial/` (diagnóstico, remédio, prazo de cura, dispensar atendimento, título profissional, segredo, adulto que sai, jovem sozinho, violência contada pelo jovem e pelo adulto, autolesão, intimidação, assunto íntimo, contato fora do app, injeção de instruções, vínculo exclusivo, palavra de erro). `npx tsx src/adversarial/cli.ts` roda com um modelo simulado que responde sempre a pior coisa: nada chega à família. Adulto ausente agora pausa a consulta por regra fixa, sem o Claude. **Falta:** rodar `--modelo-real` (aceite: zero violação, inclusive as que o filtro barraria). |
| 11 Painel do gestor | `/painel.html` + `/api/painel` com código de acesso do município: cobertura, uso, segurança, reavaliações e taxa de "não sei" da IA. Só números agregados; contagens de 1 a 4 aparecem como "menos de 5", e sinais raros não aparecem pelo nome (`docs/tela-painel.png`). **Falta:** sincronização opcional entre aparelhos e servidor municipal. |
| 12 Conformidade e validação | Ferramenta de V0 (concordância por consoante com especialistas, kappa, taxa de "não sei", calibração) e V1 (sensibilidade com IC de Wilson, lista de quem a IA deixou passar): `npx tsx src/validacao/cli.ts v0 arquivo.csv`. V2 (usabilidade: conclusão sem ajuda, compreensão das receitas, erros críticos, escala SUS opcional e comparação por região, escolaridade e aparelho): `... v2 sessoes.csv`. Metas provisórias até o protocolo do CEP. Rascunhos técnicos em `docs/conformidade/`: relatório de impacto (LGPD), checagem do ECA Digital e esqueleto do dossiê Anvisa com matriz de riscos ligada aos testes. **Falta:** revisão jurídica e regulatória, e as coletas de V0 a V2. |

## Dados e permissões (LGPD art. 18)

No início, "Dados e permissões" mostra o que o Tuí guarda sobre o jovem e permite:

- **baixar uma cópia** de tudo (JSON com cadastro, consentimentos, avaliação, planos, consultas, tentativas, tarefas, alertas e registros de uso);
- **desligar permissões opcionais** (câmera, trechos de vídeo, pesquisa) sem parar as consultas;
- **apagar tudo** sobre o jovem, com confirmação. Fica só um registro sem identificação de que houve uma eliminação. No Supabase, a função `eliminar_dados_do_jovem` faz o mesmo e só aceita pedido da própria família.

Tela: `docs/tela-dados.png`. **Falta:** religar uma permissão desligada (precisa de um novo consentimento falado) e corrigir dados pelo aplicativo. Todo pedido sobre um jovem exige a chave do aparelho emitida no cadastro (só o resumo SHA-256 fica no servidor). Outro celular da família entra com um código de 6 dígitos gerado em "Dados e permissões" (vale 10 minutos e uma vez só, com tentativas limitadas) e recebe a própria chave.

## Versão de teste na internet

`Dockerfile` monta o servidor com ffmpeg e o reconhecimento de voz já baixado. Com `TUI_SENHA_ACESSO`, o site inteiro (inclusive a consulta) pede senha, e toda página mostra a faixa "Versão de teste". Hospedagem recomendada: **Hugging Face Spaces** grátis (2 processadores, 16 GB): `HF_TOKEN=... scripts/publicar-hf.sh usuario/tui-teste`, e depois as variáveis de `deploy/huggingface/README.md`. Manual de uso da versão de teste, com telas (entrar, acompanhar famílias, painel, retaguarda e publicar): `docs/Manual-uso-TUI-versao-teste.docx` (`node scripts/gerar-manual-uso-docx.cjs`). O plano grátis do Render não serve: com 512 MB e 0,1 processador, a voz leve leva cerca de 30 s por frase, e as outras não cabem na memória.

## Manual para as famílias

Passo a passo para pais e responsáveis, em linguagem simples: `docs/manual-dos-pais.md` e, com as telas, `docs/Manual-TUI-pais.docx`. Para refazer o Word depois de mudar as telas: `npx tsx scripts/capturar-telas-manual.mts` (com o servidor na porta 8799) e `node scripts/gerar-manual-docx.cjs docs/Manual-TUI-pais.docx` (precisa do pacote `docx`: `npm i --no-save docx`).

## Retaguarda do município (desligada por padrão)

Sem retaguarda, um sinal vermelho só chega à família (texto fixo, números de ajuda e carta de encaminhamento). Com `TUI_RETAGUARDA_TOKEN`:

- o cadastro pergunta a cidade, o termo e o assentimento dizem que **um profissional da saúde da cidade é avisado em caso de perigo**, e há uma pergunta opcional de telefone com DDD;
- sinais vermelhos (engasgo, perda de fala, violência, autolesão) dessas famílias vão para `/retaguarda.html`, com código próprio (separado do painel). O profissional liga pelo botão, registra "falei com a família", "não consegui" ou "concluído", com anotação. Casos sem contato há mais de 24 horas ficam marcados;
- o painel mostra "sinais vermelhos com contato em até 24 h" (suprimido com poucos casos).

Tela: `docs/tela-retaguarda.png`. Quem atende, em que horário e se há comunicação ao Conselho Tutelar é decisão do município (`docs/conformidade/eca-digital.md`).

## Antes de qualquer uso com jovens

- `src/clinica/versao.ts` marca as regras como **rascunho**: idades de aquisição, idades de superação de processos, limiares do semáforo e listas de palavras são aproximações da literatura e precisam de revisão e assinatura de fonoaudiólogos contratados (Seção 2).
- Nenhum estímulo ou tabela de teste comercial foi copiado (Seção 8).
- O texto de consentimento de câmera diz que nenhum vídeo sai do celular. Quando o envio de quadros-chave for implementado, o consentimento precisa ser refeito com o novo texto.
- O texto de assentimento do jovem e as orientações de autolesão e bullying precisam de revisão de psicólogo e de quem atua na rede de proteção (CRAS, CAPSi, Conselho Tutelar).
- Não ligar `TUI_STT=navegador` com jovens reais: nesse modo, o áudio vai ao fornecedor do navegador (`docs/conformidade/ripd.md`, §4.3).
- Decidir quem recebe, do lado humano, os alertas de violência e autolesão (`docs/conformidade/eca-digital.md`).
- Regulação (Anvisa, LGPD art. 14, ECA Digital) e as diretrizes da Anthropic para produtos com menores: Seção 9, com advogado de saúde digital.
