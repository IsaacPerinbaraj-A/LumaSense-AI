/**
 * LumaSense AI — root ESLint flat configuration.
 *
 * Applies to every TypeScript workspace in the monorepo. `apps/web` extends
 * this with the Next.js plugin set in Phase P8; `packages/shared/ts` inherits
 * it as-is. Formatting is delegated entirely to Prettier.
 */
import js from '@eslint/js';
import tseslint from 'typescript-eslint';
import prettier from 'eslint-config-prettier';
import globals from 'globals';

export default tseslint.config(
  {
    ignores: [
      '**/node_modules/**',
      '**/.venv/**',
      '**/venv/**',
      '**/__pycache__/**',
      '**/.next/**',
      '**/out/**',
      '**/coverage/**',
      'packages/shared/generated/**',
      'packages/shared/typescript/src/generated/**',
      'apps/mobile/**',
      'apps/web/.next/**',
      // Vendored by `msw init`; not ours to lint.
      'apps/web/public/**',
      'infra/volumes/**',
    ],
  },
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  ...tseslint.configs.stylisticTypeChecked,
  {
    languageOptions: {
      globals: { ...globals.browser, ...globals.node },
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      '@typescript-eslint/consistent-type-imports': 'error',
      '@typescript-eslint/no-unused-vars': [
        'error',
        { argsIgnorePattern: '^_', varsIgnorePattern: '^_' },
      ],
      // Section 9: no hardcoded user-facing strings — enforced by next-intl
      // usage conventions and reviewed in P8-P10.
      'no-console': ['warn', { allow: ['warn', 'error'] }],
      eqeqeq: ['error', 'always'],
    },
  },
  {
    // Config files and mocks are not part of a tsconfig project graph.
    files: ['**/*.config.{js,mjs,cjs,ts,mts,cts}'],
    ...tseslint.configs.disableTypeChecked,
  },
  prettier,
);
