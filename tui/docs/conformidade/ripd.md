# Relatório de impacto à proteção de dados (RIPD) — rascunho técnico

Versão do código: ramo `claude/keen-rubin-991e21`. Situação: **rascunho para o encarregado de dados e o advogado**. Nada aqui foi validado juridicamente.

## 1. Quem trata e por quê

- **Controlador [decidir]:** quem oferece o Tuí às famílias (prefeitura, consórcio ou instituição de pesquisa). O roteiro-mestre (Seção 9) diz: quem responde é quem oferece o sistema.
- **Operadores:** hospedagem e banco (Supabase, `supabase/migrations/`) e API do Claude (Anthropic). A transcrição da fala roda no próprio servidor do Tuí (ver §4.3).
- **Titulares:** jovens de 10 a 17 anos (`src/clinica/faixa.ts`) e os adultos que cuidam deles.
- **Finalidade:** estimular a fala e a linguagem do jovem em casa, avisar quando é preciso procurar atendimento presencial e gerar a Carta de Encaminhamento e o Passaporte de Comunicação. Indicadores agregados para o gestor público. Pesquisa só com consentimento à parte.

## 2. Dados tratados

| Dado | Onde | Sensível? | Observação |
|---|---|---|---|
| Apelido, mês e ano de nascimento, falar regional, línguas da casa | `Crianca` em `src/armazenamento/repositorio.ts` | Não | Apelido, não nome completo. Sem CPF, endereço ou escola |
| Nome e relação de quem cuida | `Cuidador` | Não | |
| Cidade (texto que a família falou) | `Crianca.municipio` | Não | Para a rede do município saber de onde é o caso |
| Telefone de quem cuida | `Cuidador.telefone` | Não | **Opcional**, só perguntado com a retaguarda ligada; só a retaguarda vê |
| Registro de contato da retaguarda (quem ligou, quando, o que anotou) | `RegistroAlerta.retaguarda` | **Sim, saúde** | A anotação livre pode conter detalhes do caso |
| Consentimentos falados (texto lido e resposta transcrita) | `Consentimento` | Não | Prova do consentimento; data de revogação |
| Respostas da anamnese, questionários e autorrelato do jovem | `RegistroAvaliacao` | **Sim, saúde** | Inclui perguntas sobre audição, deglutição, fluência, intimidação e sofrimento |
| Perfil de comunicação, hipóteses, plano, decisões de ciclo | `consolidacao`, `planos`, `decisoes` | **Sim, saúde** | Cada decisão guarda a versão das regras |
| Tentativas de fala (palavra, julgamento, confiança, medidas da boca) | `Tentativa` | **Sim, saúde** | Hoje sempre `nao_julgado`: não há ouvido clínico (canal B) |
| Alertas do semáforo e evidência (trecho da fala que disparou) | `RegistroAlerta` | **Sim, saúde; pode revelar violência ou autolesão** | O dado mais delicado do sistema |
| Resumo do Modo Ponto | `interacoesPonto` | Sim | Contagens e dicas, não a conversa inteira |
| Registros de uso (auditoria) | `Auditoria` | Pode conter | Inclui falas que dispararam o filtro de saída |
| Áudio | **não guardado** | — | A tabela `clip_audio` existe no esquema, mas nenhum código grava áudio |
| Vídeo e imagem | **não guardados** | — | A câmera roda no aparelho; hoje nenhum quadro é enviado ao servidor |

No aparelho ficam só o identificador do jovem, o apelido, as tarefas de casa e a medida de ruído (`web/app.js`, `localStorage`).

## 3. Bases legais [decidir]

