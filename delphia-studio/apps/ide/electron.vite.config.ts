import react from '@vitejs/plugin-react';
import { defineConfig } from 'electron-vite';

export default defineConfig({
  main: {
    // os pacotes do monorepo sao TypeScript puro: entram no bundle em vez de ficar externos
    build: { externalizeDeps: { exclude: ['@delphia/build', '@delphia/pascal-parser', '@delphia/lfm', '@delphia/agent', '@delphia/providers'] } },
  },
  preload: {},
  renderer: {
    plugins: [react()],
  },
});
