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

Identificação dos vasos (v1.6): os vasos marcados recebem, em tempo real, o nome anatômico provável, tirado do
atlas da região do corpo escolhida (Ajustes › Região do corpo). Regiões: automático — mão (marcos da IA, com
rejeição de pés tomados por mão); membro superior (antebraço anterior/posterior, fossa cubital, braço); membro
inferior (dorso do pé, tornozelo/perna medial, tornozelo lateral, panturrilha, coxa); pescoço (de lado, de
frente); cabeça (fronte, têmpora); tórax (de frente, sulco deltopeitoral). Fora do automático informam-se o lado
do corpo e a orientação na tela; etiquetas nas bordas mostram o que o app está assumindo. O nome é dado por
região e posição, não por reconhecimento do vaso: não distingue variações anatômicas, e tributárias sem nome
próprio ficam sem etiqueta.

Limites: a câmera traseira dos celulares bloqueia o infravermelho próximo, então o modo padrão trabalha com luz
visível. Infravermelho real exige iluminador de 850 nm e câmera sem filtro IV (modo "Infravermelho (câmera NIR)").
Ferramenta de apoio visual — não é dispositivo médico.
