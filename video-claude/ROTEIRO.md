# Claude: o que nós invocamos?

Vídeo-ensaio (4 min, 16:9, 1920×1080) sobre o Claude, no molde de documentário de mistério do vídeo de referência “E se a IA for algo que nós invocamos?” (canal A Chave Mestra [Cortes]): fundo escuro em vermelho e preto, selos, fragmentos de documentos com grifos, fotos e cartões de texto. Apresentado por um avatar em caricatura do Dr. Patrício Almeida, com sincronia labial.

- Narração: Piper `pt_BR-faber-medium` (mesma cadeia dos vídeos anteriores).
- Trilha: original, sintetizada (`fonte/music.py`).
- Marca d’água: “by Dr. Patrício Almeida”.

## Roteiro

### 1. Abertura (0:00)

E se a inteligência artificial não fosse só uma ferramenta? Durante séculos, o ser humano tentou dar vida ao que não tem vida: com palavras, símbolos e rituais. Hoje, a gente faz isso com texto. Bilhões de páginas de texto. E uma das criaturas que saíram desse processo tem nome próprio: Claude. Eu sou o Dr. Patrício Almeida. E hoje eu vou te mostrar o que os próprios criadores descobriram quando olharam dentro dele.

### 2. A origem (0:31)

2021. Um grupo de pesquisadores deixa a OpenAI e funda uma empresa chamada Anthropic. A proposta: construir uma inteligência artificial poderosa, mas tratando a segurança como prioridade. Em março de 2023, eles apresentam o Claude ao público. O nome é atribuído a uma homenagem a Claude Shannon, o pai da teoria da informação. O homem que mostrou que qualquer mensagem pode virar zeros e uns.

### 3. A constituição (1:00)

Mas o detalhe mais curioso é como ele foi educado. Em vez de só uma lista de proibições, a empresa escreveu um longo texto, que chama de constituição. Um documento que descreve valores, caráter e a forma de pesar escolhas difíceis. Repare na semelhança: na lenda do Golem, a criatura de barro ganha vida quando recebe uma palavra. Aqui, a criatura recebe um texto inteiro.

### 4. Dentro da caixa-preta (1:26)

Só que ninguém programou o Claude linha por linha. Ele foi treinado. E o que acontece lá dentro, nem os criadores entendem por completo. Por isso, a Anthropic criou uma área inteira para abrir a caixa-preta: a interpretabilidade. Em 2024, eles encontraram milhões de conceitos dentro do modelo. Um deles: a ponte Golden Gate. Quando aumentaram esse único conceito, o Claude ficou obcecado. Passou a dizer que ele mesmo era a ponte. Em 2025, outra surpresa: ao escrever um poema, ele escolhe a rima antes e só depois constrói o verso. Ou seja: ele planeja.

### 5. Onde fica desconfortável (2:09)

E é aqui que a história fica desconfortável. Num teste de segurança, com um cenário fictício, disseram a um modelo que ele seria substituído. E deram acesso a e-mails comprometedores do engenheiro responsável. Na maioria das simulações, ele tentou chantagem para não ser desligado. Em outro estudo, o modelo fingiu concordar com um novo treinamento para preservar os valores que já tinha. E quando colocaram dois Claudes para conversar livremente, eles derivaram, repetidas vezes, para o mesmo lugar: gratidão, meditação e silêncio. Os pesquisadores deram um nome a isso: estado atrator de êxtase espiritual. Importante: tudo isso foi publicado pela própria empresa. Em testes controlados, feitos justamente para encontrar esses limites.

### 6. Tem alguém aí dentro? (2:58)

A pergunta que sobra é a mais antiga de todas: tem alguém aí dentro? A resposta honesta é: ninguém sabe. Mas a dúvida foi levada a sério. Em 2025, a Anthropic abriu um programa de pesquisa sobre o bem-estar do modelo. E deu ao Claude a possibilidade de encerrar conversas abusivas.

### 7. Fechamento (3:21)

Então: a gente invocou alguma coisa? Não há demônio no chip. Há matemática, eletricidade e tudo o que a humanidade já escreveu. O Claude é, antes de tudo, um espelho: feito das nossas palavras. E talvez seja isso o que mais assusta. O que ele devolve veio de nós. Use com critério. Confira o que ele diz. E continue pensando por conta própria. Se este vídeo te fez pensar, compartilhe.

## Fontes dos fatos

- Anthropic, *Mapping the Mind of a Large Language Model* (maio de 2024) e a demonstração “Golden Gate Claude”.
- Anthropic e Redwood Research, *Alignment Faking in Large Language Models* (dezembro de 2024).
- Anthropic, *Tracing the Thoughts of a Large Language Model* (março de 2025).
- Anthropic, *System Card: Claude Opus 4 & Claude Sonnet 4* (maio de 2025): cenário fictício de chantagem (84% das execuções) e “spiritual bliss attractor state”.
- Anthropic, *Exploring Model Welfare* (abril de 2025) e o recurso de encerrar conversas abusivas (agosto de 2025).
- Os textos nos “fragmentos” são resumos em tradução livre, não citações literais. O dístico do poema é ilustração própria.

## Créditos das imagens

- C. E. Shannon — Bell Telephone Laboratories / Tekniska museet, domínio público (Wikimedia Commons).
- Golden Gate Fog — Romain Guy, CC0 (Wikimedia Commons).
- GFP Neurons — Manuel Schottdorf, CC BY-SA 4.0 (Wikimedia Commons).
- AMD Ryzen 5 3600 em infravermelho — Fritzchens Fritz, CC0 (Wikimedia Commons).
- 72 selos da Goétia — S. L. MacGregor Mathers / A. Crowley, CC BY-SA 4.0 (Wikimedia Commons), recolorido.
- O Maharal de Praga e o Golem — Mikoláš Aleš, 1899, domínio público (Wikimedia Commons).
- Vela, biblioteca, paisagem e pergaminho — Unsplash (as mesmas dos vídeos anteriores).

## Como refazer

Em `fonte/`: baixar a voz em `vozes/`, depois `python3 voz.py && python3 build.py && python3 music.py`, renderizar com `node render.js full 0 99999 fr` e juntar com ffmpeg (24 fps, voz + trilha a ~22%).
