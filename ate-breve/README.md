# Até Breve

Envie a foto de alguém querido e receba um vídeo vertical em que a pessoa sorri, acena e segue
pela escadaria de luz (ou por um jardim, ou pela praia ao entardecer).

O mesmo código roda em três lugares:

| Onde | O que usar |
| --- | --- |
| Página HTML | `www/index.html` — um arquivo só, sem dependências |
| Android | `apk/AteBreve-debug.apk` (pronto para instalar) ou o projeto em `android/` |
| iPhone | projeto Xcode em `ios/` (precisa de um Mac para compilar) ou a página adicionada à Tela de Início |

## Como funciona

Há dois modos, escolhidos na tela inicial:

- **Animação grátis (padrão)** — tudo acontece no aparelho, sem chave e sem custo. A pessoa é
  recortada da foto (MediaPipe, baixado na primeira vez), colocada diante do cenário desenhado
  em canvas, sobe até a luz e o resultado é gravado em MP4 (720×1280) com a marca d'água. A foto
  não sai do aparelho. Não é vídeo realista: a pessoa não acena nem anda de verdade.
- **IA realista (paga)** — a foto vai para a API do Google Gemini (`gemini-omni-1.2-flash`), que
  devolve um vídeo em que a pessoa acena e caminha. Exige chave própria
  (<https://aistudio.google.com/apikey>) com faturamento ativo; sem isso a API responde
  "limite de uso atingido".

## Usar a página

```bash
cd ate-breve
npx serve www        # abre em http://localhost:3000
```

### Link para abrir no iPhone (GitHub Pages)

A pré-visualização de arquivos dentro de apps de chat bloqueia a internet, e o iPhone não roda
um `.html` salvo em Arquivos. Para ter um link de verdade: no GitHub, **Settings → Pages →
Deploy from a branch**, escolha o branch que contém esta pasta e a pasta `/ (root)`. Depois de
um minuto o app abre em `https://mscpatricio.github.io/OBRAS-SAUDE/ate-breve/www/`.

Para usar no celular como app (PWA), publique a pasta `www/` em qualquer hospedagem HTTPS
(GitHub Pages, Netlify, Vercel…) e, no navegador do celular, escolha "Adicionar à Tela de Início".

## Android

Instalar direto: copie `apk/AteBreve-debug.apk` para o celular e abra (é preciso permitir
"instalar apps de fontes desconhecidas"). É uma build de depuração, não serve para a Play Store.

Recompilar (Node 22+, JDK 21 e Android SDK 36):

```bash
npm install
npm run apk          # gera android/app/build/outputs/apk/debug/app-debug.apk
```

## iPhone

Em um Mac com Xcode:

```bash
npm install
npm run ios          # sincroniza e abre o projeto no Xcode
```

No Xcode, escolha a sua equipe em *Signing & Capabilities* e rode no aparelho.

## Depois de mudar `www/`

`npx cap sync` copia a página para os projetos nativos. Os ícones saem de `assets/`
(`npx @capacitor/assets generate --android --ios`).

## Antes de publicar nas lojas

- A chave da API fica no aparelho de cada usuário. Para um app público, crie um pequeno servidor
  que guarde a chave e repasse as chamadas — nunca embuta a chave no app.
- App Store e Play Store exigem política de privacidade e aviso de conteúdo gerado por IA.
- A API recusa fotos de pessoas públicas reconhecíveis e, em algumas regiões, de menores.
- A marca d'água de Configurações aparece sobre o player; ela não é gravada no arquivo MP4.
