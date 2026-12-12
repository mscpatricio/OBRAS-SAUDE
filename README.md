<div align="center">
<img width="1200" height="475" alt="GHBanner" src="https://github.com/user-attachments/assets/0aa67016-6eaf-458a-adb2-6e31a0763ed6" />
</div>

# Run and deploy your AI Studio app

This contains everything you need to run your app locally.

View your app in AI Studio: https://ai.studio/apps/drive/1TLquDqaS23KezVwh5ZsDtbDmzQezzitb

## Run Locally

**Prerequisites:**  Node.js


1. Install dependencies:
   `npm install`
2. Set the `GEMINI_API_KEY` in [.env.local](.env.local) to your Gemini API key
3. Run the app:
   `npm run dev`


## Venoscópio (visualizador de vasos pela câmera)

Página independente em [`public/venoscopio/index.html`](public/venoscopio/index.html): abre a câmera do celular,
realça os vasos superficiais e os pinta de verde em tempo real. Todo o processamento é local (WebGL 2), sem
dependências e sem envio de imagens.

- **Rodar no computador:** `npm run dev` e abrir `http://localhost:3000/venoscopio/index.html`.
- **Usar no celular:** a câmera só é liberada em **HTTPS**. O jeito mais simples é o GitHub Pages
  (*Settings → Pages → Deploy from a branch → pasta `/ (root)`*); o endereço fica
  `https://<usuario>.github.io/<repositorio>/public/venoscopio/`.
- **Sem câmera:** o botão "Abrir foto ou vídeo" analisa arquivos da galeria.

Como funciona: extrai o sinal óptico em escala logarítmica (canal conforme a fonte de luz), faz média temporal,
monta uma pirâmide gaussiana e aplica um detector de vales tubulares em 3 escalas × 4 orientações, com rejeição
de bordas, pintas e silhuetas; o limiar se adapta à resposta média do quadro.

Correção anatômica ("Correção por IA", ligada por padrão): filtro morfológico de pelos; máscara de pele;
histerese direcional que completa trechos fracos ligados a um trecho forte e descarta fragmentos soltos;
penalização de linhas transversais ao eixo dominante (pregas de flexão); e, quando há uma mão na imagem,
um modelo de marcos da mão (MediaPipe Hand Landmarker, executado no aparelho, carregado de jsDelivr e
storage.googleapis.com) que distingue palma de dorso e exclui pregas palmares, articulações e unhas.
O modelo reconhece a anatomia da mão, não as veias; sem rede ele não carrega e as demais regras seguem valendo.

Identificação dos vasos (v1.7): os vasos marcados recebem, em tempo real, o nome anatômico provável, e a região
do corpo é reconhecida pela própria imagem. Um classificador zero-shot (MobileCLIP-S0, codificador de imagem em
ONNX via transformers.js, num Web Worker; vetores de texto das regiões pré-calculados e embutidos na página)
distingue dorso da mão, palma, antebraço, fossa cubital, braço, dorso do pé, perna/tornozelo, coxa/joelho,
pescoço, fronte, lateral da cabeça e tórax; abaixo de 60 % de confiança nada é nomeado. Com a mão no quadro, os
marcos da mão dão lado e face e os nomes são individuais (cefálica, basílica, mediana). Sem a mão, a imagem não
informa lado nem face, e o atlas automático é simétrico ("cefálica ou basílica", "safena magna ou parva").
A escolha manual de região, lado e orientação continua disponível em Ajustes para o nome exato. O modelo
(~23 MB) vem de huggingface.co e jsDelivr na primeira vez; as imagens não saem do aparelho.

Validação dos traços (v1.8): antes de ficar verde e de receber nome, cada trecho contínuo detectado é conferido,
para que arranhões, cicatrizes, pelos e o fundo não sejam tomados por vasos:
- cor: sangue na superfície (arranhão, escoriação, crosta, cicatriz recente, vergão) deixa o traço mais vermelho
  que a pele vizinha — sobe o índice vermelho/verde em relação ao escurecimento; a veia, sob a derme, não tem
  esse sinal. Traço avermelhado é descartado;
- nitidez: a veia é vista através da pele e aparece larga e difusa; pelo, risco e prega fina são linhas finas e
  nítidas (medida: quanto do escurecimento o fechamento morfológico apaga). Traço fino e nítido é descartado;
- só pele: segmentação por rede neural (MediaPipe Image Segmenter, modelo "selfie multiclass", ~16 MB, no
  aparelho) exclui fundo, roupa, cabelo, luva e objetos; se ela não encontra pele, vale a regra de cor;
- pele com marcas: o mesmo classificador de imagem compara o quadro com descrições de "pele com arranhões,
  cicatrizes, vergões" x "pele sem marcas, com veias"; acima de 70 % o critério fica mais rígido e nenhum vaso
  recebe nome naquele quadro;
- forma e força: fragmento curto, mancha e trecho na borda da imagem não contam; só recebe nome o trecho longo
  com resposta tubular forte.
O que continua podendo enganar, em luz visível: sulcos entre tendões e músculos, rugas e pregas largas e
vergões em relevo da cor da pele — são linhas escuras e difusas como as veias.

Limites: a câmera traseira dos celulares bloqueia o infravermelho próximo, então o modo padrão trabalha com luz
visível. Infravermelho real exige iluminador de 850 nm e câmera sem filtro IV (modo "Infravermelho (câmera NIR)").
Ferramenta de apoio visual — não é dispositivo médico.
