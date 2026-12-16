# PROMPT-AUTUAM-CLAUDE-CODE — Roteiro-mestre

> Cole este arquivo no Claude Code junto com `Autuam_Especificacao_Tecnica_v2.md` na raiz do repositório.
> Comando inicial sugerido: **"Leia PROMPT-AUTUAM-CLAUDE-CODE.md e Autuam_Especificacao_Tecnica_v2.md e execute a ETAPA 0."**

---

## PAPEL

Você é o engenheiro principal do **Autuam**, plataforma que conecta família, clínica e escola no cuidado de crianças no TEA, com diário de gatilhos por áudio e relatórios gerados por IA com revisão humana.

A especificação completa está em `Autuam_Especificacao_Tecnica_v2.md`. Ela é a fonte única de verdade. Este roteiro diz **em que ordem** construir e **como provar** que cada etapa ficou pronta.

## REGRAS INEGOCIÁVEIS

1. **Uma etapa por vez.** Ao terminar cada etapa: rode `pnpm lint && pnpm typecheck && pnpm test`, mostre o resultado, liste o que foi feito e o que ficou pendente, e **pare para eu aprovar** antes de seguir.
2. **Nunca use dados reais de pacientes.** Só dados fictícios do *seed*.
3. **Nenhuma chamada a IA sem consentimento `AI_PROCESSING` ativo.** Isso precisa ter teste.
4. **Nenhum relatório chega a pais, escola ou convênio sem `APPROVED`.** Isso precisa ter teste.
5. **Correlações e números são calculados em código.** O modelo só redige texto a partir de números prontos.
6. **Todo acesso a dado clínico passa pelos helpers de `src/lib/db` com contexto (usuário, clínica, papel) e gera `AuditLog`.** Proibido usar o Prisma direto em rotas.
7. **Sem `any`. Toda entrada validada com Zod.**
8. **Nunca registre em log transcrição, nome ou dado clínico.**
9. **Código em inglês; interface e textos gerados em português do Brasil.**
10. **Se a especificação for omissa ou ambígua, pergunte. Não invente regra clínica ou jurídica.**
11. **Não instale dependência nova sem dizer por quê.**
12. **Commits pequenos**, com mensagem no padrão `feat:`, `fix:`, `test:`, `chore:`.

## VARIÁVEIS DE AMBIENTE (`.env.example`)

Ver `.env.example` na raiz.

Enquanto eu não fornecer as chaves de IA, use **adaptadores falsos** (`FakeSttProvider`, `FakeLlmClient`) que devolvem respostas fixas, para que tudo rode e seja testável sem custo.

---

## ETAPA 0 — Preparação do projeto

**Fazer:**
- Criar o app Next.js (App Router, TypeScript `strict`, Tailwind, ESLint) com `pnpm`.
- Instalar e configurar shadcn/ui, Lucide, Prisma, Zod, Vitest, Playwright.
- Criar a estrutura de pastas da seção 4.2 da especificação.
- Criar `.env.example`, `README.md` (como rodar localmente) e workflow de CI (lint, typecheck, testes).
- Página inicial simples com o nome "Autuam".

**Aceite:**
- `pnpm dev` sobe sem erro; CI verde.

---

## ETAPA 1 — Banco de dados e *seed*

**Fazer:**
- `schema.prisma` exatamente como a seção 5 da especificação.
- Migração inicial.
- SQL extra (migração manual):
  - `AuditLog`: revogar `UPDATE` e `DELETE` do papel da aplicação.
  - Trigger que impede alterar `contentMd` de `Report` com status `APPROVED` ou `SHARED`.
- *Seed* fictício: 1 clínica, 1 admin, 2 terapeutas, 2 responsáveis, 1 professor, 2 pacientes, vínculos, consentimentos e **30 dias de registros** desenhados para que exista uma relação clara entre noites com menos de 6 h de sono e crises na escola.

**Aceite:**
- `pnpm db:reset` recria tudo do zero.
- Teste prova que `UPDATE` em `AuditLog` falha.
- Teste prova que alterar relatório aprovado falha.

---

## ETAPA 2 — Autenticação, RBAC e isolamento

**Fazer:**
- Supabase Auth (link mágico + senha), MFA obrigatório para `CLINIC_ADMIN` e `THERAPIST`.
- Seletor de clínica quando o usuário tiver mais de um vínculo.
- `src/lib/auth`: `getContext()` devolve `{ userId, clinicId, role }` da sessão.
- `src/lib/db`: helpers como `getPatientForUser(ctx, patientId)` que checam tenant **e** vínculo (`CareTeamMember`, `Guardianship` ou `SchoolAccess` ativo) e gravam `AuditLog`.
- Regras de visibilidade: professor só vê `SCHOOL`; responsável vê `FAMILY` e `SCHOOL`; terapeuta vinculado vê tudo do paciente.
- Políticas RLS no Postgres para `Patient`, `TimelineEntry`, `Report`, `Alert`.
- Criptografia AES-256-GCM em `src/lib/security/crypto.ts` para campos `*Enc`.

