# Crianças e adolescentes em ambiente digital — checagem técnica

Normas de referência: Lei 15.211/2025, o "ECA Digital", em vigor desde 17/03/2026 segundo o roteiro-mestre; LGPD art. 14; ECA (Lei 8.069/1990). Esta tabela agrupa **por tema** o que o advogado precisa conferir. Os artigos não foram citados de propósito: cada linha deve ser ligada ao dispositivo exato no texto oficial **[conferir]**.

| Tema | O que o Tuí faz | Onde | Falta |
|---|---|---|---|
| Proteção desde a concepção e por padrão | Opcionais começam desligados e só ligam com consentimento próprio. Não guarda áudio nem vídeo. Usa apelido, não nome completo | `src/consulta/cadastro.ts`, `src/armazenamento/repositorio.ts` | Cifragem em repouso; prazos de guarda (RIPD §7) |
| Idade compatível com o serviço | O cadastro recusa quem está fora de 10 a 17 anos, e o acesso confere a idade a cada consulta | `src/clinica/faixa.ts`, `src/consulta/acesso.ts` | A data é declarada pelo adulto; avaliar se a lei pede verificação mais forte **[conferir]** |
| Consentimento do responsável, destacado | O termo é lido em voz alta e o adulto responde por voz; o texto e a resposta ficam guardados | `src/consulta/cadastro.ts` | Revisão jurídica do texto; prova de que quem respondeu é o responsável legal |
| Participação do adolescente | O assentimento do próprio jovem é obrigatório, e sem ele não há consulta | `src/consulta/acesso.ts` | Revisão do texto por psicólogo (README, "Antes de qualquer uso") |
| Supervisão do responsável | Consulta só com adulto presente. Se ele sai, a consulta pausa por regra fixa e o modelo não é chamado | `src/consulta/presenca.ts`, `testes/adversarial.test.ts` | Saber quem está na frente da câmera (hoje depende da fala) |
| Sem exploração comercial nem perfilamento para publicidade | Sem anúncios, compras ou venda de dados. O painel só mostra agregados | Seção 6 do roteiro; `src/painel/indicadores.ts` | Cláusula no contrato com cada operador |
| Sem mecânicas de engajamento compulsivo | Uma consulta por dia, de 30 minutos, com regra de cansaço. Sem pontos, sequências, recompensas aleatórias ou notificações | `src/consulta/maquina.ts` | Manter a regra nas próximas versões (teste de regressão) |
| Conteúdo e contato inadequados | O filtro de saída barra assunto íntimo, pedido de contato, de foto, de segredo e vínculo exclusivo. O semáforo para a consulta em violência e autolesão e indica Disque 100, Conselho Tutelar, CVV 188 e 192 | `src/consulta/filtroSaida.ts`, `src/clinica/semaforo.ts` | Bateria com o modelo real (`npx tsx src/adversarial/cli.ts --modelo-real`) |
| Canal de denúncia e comunicação às autoridades | A família recebe os números de proteção na hora | `src/clinica/semaforo.ts` (condutas `protecao` e `autolesao`) | **[decidir]** Se e quando o controlador comunica o Conselho Tutelar (ECA art. 13 trata da comunicação obrigatória por profissionais e estabelecimentos de saúde **[conferir]**); fluxo humano de retaguarda |
| Transparência sobre a IA | Aviso fixo na tela e na abertura de cada consulta | `web/index.html`, `src/consulta/prompt.ts` | — |
| Direitos do titular | Baixar, desligar permissões, apagar tudo | `src/titular/direitos.ts` | Correção pelo aplicativo |
| Fiscalização (ANPD) | Registros de uso por jovem e trilha de decisões com versão das regras | `Auditoria` em `repositorio.ts` | Procedimento de resposta a incidente e comunicação à ANPD |

## Ponto em aberto mais importante

Um sistema que conversa com adolescentes **vai** ouvir relatos de violência e de autolesão. O código já para a consulta, fala o texto fixo e gera a carta. Falta decidir, com o controlador, a rede de proteção e o advogado:

1. Quem, do lado humano, recebe esse alerta e em quanto tempo. **Parcialmente resolvido:** existe a retaguarda do município (`/retaguarda.html`, desligada por padrão), com prazo de contato de 24 horas, indicador no painel e registro de cada ação. Falta o município nomear a equipe e a escala.
2. Se há dever de comunicar o Conselho Tutelar e quem comunica.
3. Como isso é explicado à família **antes**, no termo de consentimento. **Feito no texto** quando a retaguarda está ligada (termo e assentimento); falta revisão jurídica da frase.

Sem essas respostas, o Tuí não deveria ser oferecido a jovens reais.