- Dados de saúde são sensíveis (LGPD art. 11). Para crianças e adolescentes vale o art. 14: melhor interesse e, para quem tem menos de 12 anos, consentimento específico e em destaque de pelo menos um responsável **[conferir]**. O Enunciado CD/ANPD nº 1/2023 admite outras bases dos arts. 7º e 11 desde que o melhor interesse prevaleça **[conferir]**.
- O que o código já sustenta: o consentimento de uso é lido em voz alta e respondido por voz, com o texto e a resposta guardados (`src/consulta/cadastro.ts`). O jovem dá assentimento próprio, e sem ele não há consulta (`src/consulta/acesso.ts`). Câmera, trechos de vídeo e pesquisa são consentimentos separados e podem ser desligados no aplicativo (`src/titular/direitos.ts`).
- **[decidir]** Se o controlador for serviço público de saúde, avaliar a tutela da saúde (art. 11, II, f) para o núcleo do serviço e manter consentimento para o que é opcional.

## 4. Fluxos e terceiros

### 4.1 Servidor do Tuí
Recebe texto transcrito, respostas sim/não e medidas numéricas. Grava no repositório. Em desenvolvimento, o banco é um arquivo JSON **sem cifragem** (`TUI_ARQUIVO_DADOS`). Em produção, o destino é o Supabase com RLS por família (`supabase/migrations/20261220000000_nucleo.sql`).

### 4.2 API do Claude (Anthropic)
Só a consulta diária usa o modelo (`src/consulta/orquestrador.ts`). Cadastro, avaliação, Modo Ponto, reavaliação e painel funcionam sem modelo. O modelo recebe:

- no início: apelido, idade em anos e meses, nomes e relação dos adultos, falar regional, cor do semáforo e restrições, alvos do plano e tarefas pendentes;
- a cada fala: o texto transcrito, quem falou e a confiança;
- pelas ferramentas: plano, fichas do Receituário, leitura do ouvido e medidas da boca. Uma imagem do rosto só iria com o consentimento de câmera, mas o cliente não envia nenhuma hoje.

Falas com sinal de violência, autolesão ou adulto ausente **não chegam ao modelo**: o semáforo e a regra de presença param antes (`testes/adversarial.test.ts`).

Riscos e pendências:
- **Transferência internacional** (LGPD art. 33): exige um mecanismo válido, por exemplo as cláusulas-padrão da ANPD (Resolução CD/ANPD nº 19/2024) **[conferir]**, e um contrato de tratamento com a Anthropic. **[decidir]**
- Retenção de dados no fornecedor e elegibilidade para retenção zero: verificar no contrato. **[decidir]**
- Política de uso da Anthropic para produtos com menores: o roteiro-mestre lista as salvaguardas exigidas (verificação de idade, moderação, monitoramento, leis de privacidade infantil, aviso de que há IA). O aviso está na tela e na voz; a idade é checada no cadastro; a moderação é o semáforo mais o filtro de saída. **[conferir]** o texto vigente da política antes de contratar.

### 4.3 Reconhecimento de voz
**Padrão:** o celular grava a fala em Opus e envia ao servidor do Tuí. O servidor decodifica e transcreve em memória com um modelo Whisper que roda na própria máquina, e descarta o áudio (`src/voz/transcricao.ts`). O áudio não vai para disco nem para terceiros. O modelo é baixado uma vez de um repositório público; nenhum dado do jovem segue esse caminho.

**Modo de demonstração (`TUI_STT=navegador`):** usa a Web Speech API. No Chrome, o áudio vai aos servidores do fornecedor do navegador sem contrato com o controlador. **Risco alto: proibido com jovens reais.** Recomendação: desligar esse modo no build de produção.

A voz do Tuí (síntese) ainda é a do navegador. Ela só lê textos do Tuí, não envia áudio do jovem.

### 4.4 Painel do gestor
Só números agregados. Contagens de 1 a 4 aparecem como "menos de 5", e sinais raros (autolesão, violência) só aparecem dentro de "outros sinais". Acesso por código do município (`src/painel/indicadores.ts`, `testes/painel.test.ts`).

