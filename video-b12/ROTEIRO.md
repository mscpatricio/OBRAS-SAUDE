# Roteiro — "Vitamina B12 e o envelhecimento saudável"

- **Duração:** 1 min 24 s · 1280×720 · 30 fps · narração em português (pt-BR)
- **Fonte do conteúdo:** ScienceDaily, 30/11/2026 — *"Vitamin B12 may be far more important for healthy aging than we thought"* (Universidade Cornell). Estudo: Castillo, Heyden et al., *The Journal of Nutrition*, 2026; 156(3): 101367. DOI: 10.1016/j.tjnut.2026.101367
- **Estilo visual (inspirado no vídeo de referência, sem reaproveitar nada dele):** cartoon vetorial plano, fundos escuros com brilho colorido, personagens de olhos grandes, palavras-chave em branco, minúsculas e em negrito, setas curvas "desenhadas à mão", partículas flutuando.
- **Marca d'água:** "by Dr. Patrício Almeida", discreta, no canto inferior direito durante todo o vídeo.
- **Trilha:** música original alegre em dó maior (levada de ukulele, baixo, sininho, palmas), 116 BPM, sintetizada do zero.

| # | Tempo | Narração | Imagem | Palavras na tela |
|---|-------|----------|--------|------------------|
| 1 | 0:00–0:06 | A vitamina B12 pode ser muito mais importante para envelhecer bem do que a gente imaginava. | Mascote B12 (cápsula vermelha) acenando num céu noturno; idoso sorridente surge ao lado. | vitamina b12 · envelhecer bem |
| 2 | 0:06–0:13 | Até hoje, ela era famosa por duas coisas: ajudar a produzir os glóbulos vermelhos e proteger os nervos. | Tela dividida: glóbulos vermelhos flutuando / neurônio pulsando. | glóbulos vermelhos · nervos |
| 3 | 0:13–0:21 | Mas cientistas da Universidade Cornell, nos Estados Unidos, resolveram olhar mais fundo: lá dentro das células. | Cientista de jaleco; lupa gigante revela uma célula. | cientistas de cornell · dentro da célula |
| 4 | 0:21–0:30 | E encontraram uma novidade nas mitocôndrias, as usinas de energia da célula. Com pouca B12, os músculos produzem menos energia. | Mitocôndria-personagem feliz com bateria cheia; a bateria esvazia e ela fica triste. | mitocôndria · energia · pouca b12 |
| 5 | 0:30–0:37 | Em camundongos, a falta de B12 também pareceu atrapalhar o crescimento e a manutenção da massa muscular. | Camundongo suando sem conseguir levantar o haltere; barra de "massa muscular" cai. | camundongo · pouca b12 · massa muscular |
| 6 | 0:37–0:45 | Agora, a boa notícia: quando camundongos idosos receberam B12, as mitocôndrias dos músculos passaram a funcionar melhor! | Camundongo idoso recebe o mascote B12, a bateria enche, ele levanta o haltere, confete. | a boa notícia · idoso · + b12 · mais energia! |
| 7 | 0:45–1:00 | E isso importa. Segundo algumas estimativas, até um em cada quatro idosos, em países desenvolvidos, pode ter níveis abaixo do ideal. Veganos, vegetarianos e pessoas com dificuldade de absorção também merecem atenção. | Quatro idosos, um destacado; depois três ícones (folha, legumes, estômago). | 1 em cada 4 idosos · b12 abaixo do ideal · veganos · vegetarianos · absorção difícil |
| 8 | 1:00–1:12 | Mas calma! O estudo foi feito em células e em camundongos. Ainda faltam testes em humanos. Por isso, converse com seu médico antes de tomar suplementos. | Placa de cultura, camundongo e silhueta humana com "?"; médica com estetoscópio. | mas calma! · células · camundongos · humanos · converse com seu médico |
| 9 | 1:12–1:24 | No futuro, a ideia é uma nutrição de precisão: a dose certa de B12 para cada pessoa. O estudo foi publicado em uma revista científica de nutrição. | Três pessoas com cápsulas de tamanhos diferentes; mascote B12 e cartão de fonte. | nutrição de precisão · fonte |

## Cuidados editoriais

- O roteiro mantém as ressalvas do artigo: resultados em **células e camundongos**; "1 em cada 4" é apresentado como **estimativa**; não há promessa de benefício em humanos.
- A recomendação de conversar com um médico antes de suplementar foi acrescentada por responsabilidade (não está no artigo).

## Como regerar

Arquivos em `fonte/`: `video.html` (animação), `render.js` (gera os quadros com Playwright), `music.py` (trilha). A narração usa Piper TTS, voz `pt_BR-faber-medium` (a mesma do vídeo anterior).
