# Florzinha · vendas, estoque e vitrine

Sistema da loja de maquiagem **Florzinha**, feito para ser usado no iPhone e no balcão da loja física:

- **Gestão** (`site/admin/`) — vender lendo o código de barras pela câmera ou por leitor USB/Bluetooth,
  cadastro de produtos com fotos, entradas, saídas e contagem de estoque, caixa (abertura, sangria,
  suprimento e fechamento), comprovante e etiquetas impressos, resumo de vendas e exportação para planilha.
- **Vitrine** (`site/`) — página pública que mostra só o que está em estoque e monta o pedido
  pelo WhatsApp.
- **Manual da dona** (`site/manual/`) — passo a passo ilustrado de todo o sistema, na web em
  `/manual/` e em PDF (`manual-florzinha.pdf`). A tela *Mais* da gestão tem o botão *Manual de uso*.
- **Logo** (`site/img/`) — `logo.svg`, `logo-vertical.svg`, `logo-branca.svg`, `marca.svg`,
  `icone.svg` e versões PNG.

## Como funciona

| Parte | Tecnologia |
|---|---|
| Páginas | HTML, CSS e JavaScript puro (sem etapa de build); pode ser hospedado em qualquer serviço de site estático com HTTPS |
| Dados | Supabase (Postgres + login + armazenamento das fotos) |
| Leitor | `BarcodeDetector` nativo quando existe; no Safari do iPhone usa ZXing em WebAssembly (`site/vendor/`) |

Regras importantes do banco (`supabase/migrations/`, rodar na ordem 0001 → 0002 → 0003 → 0004):

- O visitante da vitrine lê apenas nome, marca, cor, descrição, preço, foto e a situação
  (`disponivel`, `ultimas`, `esgotado`). **Custo e quantidade exata nunca saem do banco.**
- Só quem está na tabela `staff` enxerga a gestão. Criar uma conta não dá acesso: é preciso
  o código de instalação (primeira pessoa) ou um convite da dona da loja.
- O saldo de estoque só muda pelas funções `create_sale`, `cancel_sale` e `stock_move`,
  que gravam a venda, os itens e o histórico na mesma transação.
- Na entrada com custo informado, o custo do produto vira a média ponderada do estoque.
- Só um caixa aberto por vez; toda venda feita com ele aberto entra no caixa. O dinheiro
  esperado na gaveta é calculado no banco (troco inicial + vendas em dinheiro + suprimentos − sangrias).
- Cada produto tem até 6 fotos (`images`); a primeira é a capa e o banco a mantém em `image_url`.
  Só a equipe envia ou apaga fotos no armazenamento.
- O celular-leitor conversa com o balcão por canais privados do Supabase Realtime
  (`leitor:<código>`); a regra em `realtime.messages` deixa só a equipe entrar, ler e enviar.

## Colocar no ar

1. **Banco**: crie um projeto no Supabase e rode os arquivos de `supabase/migrations/` em ordem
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

- **Fotos**: no cadastro do produto, *Adicionar fotos* abre a câmera ou a galeria do iPhone
  (dá para escolher várias de uma vez, até 6). A primeira é a capa; toque em ★ para trocar e em ×
  para remover. No computador também dá para arrastar arquivos ou colar uma imagem copiada.
  As fotos são reduzidas para no máximo 1200 px antes do envio. Em *Produtos*, o aviso
  “sem foto” e o filtro *Sem foto* mostram o que ainda falta fotografar.

## Loja física

- **Caixa**: abra o caixa com o troco inicial antes de vender (a faixa no topo de *Vender*
  mostra a situação). Em *Ver caixa*: **Sangria** (retirar dinheiro), **Suprimento** (reforçar o
  troco) e **Fechar** — conte o dinheiro da gaveta e o sistema mostra falta ou sobra. O fechamento
  e os caixas anteriores ficam em *Resumo*.
- **Leitor USB/Bluetooth**: na tela *Vender* é só bipar, sem clicar em nada; o produto entra na
  venda. Código desconhecido oferece o cadastro.
- **Celular como leitor**: no computador ou tablet do balcão, *Vender › Celular como leitor*
  mostra um QR code. No celular, aponte a câmera para ele e abra o link (ou, no app,
  *Vender › Celular como leitor › Ler QR do balcão*). Cada produto bipado no celular entra na
  venda do balcão, e o celular mostra o que entrou e o total. O balcão guarda o código; o celular
  lembra o último balcão (*Reconectar*). *Trocar código* desconecta os celulares antigos.
  O leitor do app lê código de barras e QR code.
- **Comprovante**: *Imprimir* depois da venda (ou na venda em *Resumo*). Papel 58 mm, 80 mm
  ou A4 e impressão automática em *Mais › Impressão neste aparelho*; CNPJ e rodapé em
  *Mais › Dados da loja*. **É um comprovante sem valor fiscal**: emissão de NFC-e não está incluída.
- **Etiquetas**: em *Produtos › Etiquetas* ou no botão *Etiqueta* do produto. Folha A4 com
  65 etiquetas (38,1 × 21,2 mm, tipo Pimaco A4351/A4251) ou rolo de 40 × 25 mm. Produto sem
  código ganha um **código interno** (EAN-13 começando com 200, botão *Gerar*).
- **Balcão**: em telas a partir de 900 px (tablet deitado ou computador), a venda e o
  carrinho ficam lado a lado.
- No iPhone, se a impressão não abrir pelo ícone da Tela de Início, use a gestão pelo Safari
  (AirPrint).

## Pastas

```
florzinha/
├── site/               páginas publicadas (vitrine em /, gestão em /admin/, manual em /manual/)
│   ├── css/  js/  img/  fonts/  vendor/
├── supabase/migrations esquema do banco
└── tools/build-logo.cjs gera os SVGs da logo (texto convertido em curvas)
```

Bibliotecas incluídas em `site/vendor/`: `@supabase/supabase-js` 2.120.0,
`barcode-detector` 3.2.6, `zxing-wasm` 3.1.9 e `qrcode-generator` 2.0.4 (MIT, em `vendor/qrcode.js`). Fonte: Outfit (SIL Open Font License).
