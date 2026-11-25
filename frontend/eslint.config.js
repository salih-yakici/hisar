import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import tseslint from 'typescript-eslint'
import { defineConfig, globalIgnores } from 'eslint/config'

/** Test dosyaları: `!` ve tip dönüşümü kuralları uygulanmaz (BK K5). */
const TEST_FILES = ['**/*.test.{ts,tsx}', 'src/test/**', 'e2e/**']

export default defineConfig([
  globalIgnores(['dist', 'src/routeTree.gen.ts', 'src/lib/api-types.gen.ts', 'playwright-report', 'test-results']),
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      tseslint.configs.recommended,
      reactHooks.configs.flat.recommended,
      reactRefresh.configs.vite,
    ],
    languageOptions: {
      globals: globals.browser,
    },
    // Kullanılmayan bastırma hata (ADR-094); gerekçe zorunluluğu src/architecture.test.ts'te
    linterOptions: {
      reportUnusedDisableDirectives: 'error',
    },
    rules: {
      'react-refresh/only-export-components': 'off',
    },
  },
  // Ürün kodu: `!` yok, güvensiz tip dönüşümü yok (ADR-094 ek 9, BK K4). Tip bilgili; taban yok (ADR-094 ek 10):
  // toplu bastırma dosyası yazılmaz, dış sınırda yalnızca izinli ve gerekçeli satır içi bastırma (code-standard.test).
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: TEST_FILES,
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      '@typescript-eslint/no-non-null-assertion': 'error',
      '@typescript-eslint/no-unsafe-type-assertion': 'error',
    },
  },
  // shadcn üretimi elle düzenlenmez: güvensiz tip dönüşümü kuralı dışı (ADR-094 ek 10 madde 2)
  {
    files: ['src/components/ui/**/*.{ts,tsx}'],
    rules: {
      '@typescript-eslint/no-unsafe-type-assertion': 'off',
    },
  },
])
