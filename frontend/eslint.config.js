import js from '@eslint/js';
import reactHooks from 'eslint-plugin-react-hooks';
import globals from 'globals';
import tseslint from 'typescript-eslint';

// Pages, features, layout and domain components must compose our own UI primitives
// (src/components/ui), never raw HTML controls or hand-written SVG (use react-icons).
const RAW_ELEMENTS = ['button', 'input', 'select', 'textarea', 'table', 'a', 'svg', 'form', 'label', 'img'];
const forbidRawElements = RAW_ELEMENTS.map((name) => ({
  selector: `JSXOpeningElement[name.name='${name}']`,
  message: `Use the matching component from @/components/ui instead of <${name}>.`,
}));

export default tseslint.config(
  { ignores: ['dist', 'node_modules'] },
  {
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    files: ['**/*.{ts,tsx}'],
    languageOptions: { ecmaVersion: 2022, globals: globals.browser },
    plugins: { 'react-hooks': reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            { group: ['../*', '../../*'], message: 'Use the @/ path alias instead of relative parent imports.' },
          ],
        },
      ],
      '@typescript-eslint/consistent-type-imports': 'error',
      '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }],
    },
  },
  {
    files: [
      'src/pages/**/*.tsx',
      'src/features/**/*.tsx',
      'src/components/domain/**/*.tsx',
      'src/components/layout/**/*.tsx',
    ],
    rules: { 'no-restricted-syntax': ['error', ...forbidRawElements] },
  },
);
