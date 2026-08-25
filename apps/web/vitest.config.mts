/**
 * Vitest configuration.
 *
 * Node environment, no DOM: the P8 suite exercises the mock API, the colour-token
 * bridge and the message catalogues. None of those need a browser, and running
 * them in Node keeps the suite fast enough to stay in the default CI path.
 *
 * `.mts` so Vite loads it as ESM. The web workspace is CommonJS by default, and
 * a `.ts` config with ESM syntax is loaded the wrong way by Vite's native loader.
 */
import { fileURLToPath } from 'node:url';

import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      '@shared/i18n': fileURLToPath(
        new URL('../../packages/shared/generated/i18n', import.meta.url),
      ),
    },
  },
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts'],
    globals: false,
  },
});
