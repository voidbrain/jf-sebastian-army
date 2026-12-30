// From the harness default (core/eslint.config.mjs), with TypeScript rules for src/ and test/.
import { readFileSync } from 'node:fs';
import js from '@eslint/js';
import tseslint from 'typescript-eslint';

const { copied } = JSON.parse(readFileSync(new URL('.harness.json', import.meta.url), 'utf8'));

export default tseslint.config(
  // The copied harness tools are linted by the harness; the project's own tools are linted here.
  { ignores: ['node_modules/**', 'coverage/**', 'sim/.venv/**', '.harness/**', ...Object.keys(copied)] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    rules: {
      '@typescript-eslint/no-unused-vars': [
        'error',
        { argsIgnorePattern: '^_', varsIgnorePattern: '^_', caughtErrors: 'none' },
      ],
      'no-empty': ['error', { allowEmptyCatch: true }],
      // TypeScript resolves names; `no-undef` only misreports Node globals in .mjs files.
      'no-undef': 'off',
    },
  },
);
