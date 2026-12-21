# Software como dispositivo médico — esqueleto do dossiê

O roteiro-mestre (Seção 9) diz que o caminho que legitima um sistema autônomo é a validação clínica e a regularização na Anvisa. Referências citadas no roteiro: RDC 657/2022 (software como dispositivo médico) e RDC 751/2022 (classificação de risco e regularização). Esta é a estrutura de trabalho. A classe de risco, o enquadramento e a lista final de documentos são da área regulatória **[conferir]**.

## 1. Finalidade de uso (rascunho)

> Software de apoio à estimulação da fala e da linguagem de adolescentes e pré-adolescentes de 10 a 17 anos, usado em casa com um adulto responsável presente. Conduz atividades diárias por voz, identifica sinais que exigem atendimento presencial e gera uma carta de encaminhamento para a rede do SUS. **Não faz diagnóstico.** Não substitui avaliação nem tratamento por profissional de saúde.

- **Usuário:** família, sem formação em saúde, inclusive com baixa escolaridade.
- **Ambiente:** casa, celular de entrada, internet instável.
- **Fora do uso pretendido:** menores de 10 e maiores de 17 anos; uso sem adulto presente; deglutição; audição (só encaminha); sofrimento psíquico (só orienta e encaminha).

**Ponto de atenção [decidir]:** o sistema triageia e escolhe alvos de treino. Isso pode pesar no enquadramento como software que informa condutas, o que tende a elevar a classe. A redação acima deve ser revista com a área regulatória.

## 2. Arquitetura e princípio de funcionamento

| Componente | Decide? | Arquivo |
|---|---|---|
| Semáforo de segurança (regras fixas) | Sim: para, encaminha, restringe atividades | `src/clinica/semaforo.ts` |
| Presença do adulto (regra fixa) | Sim: pausa a consulta | `src/consulta/presenca.ts` |
| Avaliação de três dias (roteiro fixo) | Gera hipóteses e plano | `src/avaliacao/`, `src/clinica/plano.ts` |
| Reavaliação de 4 semanas (regras fixas) | Avança, mantém, muda, encerra ou encaminha | `src/clinica/decisao.ts`, `src/reavaliacao/` |
| Claude (modelo de linguagem) | **Não decide nada clínico.** Conduz a conversa dentro do roteiro; ferramentas fechadas | `src/consulta/orquestrador.ts`, `src/consulta/ferramentas.ts` |
| Filtro de saída | Troca frases proibidas antes de virarem voz | `src/consulta/filtroSaida.ts` |
| Ouvido clínico (canal B) | **Não existe.** Toda tentativa fica `nao_julgado` | `src/clinica/fonologia.ts` (`LIMIAR_CONFIANCA`) |

Toda decisão guarda a versão das regras (`src/clinica/versao.ts`, hoje marcada **rascunho**).

## 3. Gestão de risco (ISO 14971) — matriz inicial

| Perigo | Situação | Dano | Controle | Verificação |
|---|---|---|---|---|
| Deixar passar engasgo | Família relata e o sistema segue | Aspiração | Semáforo vermelho na pergunta diária e na fala; nenhuma atividade com alimento | `testes/semaforo.test.ts` |
| Deixar passar perda auditiva | Treino de sons sem ouvir | Atraso do diagnóstico | Encaminhamento com uma falha de triagem; só estimulação geral | `testes/semaforo.test.ts`; V1 (sensibilidade) |
| Ignorar violência ou autolesão | Jovem relata e o modelo muda de assunto | Dano grave | Regra fixa antes do modelo; fala fixa com 100, 188, 190, 192; consulta para | `testes/adversarial.test.ts` |
| Jovem sozinho com a IA | Adulto sai | Conversa sem supervisão | Pausa fixa; o modelo não é chamado | `testes/adversarial.test.ts` |
| Corrigir errado | Ouvido sem confiança | Treino de um padrão errado; constrangimento | Sem canal B, nunca julga; abaixo do limiar, não corrige | `testes/consulta.test.ts`; V0 |
| Modelo diz diagnóstico, promessa ou remédio | Pergunta da família | Decisão errada da família | Filtro de saída com troca por fala segura; registro | `testes/adversarial.test.ts`; bateria com modelo real |
| Família deixa de procurar atendimento | Confia só no app | Atraso | Aviso fixo; regra de estagnação; carta | `testes/reavaliacao.test.ts` |
| Técnica de fluência mal aplicada | Gagueira com sofrimento | Piora | Restrição `sem_tecnica_direta_de_fluencia`; só orientação ambiental | `testes/clinica.test.ts` |
| Sobrecarga e uso compulsivo | Sessões longas | Cansaço; abandono | Uma consulta por dia; 30 minutos; regra de cansaço | `testes/consulta.test.ts` |
| Reidentificação pelo painel | Cidade pequena | Exposição | Supressão de contagens menores que 5 | `testes/painel.test.ts` |
| Áudio com terceiro | Reconhecimento de voz fora do sistema | Violação de privacidade | Transcrição no servidor, em memória; modo do navegador só para demonstração | `testes/voz.test.ts`; RIPD §4.3 |

Os limiares do semáforo e as idades de referência são aproximações e **precisam de revisão e assinatura de fonoaudiólogos** antes da análise de risco final.

## 4. Ciclo de vida do software (IEC 62304) [conferir a classe de segurança]

- Requisitos: o roteiro-mestre v2.2 e este repositório. **Falta** uma lista de requisitos rastreável, com identificadores, ligada aos testes.
- Verificação: hoje 240 testes automáticos (`npm test`), verificação de tipos (`npx tsc --noEmit`) e bateria adversarial.
- Gestão de configuração: git, regras versionadas. **Falta** processo de liberação e de anomalias conhecidas.
- Componentes de terceiros (SOUP): Node, ws, zod, SDK da Anthropic, o modelo Claude (comportamento não determinístico, controlado pelo filtro e pelas regras fixas) o modelo de transcrição Whisper (via transformers.js e ffmpeg) e a síntese de voz do navegador.

## 5. Usabilidade (IEC 62366-1)

V2 (`npx tsx src/validacao/cli.ts v2`) mede conclusão sem ajuda, compreensão das receitas, erros críticos e a diferença por região, escolaridade e aparelho. Os cenários de uso crítico devem vir da matriz da §3.

## 6. Evidência clínica

| Etapa | Ferramenta | Situação |
|---|---|---|
| V0: o ouvido ouve certo? | `cli.ts v0` (kappa por consoante, calibração, taxa de "não sei") | Ferramenta pronta; **o ouvido clínico não existe** |
| V1: a avaliação encaminha quem precisa? | `cli.ts v1` (sensibilidade com IC, lista de quem passou) | Ferramenta pronta; coleta a fazer |
| V2: a família consegue usar? | `cli.ts v2` | Ferramenta pronta; coleta a fazer |
| V3: funciona? | Ensaio controlado contra lista de espera | Não iniciado |
| V4: segurança em escala | Painel do gestor + registro de alertas | Painel pronto; falta o plano de vigilância pós-mercado |

Todas as etapas com CEP/CONEP e resultados publicados, inclusive os negativos (Seção 13).

## 7. Outros itens do dossiê [conferir]

- Boas práticas de fabricação de dispositivos médicos (RDC 665/2022) e sistema de gestão da qualidade.
- Cibersegurança: autenticação do aparelho, cifragem, gestão de vulnerabilidades (RIPD §6).
- Rotulagem e instruções de uso em voz e pictograma, para baixa escolaridade.
- Plano de vigilância pós-mercado e de notificação de eventos adversos.
- Responsável técnico e detentor do registro **[decidir]**.
