import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      // Na versão de apresentação por link não há service worker (o quadro do claude.ai bloqueia).
      injectRegister: process.env.VITE_ESTATICO === '1' ? false : 'auto',
      disable: process.env.VITE_ESTATICO === '1',
      includeAssets: ['icone.svg'],
      manifest: {
        name: 'SIIS Cutias 360',
        short_name: 'SIIS 360',
        description: 'Sistema Integrado de Inteligência em Saúde – Cutias (AP)',
        lang: 'pt-BR',
        theme_color: '#1d6630',
        background_color: '#fbfbf8',
        display: 'standalone',
        icons: [
          { src: 'icone-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icone-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'icone-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Modo offline: guarda as últimas consultas e mostra "dados de [data]"
        globPatterns: ['**/*.{js,css,html,svg,png,woff2}'],
        maximumFileSizeToCacheInBytes: 4_000_000,
        runtimeCaching: [
          { urlPattern: /\/api\/(?!auth).*/, handler: 'NetworkFirst', options: { cacheName: 'api', networkTimeoutSeconds: 6 } },
          { urlPattern: /snapshot\/.*\.json$/, handler: 'StaleWhileRevalidate', options: { cacheName: 'snapshot' } },
          { urlPattern: /tile\.openstreetmap\.org/, handler: 'CacheFirst', options: { cacheName: 'mapa', expiration: { maxEntries: 400 } } },
        ],
      },
    }),
  ],
  server: { proxy: { '/api': 'http://localhost:8000' } },
})