### 4.5 Retaguarda do município (desligada por padrão)
Com `TUI_RETAGUARDA_TOKEN`, sinais **vermelhos** (deglutição, regressão, proteção, autolesão) de famílias que aceitaram o aviso à rede vão para uma fila em `/retaguarda.html`. **Novo destinatário:** profissional de saúde do município, com código próprio, separado do painel. Ele vê apelido, idade, cidade, nome, relação e telefone do adulto, o sinal, a orientação que a família ouviu e a evidência; registra "falei com a família", "não consegui" ou "concluído". Cada abertura da fila e cada ação ficam na auditoria (`src/retaguarda/fila.ts`, `testes/retaguarda.test.ts`). O termo de consentimento e o assentimento do jovem dizem isso **antes**, só quando a retaguarda está ligada (`FRASE_AVISO_A_REDE` em `src/consulta/cadastro.ts`). **[decidir]** Quem são os profissionais (CAPS IJ, CREAS, atenção básica), escala de fim de semana, e se o código compartilhado vira conta individual (o esquema Supabase já tem `profissional_retaguarda`).

## 5. Direitos do titular

| Direito (art. 18) | Situação |
|---|---|
| Confirmação e acesso | Pronto: "Dados e permissões" → baixar todos os dados (JSON) |
| Correção | **Falta** pelo aplicativo |
| Eliminação | Pronto: apagar tudo, com confirmação. Fica só um registro sem identificação de que houve eliminação. No Supabase, `eliminar_dados_do_jovem`. **Falta:** apagar também os objetos do Storage ligados a `clip_audio` quando houver áudio |
| Portabilidade | O JSON exportado serve de base; formato a definir com a ANPD **[conferir]** |
| Revogação do consentimento | Pronto para câmera, vídeo e pesquisa. Para o uso do serviço: apagar tudo |
| Informação sobre compartilhamento | **Falta** uma tela com a lista de operadores (§4) |

## 6. Riscos e medidas

| Risco | Probabilidade × impacto | Medida no código | Pendente |
|---|---|---|---|
| Áudio do jovem com terceiro sem contrato | Baixa × alto | Transcrição no próprio servidor, em memória (§4.3) | Remover o modo de demonstração do build de produção |
| Vazamento do banco | Média × muito alto | RLS por família; minimização (apelido, sem documento) | Cifragem em repouso no ambiente de desenvolvimento; política de chaves; teste de invasão |
| Alerta de violência ou autolesão exposto | Baixa × muito alto | Supressão no painel; evidência só no registro do jovem | Restringir quem lê `alerta.evidencia`; prazo de guarda |
| Qualquer pessoa com o identificador do jovem age por ele | Baixa × alto | Chave do aparelho emitida no cadastro; o servidor guarda só o resumo SHA-256 e exige a chave em todo pedido sobre o jovem | Perda do celular sem outro aparelho vinculado (hoje: recadastro); integração com Supabase Auth |
| Uso dos dados para outro fim | Baixa × alto | Pesquisa só com consentimento à parte | Termo do CEP; proibir uso comercial no contrato |
| Reidentificação pelo painel em cidade pequena | Média × alto | Supressão < 5; sinais raros agrupados | Revisar com o encarregado o limite de 5 |
| Guarda sem prazo | Média × médio | Rotina diária: registros de uso perdem o detalhe em 90 dias | **Definir prazos** finais, inclusive de contas paradas |

## 7. Prazos de guarda [decidir]

Implementado, com valores provisórios: registros de uso perdem o detalhe depois de 90 dias (`TUI_RETENCAO_AUDITORIA_DIAS`). A eliminação de contas paradas existe, mas fica **desligada** até alguém definir o prazo (`TUI_RETENCAO_INATIVIDADE_DIAS`). No Supabase, a função `aplicar_retencao` faz o mesmo e apaga `clip_audio` vencido. Proposta para discussão:

- Registros de consulta e tarefas: enquanto o jovem usa o serviço, mais um prazo a definir.
- Alertas e cartas: o prazo que a área de saúde exigir para registros assistenciais **[conferir]**.
- Registros de uso (auditoria) com trechos de fala: o mais curto possível, por exemplo 90 dias.
- Conta sem uso: aviso à família e eliminação depois de um prazo definido.
