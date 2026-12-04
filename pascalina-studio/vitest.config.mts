import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['packages/*/test/**/*.test.ts', 'apps/*/test/**/*.test.ts'],
    // o teste de integracao compila um projeto LCL de verdade
    testTimeout: 180_000,
  },
});
