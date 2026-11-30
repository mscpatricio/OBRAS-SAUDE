# Roteiro — "Nova pílula para a pressão alta teimosa (e os rins)"

- **Formato:** vertical 1080×1920 · 30 fps · 2 min 02 s · narração em português (pt-BR, Piper, voz `pt_BR-faber-medium`)
- **Fonte do conteúdo:** ScienceDaily, 30/11/2026 — *"New pill lowers stubborn high blood pressure and may protect the kidneys"* (American Heart Association). Estudo: Dwyer et al., *Journal of the American Society of Nephrology*, 2026; 37(2): 299. DOI: 10.1681/ASN.0000000849
- **Estilo visual:** o mesmo do vídeo da B12 — cartoon vetorial plano, fundos escuros com brilho colorido, personagens de olhos grandes, palavras-chave em branco minúsculo, setas curvas.
- **Marca d'água:** "by Dr. Patrício Almeida", discreta, no canto inferior direito.
- **Trilha:** música original alegre (ukulele, baixo, sininho, palmas), 116 BPM.

| # | Início | Narração | Imagem | Palavras na tela |
|---|--------|----------|--------|------------------|
| 1 | 0:00 | Uma nova pílula pode ajudar a baixar aquela pressão alta teimosa. E, de quebra, talvez proteger os rins. | Medidor de pressão no vermelho; pílula-personagem; par de rins. | pressão alta teimosa · nova pílula · e os rins? |
| 2 | 0:08 | Pressão alta e doença renal crônica formam uma dupla perigosa. Uma piora a outra. Sem controle, o caminho pode levar a infarto, derrame e falência dos rins. | Medidor e rins tristes ligados por setas em círculo; três etiquetas de risco. | dupla perigosa · uma piora a outra · infarto · derrame · falência dos rins |
| 3 | 0:19 | No meio dessa história existe um hormônio: a aldosterona. Ela é produzida pelas glândulas suprarrenais, que ficam em cima dos rins. E faz o corpo segurar sal e água, o que aumenta a pressão. Em excesso, por muito tempo, ela endurece os vasos e deixa cicatrizes nos rins. | Aldosterona (hexágono amarelo zangado); rins com as suprarrenais; saleiro, gota e medidor subindo; cicatrizes aparecem. | aldosterona · suprarrenais · sal · água · pressão · cicatrizes nos rins |
| 4 | 0:36 | É aí que entra o baxdrostat, um remédio experimental. Ele reduz a produção de aldosterona. | Pílula-personagem grande; três aldosteronas encolhem. | baxdrostat · remédio experimental · menos aldosterona |
| 5 | 0:43 | O estudo acompanhou 192 adultos, em 71 centros de pesquisa nos Estados Unidos. Todos tinham doença renal crônica e pressão descontrolada, mesmo já tomando os remédios habituais. Uma parte recebeu a pílula, e a outra, placebo, durante 26 semanas. | Número grande, grade de pessoinhas, pílula × placebo. | 192 adultos · 71 centros · eua · rins doentes + pressão descontrolada · pílula · placebo · 26 semanas |
| 6 | 1:01 | O resultado: a pressão sistólica caiu, em média, 8 milímetros de mercúrio a mais do que com placebo. | Ponteiro do medidor desce do vermelho; confete. | pressão sistólica · −8 mmHg · a mais que o placebo |
| 7 | 1:08 | E um sinal importante de lesão nos rins, a albumina na urina, ficou 55% menor. Mas atenção: esse dado veio de uma análise exploratória. | Rins sorrindo; gráfico de barras placebo × pílula; selo de aviso. | albumina na urina · −55% · análise exploratória |
| 8 | 1:18 | Nem tudo são flores. 41% de quem tomou o remédio teve potássio alto no sangue, contra 5% no grupo placebo. A maioria dos casos foi leve ou moderada. Eventos adversos graves também foram mais frequentes: 9%, contra 3%. | Personagem K⁺; barras 41% × 5%; cartão dos eventos graves. | nem tudo são flores · potássio alto · 41% · 5% · maioria leve ou moderada · 9% pílula · 3% placebo |
| 9 | 1:36 | E ainda não se sabe se o remédio evita a falência dos rins a longo prazo. Dois grandes estudos de fase três estão investigando isso. Por enquanto, o baxdrostat não está aprovado pela agência reguladora dos Estados Unidos. | Rins com interrogação; duas pranchetas; carimbo vermelho. | protege a longo prazo? · ainda não se sabe · 2 estudos de fase 3 · ainda não aprovado pela FDA (EUA) |
| 10 | 1:50 | Então, nada de mudar o tratamento por conta própria. Converse com seu médico. O estudo foi publicado no jornal da Sociedade Americana de Nefrologia. | Médica com estetoscópio; cartão de fonte. | converse com seu médico · fonte |

## Cuidados editoriais

- Todos os números vêm do artigo: 192 adultos randomizados, 71 centros, 26 semanas, −8,1 mmHg (arredondado para 8), −55% de albumina (análise exploratória), potássio alto 41% × 5%, eventos graves 9% × 3%.
- O vídeo mantém as ressalvas do artigo: efeito sobre falência renal ainda desconhecido, estudos de fase 3 em andamento, remédio não aprovado pela FDA.
- A frase "nada de mudar o tratamento por conta própria; converse com seu médico" foi acrescentada por responsabilidade (não está no artigo).
- Na narração, "baxdrostat" é escrito foneticamente para a voz sintética; na tela aparece a grafia correta.

## Como regerar

Arquivos em `fonte/`: `voz.py` (narração + linha do tempo `tl.json`), `video.html` (animação), `build.py` (injeta a linha do tempo), `render.js` (gera os quadros com Playwright), `music.py` (trilha).
