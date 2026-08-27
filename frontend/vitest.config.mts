/**
 * Vitest configuration.
 *
 * Node environment, no DOM: the P8 suite exercises the mock API, the colour-token
 * bridge and the message catalogues. None of those need a browser, and running
 * them in Node keeps the suite fast enough to stay in the default CI path.
 *
 * `.mts` so Vite loads it as ESM. The web workspace is CommonJS by default, and
 * a `.ts` config with ESM syntax is loaded the wrong way by Vite's native loader.
 *
 * The React plugin is here for the transform only, not for rendering. Some
 * testable logic lives inside a `.tsx` component file, and `tsconfig.json` sets
 * `jsx: preserve` for Next, which leaves Vite unable to parse that file at all.
 * `.tsx` is in `include` for the same reason: a test file beside its component
 * that the runner silently skipped would be worse than no test.
 */
import { fileURLToPath } from 'node:url';

import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      '@shared/i18n': fileURLToPath(new URL('../shared/generated/i18n', import.meta.url)),
    },
  },
  test: {
    environment: 'node',
    include: ['src/**/*.test.{ts,tsx}'],
    globals: false,
  },
});
