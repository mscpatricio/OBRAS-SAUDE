# Como seguir

Escrito em 04/12/2026, depois da avaliação de mercado do projeto. Vale até a decisão do passo 3.

## Por que este roteiro existe

- A Embarcadero lançou em 28/05/2026 o Kai, agente de IA dentro do RAD Studio que gera código e telas, compila e
  corrige erros de build. Ele exige licença ativa de RAD Studio, Delphi ou C++Builder.
- Ferramentas genéricas de código também escrevem Pascal e chamam o `lazbuild` em ciclo.
- Portanto "gerar, compilar e corrigir" não diferencia mais o produto. O que pode diferenciar: **não depender da
  licença da Embarcadero** e **trazer sistemas Delphi antigos para Free Pascal/Lazarus**.

Nada disso está decidido. Os dois testes abaixo existem para decidir com evidência, não por opinião.

## Passo 1 — fechar a Fase 3 com modelo de verdade (meio dia)

1. `pnpm install` e `pnpm dev`.
2. Criar um projeto; no chat, abrir Ajustes e informar a chave da API da Anthropic (ou escolher o Ollama).
3. Modo Arquiteto: "Um cadastro de clientes com nome, e-mail e telefone, guardado em SQLite, com busca por nome."
4. Aprovar o plano e deixar o Construtor trabalhar.
5. Anotar em `docs/ESTADO.md`: compilou? em quantas tentativas? o programa grava e lê? onde o modelo errou?
   O registro de cada pedido fica em `.pascalina/log/` dentro do projeto.

Pronto quando: o cadastro compila e roda sem ninguém editar código à mão. Se não chegar lá, os erros anotados viram
ajuste dos prompts em `packages/agent/src/prompts/` antes de qualquer outra coisa.

## Passo 2 — teste de migração (um a dois dias)

1. Escolher um sistema Delphi antigo, real e pequeno: 5 a 15 formulários, com banco de dados, de preferência com
   algum componente de terceiros (relatório, grade, acesso a banco). Trabalhar sobre uma cópia.
2. Tentar levá-lo para Lazarus com o agente ajudando, convertendo `.dfm` em `.lfm` e VCL em LCL.
3. Medir e anotar:
   - quantos formulários abrem no designer sem ajuste manual;
   - quantas units compilam sem ajuste, e em quantas tentativas as demais;
   - o que não tem equivalente na LCL (cada componente de terceiros, cada API só de Windows);
   - horas gastas, comparadas com a estimativa de fazer tudo à mão.

O que o projeto já tem para isso: leitor e gravador de `.lfm` (o `.dfm` em texto usa quase o mesmo formato), o laço
de compilar e corrigir com commit antes de cada build, e a conferência entre formulário e unit.
O que não tem: importar projeto Delphi (`.dpr`, `.dproj`), ler `.dfm` binário, tabela de equivalência VCL → LCL.

## Passo 3 — decidir

| Resultado do passo 2 | Caminho |
| --- | --- |
| Mais da metade dos formulários e units passa com pouco ajuste | **Migração.** A Fase 4 passa a ser "importar projeto Delphi": `.dpr`/`.dfm`, tabela VCL → LCL, relatório do que não converte. Diagrama de classes vira apoio dessa fase. |
| Trava em componentes de terceiros na maior parte dos casos | **Projetos novos**, como no plano original, com foco em ensino (o autor é professor; o modo Professor já existe). Fase 4 segue como está em `CLAUDE.md`. |

Registrar a decisão em `docs/ESTADO.md` e, se for migração, reescrever a lista de fases em `CLAUDE.md`.

## Pendências que valem nos dois caminhos

- **Nome.** O nome anterior lembrava demais a marca Delphi e foi trocado por "Pascalina Studio" (a pascalina é a
  calculadora de Blaise Pascal). Uma busca na web não achou produto com esse nome, mas **isso não é busca de marca**:
  antes de divulgar, consultar o INPI (classes 9 e 42) ou um agente de marcas. Para trocar de novo, basta substituir
  "pascalina" no repositório, respeitando maiúsculas; os testes cobrem a troca.
- **Windows.** Nada foi rodado em Windows, que é onde o público está. Primeira sessão em máquina Windows:
  `pnpm install`, `pnpm toolchain --baixar`, `pnpm test`, `pnpm dev`.
- **Repositório próprio.** O projeto vive numa subpasta de outro repositório; a CI em `.github/` só roda quando ele
  estiver na raiz de um repositório seu.
- **Documento de origem.** A especificação original (artefato "PROMPT-PASCALINA-STUDIO-CLAUDE-CODE") já usa o nome
  novo, mas ainda traz a visão de negócio antiga; atualizar depois da decisão do passo 3.
