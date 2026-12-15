# Florzinha · vendas, estoque e vitrine

Sistema da loja de maquiagem **Florzinha**, feito para ser usado no iPhone:

- **Gestão** (`site/admin/`) — vender lendo o código de barras pela câmera, cadastro de
  produtos, entradas, saídas e contagem de estoque, resumo de vendas e exportação para planilha.
- **Vitrine** (`site/`) — página pública que mostra só o que está em estoque e monta o pedido
  pelo WhatsApp.
- **Logo** (`site/img/`) — `logo.svg`, `logo-vertical.svg`, `logo-branca.svg`, `marca.svg`,
  `icone.svg` e versões PNG.

## Como funciona

| Parte | Tecnologia |
|---|---|
| Páginas | HTML, CSS e JavaScript puro (sem etapa de build); pode ser hospedado em qualquer serviço de site estático com HTTPS |
| Dados | Supabase (Postgres + login + armazenamento das fotos) |
| Leitor | `BarcodeDetector` nativo quando existe; no Safari do iPhone usa ZXing em WebAssembly (`site/vendor/`) |

Regras importantes do banco (`supabase/migrations/0001_florzinha.sql`):

- O visitante da vitrine lê apenas nome, marca, cor, descrição, preço, foto e a situação
  (`disponivel`, `ultimas`, `esgotado`). **Custo e quantidade exata nunca saem do banco.**
- Só quem está na tabela `staff` enxerga a gestão. Criar uma conta não dá acesso: é preciso
  o código de instalação (primeira pessoa) ou um convite da dona da loja.
- O saldo de estoque só muda pelas funções `create_sale`, `cancel_sale` e `stock_move`,
  que gravam a venda, os itens e o histórico na mesma transação.
- Na entrada com custo informado, o custo do produto vira a média ponderada do estoque.

## Colocar no ar

1. **Banco**: crie um projeto no Supabase e rode o arquivo `supabase/migrations/0001_florzinha.sql`
   (SQL Editor). Depois defina o código de instalação (troque `MEU-CODIGO-1234` por um código seu,
   só letras e números contam):

   ```sql
   insert into private.setup (code_hash)
   values (encode(sha256(convert_to(upper(regexp_replace('MEU-CODIGO-1234', '[^A-Za-z0-9]', '', 'g')), 'UTF8')), 'hex'));
   ```

2. **Ligação**: em `site/js/config.js`, preencha `supabaseUrl` e `supabaseKey` (a chave
   *publishable*; ela é pública por natureza).
3. **Hospedagem**: publique a pasta `site/` em um serviço com HTTPS (a câmera só funciona em HTTPS).
4. **Supabase › Authentication › URL Configuration**: coloque o endereço da gestão
   (`https://…/admin/`) em *Site URL*, para os links de confirmação de e-mail e de troca de
   senha voltarem ao lugar certo. Mantenha *Confirm email* ligado.
5. **Primeiro acesso**: abra `…/admin/`, toque em *Criar conta*, confirme o e-mail, entre e
   informe o código de instalação. Essa pessoa vira a dona da loja; as demais entram por
   convite em *Mais › Equipe*.

No iPhone, abra a gestão no Safari e use *Compartilhar › Adicionar à Tela de Início* para
ter o ícone da Florzinha como aplicativo.

## Uso no dia a dia

- **Vender**: *Escanear produto* lê um item por vez (o mesmo código só conta de novo depois
  de sair da frente da câmera; use o **+** para mais unidades). Também dá para buscar pelo
  nome ou usar um leitor USB/Bluetooth no campo de busca.
- **Estoque**: *Entrada* para mercadoria que chegou, *Saída* para perda, brinde ou uso,
  *Contagem* para acertar o saldo com a prateleira.
- **Vitrine**: cada produto tem as chaves *Mostrar na vitrine* e *Destaque*. Produto sem
  estoque some sozinho (ou aparece como “Esgotado”, se a loja preferir).

## Pastas

```
florzinha/
├── site/               páginas publicadas (vitrine em /, gestão em /admin/)
│   ├── css/  js/  img/  fonts/  vendor/
├── supabase/migrations esquema do banco
└── tools/build-logo.cjs gera os SVGs da logo (texto convertido em curvas)
```

Bibliotecas incluídas em `site/vendor/`: `@supabase/supabase-js` 2.120.0,
`barcode-detector` 3.2.6 e `zxing-wasm` 3.1.9. Fonte: Outfit (SIL Open Font License).