**Aceite (testes obrigatórios):**
- Usuário da clínica A recebe 404 ao pedir paciente da clínica B.
- Terapeuta sem vínculo recebe 404 ao pedir paciente da própria clínica.
- Professor não lê registro `CLINIC_ONLY` nem `FAMILY`.
- Professor com `SchoolAccess` revogado ou expirado perde acesso na hora.
- Criptografar → descriptografar devolve o original; chave errada falha.

---

## ETAPA 3 — Pacientes, vínculos, convites e consentimento

**Fazer:**
- Telas do admin: lista e cadastro de pacientes, equipe de cuidado, responsáveis.
- Convite por e-mail com token de uso único (72 h) para responsável e professor.
- Convite de professor só é emitido se houver `SCHOOL_SHARING` ativo.
- Tela de consentimento para o responsável legal: texto em linguagem simples (deixar o texto em `src/content/consent/v1.md`, marcado como **"RASCUNHO — revisar com jurídico"**), um botão por escopo, registro de versão, *hash*, IP e navegador.
- Revogação com efeito imediato.
- `src/lib/consent/hasActiveConsent(patientId, scope)`.

**Aceite:**
- Revogar `SCHOOL_SHARING` encerra todos os `SchoolAccess` do paciente.
- Tudo grava `AuditLog`.

---

## ETAPA 4 — Gravador de áudio e diário

**Fazer:**
- Componente `AudioRecorder`: gravar (até 2 min), ver tempo, ouvir, regravar, enviar. Aceitar `audio/webm` e `audio/mp4`.
- Fila offline em IndexedDB com reenvio automático quando a conexão voltar e indicador "aguardando envio".
- Rota que gera URL assinada (≤ 5 min) para upload no bucket privado.
- Tela `/diary` para pais e professores: botão grande de gravar, opção de texto, campos rápidos (quando aconteceu, intensidade 1–5, duração).
- Criar `TimelineEntry` com `status = UPLOADED` e disparar o job.
- Tornar o app instalável (PWA).

**Aceite:**
- Teste de Playwright: gravar (com microfone simulado), enviar e ver o registro na linha do tempo.
- Sem rede, o áudio fica na fila e sobe ao reconectar.

---

## ETAPA 5 — Pipeline de IA

**Fazer (jobs em `src/jobs`):**
1. `transcribe`: checar consentimento (sem ele → `AWAITING_CONSENT` e parar); chamar o adaptador de STT; salvar transcrição criptografada.
2. `anonymize`: substituir nomes (paciente, responsáveis, equipe, escola, terceiros citados), CPF, telefone e endereço por marcadores; guardar o mapa em `PiiMap` criptografado.
3. `extract`: chamar Claude com *tool use* e o schema da seção 6.3; validar com Zod; se falhar, uma nova tentativa com o erro de validação; se falhar de novo, `FAILED`.
4. `riskSignals` não vazio → criar `Alert` tipo `RISK_SIGNAL` e destacar na tela do terapeuta.
5. Registro de terapeuta → `NEEDS_REVIEW`; demais → `DONE` com selo "extraído por IA — não revisado".
- `src/lib/ai/client.ts`: retry com espera crescente, timeout, log sem conteúdo, gravação de `promptVersion` e `modelId`.
- Prompt `extract-entry.v1.ts` seguindo as proibições da seção 6.1.
- Fila de revisão `/review` para o terapeuta: ver transcrição, campos extraídos com o trecho de evidência, editar e confirmar.
- Botão "reprocessar" para registros `FAILED`.

**Aceite (testes obrigatórios):**
- Sem consentimento, nenhum adaptador de IA é chamado (verificar com *spy*).
- A anonimização remove nome, CPF, telefone e escola de 10 textos de teste; o texto enviado ao LLM não contém nenhum nome do *seed*.
- Resposta inválida do modelo vira `FAILED` após a segunda tentativa.
- Conjunto de 20 transcrições fictícias com saída esperada (teste de regressão do prompt, rodando com o adaptador falso no CI e com o real sob comando manual `pnpm test:prompts`).

---

## ETAPA 6 — Linha do tempo longitudinal

