# Análise dos vídeos de referência

Referências analisadas (canal Skylox Story, 250 mil inscritos):

| | Vídeo longo | Short |
|---|---|---|
| Link | youtu.be/i-pKkZtw7Ko | youtube.com/shorts/bo7v4BeK6u8 |
| Título | *What If the WHOLE WORLD Became STEAL AN EGG in Roblox? 😱* | *What If YOU Could SPEEDRUN Every Game in Roblox? 😱* |
| Duração | 10:52 (652 s) | < 60 s |
| Formato | 16:9, 1080p, 30 fps | 9:16, 1080×1920 |

**Como foi analisado:** metadados completos (título, descrição, 26 capítulos, tags), a transcrição
integral do longo (1.642 palavras), 132 quadros do storyboard do longo (um a cada 5 s), a capa e três
quadros em resolução cheia do short. O YouTube bloqueou o download do arquivo de vídeo e do áudio a
partir deste ambiente, então **trilha, efeitos sonoros e o texto falado do short não puderam ser
ouvidos** — o que está abaixo sobre som é inferência do gênero, não medição.

## 1. A fórmula do roteiro (longo)

| Tempo | Bloco | O que acontece |
|---|---|---|
| 0:00–0:28 | **Abertura fria** | A premissa em 1 frase ("E se o mundo inteiro virasse X?"), 3 imagens concretas em sequência ("toda casa… toda rua… todo ovo…"), a vantagem do protagonista ("ninguém sabe jogar, **menos você**"), uma piada adiantada (flash-forward do avô) e a promessa do clímax ("no dia 5 você teria que…"). |
| 0:28–1:30 | **"Este é você"** | Narração em 2ª pessoa, presente. Evento que muda tudo, descoberta, reações cômicas da família. Termina com "todos olham para você". |
| 1:30–6:20 | **Dias 1–4 = Regras 1–5** | Cada dia: novo lugar → regra numerada na tela → demonstração → um parente erra de forma engraçada → recompensa. Números escalam sem parar (velocidade 16 → 18 milhões; R$ 1/s → bilhões). |
| 6:35 | **CTA no meio (60%)** | Dentro do universo e com humor invertido: "quem se inscrever ganha…; não se inscreveu? a galinha acorda". |
| 6:47–9:25 | **Dia 5 = clímax** | Aviso na tela, o maior desafio. **Todas as regras voltam**: uma se vira contra o herói, outra o salva; o personagem mais fraco (o pai) tem seu momento; todos participam (revezamento). Câmera lenta e frase de uma palavra ("Roubado."). |
| 9:25–10:10 | **Recompensa** | Espetáculo visual + momento afetivo da família. |
| 10:10–10:52 | **Reset + gancho final** | "Tudo voltou ao normal?" → o detalhe do início reaparece → última fala cortada no susto ("Mãe, corre!"). Fecha em loop e pede replay. |

Padrões de texto:

- **151 palavras/minuto**, frases de 5–7 palavras, verbos no presente.
- **Regra de três** e repetição ("devagar, devagar"), onomatopeias (BONK, Clack), frases de uma palavra.
- **Piadas recorrentes** por personagem (avô contando moedas; pai caindo da esteira) que pagam no final.
- **Plantar e colher**: cada regra ensinada é usada de novo no clímax.
- **Palavra-chave de comentário** ("Comente RUN se…") em vez de "deixe seu like".
- 26 capítulos (um a cada ~25 s) com títulos-gancho de 2–4 palavras.

## 2. A fórmula visual

- Animação vetorial plana, cores saturadas, contorno escuro, personagens cabeçudos e expressivos.
- **Troca de plano a cada 3–5 s**; quase nenhum quadro do storyboard se repete.
- **Legenda de 1–2 palavras** por vez, grande, branca com contorno, no terço inferior; palavra-chave colorida; gritos em vermelho e maiores.
- **Camada de "interface de jogo"** sempre presente: cartão "DIA 1", selo da regra numerada, contadores, etiquetas de nome sobre os personagens, avisos, botão de ação com anel de progresso.
- Objeto-herói brilhando (raios girando + faíscas) nos momentos de recompensa.
- **Capa**: 3 linhas de texto em cores diferentes + personagem em choque + objeto gigante brilhando.

## 3. A fórmula do short

- Mesma premissa "E se VOCÊ…", história própria (não é um corte do longo).
- **Cronômetro fixo no topo** com pontos de progresso e o **nome da etapa** — o espectador sempre sabe quanto falta.
- Uma etapa a cada 5–8 s, personagem em close ocupando a tela, legenda no centro-baixo.
- Termina emendando no começo (loop).

## 4. Como o gerador reproduz isso

| Elemento da referência | No gerador |
|---|---|
| Estrutura abertura → regras por dia → clímax → loop | `GUIA-ROTEIRO.md` (molde obrigatório do roteiro) |
| Legendas palavra a palavra com destaque | automáticas a partir do texto (`*destaque*`, CAIXA ALTA, números) |
| Cartão de dia, regra, contador, aviso, botão, onomatopeia | linhas `!dia`, `!regra`, `!contador`, `!aviso`, `!botao`, `!onom` |
| Cronômetro com etapas do short | `=== SHORT cronometro` + `!etapa` |
| Personagens expressivos | bonecos próprios do gerador (12 expressões, 17 poses) |
| Cortes rápidos e câmera sempre em movimento | uma cena por frase + zoom/pan automáticos |
| Capa de 3 linhas | seção `=== CAPA` |

O gerador **não copia** personagens, cenários, marca ou trilha da referência: usa desenho, voz e música próprios e aplica a mesma *estrutura* a qualquer tema.
