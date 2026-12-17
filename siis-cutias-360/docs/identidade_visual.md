# Identidade visual – paleta de Cutias (AP)

A interface do SIIS usa cores tiradas dos símbolos oficiais do município, para que a ferramenta pareça da casa e não um painel genérico.

![Paleta](identidade/paleta_cutias.png)

## De onde vêm as cores

| Cor | Hex | Origem | Uso no SIIS |
|---|---|---|---|
| Verde da bandeira | `#00923F` | Faixas verdes da bandeira municipal | Preenchimento do limite do município no mapa; detalhe de marca |
| Verde da marca | `#157A28` | Letreiro "CUTIAS" da marca da Prefeitura | Links, linhas principais dos gráficos, títulos dos relatórios em Word |
| Verde de ação | `#1D6630` (≈ `oklch(0.43 0.115 149)`) | Mesmo matiz, escurecido para texto branco ler bem (contraste AA) | Botão principal, menu ativo, painel de entrada, ícone do app |
| Azul Araguari | `#017CBF` | Mapa/rio na bandeira | Segunda série dos gráficos, unidades de saúde no mapa, homens na pirâmide |
| Azul claro | `#77C6F6` | Água na bandeira | Reserva (não usada em texto) |
| Ouro do brasão | `#E5C24A` | Campo amarelo do brasão | Detalhe do ícone; nunca em texto (contraste insuficiente) |
| Ouro para texto/gráfico | `#9A7A1C` (≈ `oklch(0.6 0.12 85)`) | Ouro escurecido para contraste 3:1 em gráficos | Terceira série, mulheres na pirâmide, microáreas no mapa |

Cores extraídas por amostragem de pixels das imagens oficiais (as imagens são JPG/PNG, não há arquivo vetorial com cores declaradas). O município não publica um manual de marca nem descrição heráldica com cores; ao receber um, ajuste os valores em `frontend/src/index.css` (bloco `:root`) — os componentes usam só os tokens semânticos e mudam sozinhos.

O que **não** vem da bandeira, de propósito:
- **Verde de "dentro da meta"** foi puxado para um verde-azulado (`oklch(0.46 0.085 168)`), para não se confundir com o verde da marca. O semáforo sempre leva também forma e texto.
- **Âmbar da faixa DEMONSTRAÇÃO** continua âmbar, com borda tracejada, para que dado fictício nunca pareça elemento de marca.

## Fontes

- Bandeira: [Wikimedia Commons – Bandeira de Cutias, AP.jpg](https://commons.wikimedia.org/wiki/File:Bandeira_de_Cutias,_AP.jpg). Autor: Prefeitura de Cutias. Licença: domínio público (PD-BrazilGov). Cópia em `docs/identidade/bandeira_cutias_ap.jpg`.
- Brasão: [Wikimedia Commons – Brasão de Cutias, AP.jpg](https://commons.wikimedia.org/wiki/File:Bras%C3%A3o_de_Cutias,_AP.jpg) e [página de símbolos da Prefeitura](https://cutias.ap.gov.br/simbolos.php).
- Marca da Prefeitura: cabeçalho de [cutias.ap.gov.br](https://cutias.ap.gov.br/) ("Prefeitura de Cutias – Trabalhando pelo bem da nossa gente").

## O que fica de fora até haver autorização

Brasão, bandeira e marca da Prefeitura **não aparecem na interface**: só as cores. Mostrar o brasão ou o logotipo faria a demonstração parecer um produto oficial da Prefeitura. Quando o município contratar e autorizar por escrito, o brasão pode entrar no cabeçalho e na capa dos relatórios.