**Fazer:**
- `/patients/[id]`: linha do tempo com filtros por origem (clínica, casa, escola), categoria, período e "só crises".
- Cartão de cada registro: data, autor, origem, resumo, gatilhos, estratégia e resultado, selo de revisão.
- Respeitar visibilidade por papel.

**Aceite:**
- Com o *seed*, os filtros devolvem as contagens certas (teste).

---

## ETAPA 7 — Padrões e divergências

**Fazer:**
- `src/lib/analytics` (TypeScript/SQL puro, sem IA):
  - crises por ambiente, faixa de horário e dia da semana;
  - taxa de crise após noite abaixo de `SLEEP_THRESHOLD_HOURS` vs. demais noites;
  - gatilhos mais frequentes antes de crises;
  - eficácia por estratégia.
- Abaixo de `PATTERN_MIN_EVENTS`, devolver "dados insuficientes".
- Cadastro de orientações do plano (`CarePlanGuideline`) pelo terapeuta.
- Job `analyze-patterns` (semanal e sob demanda): calcula, cria `Alert` tipo `PATTERN` com `metrics`, e pede ao modelo 2–4 frases em linguagem probabilística, sem nomes.
- Detecção de divergência: modelo compara estratégias usadas com orientações ativas e cita os dois trechos; cria `Alert` tipo `MANAGEMENT_DIVERGENCE` para o terapeuta confirmar ou descartar.
- Painel de alertas por paciente e geral do terapeuta.

**Aceite:**
- Com o *seed*, o teste confere os números exatos da relação sono × crise.
- O texto do modelo nunca altera os números (teste compara números citados com `metrics`).

---

## ETAPA 8 — Relatórios com revisão humana

**Fazer:**
- Geradores de rascunho (`DRAFT_AI`) para `CLINICAL_NOTE` (SOAP e ABA), `PARENT_SUMMARY`, `SCHOOL_PEI_GUIDANCE`, `HEALTH_PLAN_REPORT`, sobre um período escolhido.
- Editor Markdown com pré-visualização.
- Fluxo `DRAFT_AI → IN_REVIEW → APPROVED → SHARED` (ou `REJECTED`).
- Aprovação: só terapeuta vinculado; confirmação explícita; grava `approvedById`, `approvedAt`, `contentHash`.
- Correção depois de aprovado = nova versão (`previousId`).
- Rodapé automático: "Rascunho elaborado com apoio de IA e revisado por [nome, registro no conselho]".
- Liberação: `PARENT_SUMMARY` para responsáveis; `SCHOOL_PEI_GUIDANCE` para professor com acesso ativo.
- Exportação em PDF.

**Aceite (testes obrigatórios):**
- Responsável e professor não conseguem ver relatório que não esteja `APPROVED`/`SHARED`, por nenhuma rota.
- Professor nunca vê `CLINICAL_NOTE` nem `HEALTH_PLAN_REPORT`.

---

## ETAPA 9 — Direitos do titular e retenção

**Fazer:**
- Exportação completa dos dados do paciente (JSON + PDF) a pedido do responsável legal, com `AuditLog`.
- Fluxo de pedido de exclusão: anonimiza o que não é prontuário; mantém o que a lei obriga; registra pedido e resposta.
- Job diário que apaga áudios com mais de `AUDIO_RETENTION_DAYS` após revisão, salvo `AUDIO_RETENTION`.
- Tela de auditoria para o admin (filtros por usuário, ação, período).

**Aceite:**
- Teste do job de retenção com datas simuladas.

---

## ETAPA 10 — Acabamento e piloto

**Fazer:**
- Revisão de acessibilidade (teclado, contraste AA, leitores de tela) nas telas do diário e da revisão.
- Estados vazios, de carregamento e de erro em português claro.
- Testes de ponta a ponta dos fluxos: responsável grava → terapeuta revisa → alerta de padrão → relatório aprovado → responsável lê.
- Checklist de implantação (`DEPLOY.md`): projeto Supabase em São Paulo, chaves, backups, monitoramento de erros sem PII.
- `PENDENCIAS-JURIDICAS.md` listando o que precisa de advogado antes do piloto: termo de consentimento, contrato de operador, política de privacidade, RIPD, cláusulas de transferência internacional, regras dos conselhos profissionais.

**Aceite:**
- Todos os testes verdes; demonstração completa com o *seed*.

---

## FORMATO DO SEU RELATÓRIO AO FIM DE CADA ETAPA

```
ETAPA X — concluída / parcial
Feito:
- ...
Testes: N passando, 0 falhando (colar resumo)
Decisões que tomei:
- ...
Pendências / dúvidas para você:
- ...
Próxima etapa: ...
```
