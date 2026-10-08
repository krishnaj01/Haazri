import js from '@eslint/js';
import reactHooks from 'eslint-plugin-react-hooks';
import globals from 'globals';
import tseslint from 'typescript-eslint';

// Views and feature components compose the DaisyUI kit in src/components/ui (+ custom
// components); raw HTML controls and hand-written SVG are not allowed there.
const RAW_ELEMENTS = ['button', 'input', 'select', 'textarea', 'table', 'a', 'svg', 'form', 'label', 'img'];
const forbidRawElements = RAW_ELEMENTS.map((name) => ({
  selector: `JSXOpeningElement[name.name='${name}']`,
  message: `Use the matching component from @/components instead of <${name}>.`,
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
          patterns: [{ group: ['../*', './*'], message: 'Use the @/ path alias instead of relative imports.' }],
          paths: [{ name: 'lucide-react', message: 'Use react-icons (react-icons/lu) instead.' }],
        },
      ],
      '@typescript-eslint/consistent-type-imports': 'error',
      '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }],
      'no-console': ['warn', { allow: ['warn', 'error'] }],
    },
  },
  {
    // Code inherited from the DaisyUI template keeps its loose typing / prop-sync effects
    // as warnings; everything we write is held to the strict rules above.
    files: [
      'src/components/ui/**/*.tsx',
      'src/components/customComponents/**/*.tsx',
      'src/components/SettingsPanel.tsx',
      'src/components/SplashScreen.tsx',
      'src/features/modals/**/*.{ts,tsx}',
    ],
    rules: {
      '@typescript-eslint/no-explicit-any': 'warn',
      '@typescript-eslint/no-unused-expressions': 'warn',
      'react-hooks/set-state-in-effect': 'warn',
      'react-hooks/exhaustive-deps': 'warn',
      'react-hooks/immutability': 'warn',
      'react-hooks/refs': 'warn',
    },
  },
  {
    files: ['src/views/**/*.tsx', 'src/components/attendance/**/*.tsx', 'src/components/academic/**/*.tsx', 'src/layouts/**/*.tsx'],
    rules: { 'no-restricted-syntax': ['error', ...forbidRawElements] },
  },
);
