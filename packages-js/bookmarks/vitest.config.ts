import { defineConfig } from 'vitest/config'
import { SIBLING_ALIASES } from './aliases.ts'

// Andere React-Version über scripts/js/react19-test.mjs (`REACT_DIR`).
const reactDir = process.env.REACT_DIR
const reactAliases = reactDir
  ? [
      { find: /^react-dom(\/.*)?$/, replacement: `${reactDir}/node_modules/react-dom$1` },
      { find: /^react(\/.*)?$/, replacement: `${reactDir}/node_modules/react$1` },
      { find: /^@testing-library\/react$/, replacement: `${reactDir}/node_modules/@testing-library/react` },
    ]
  : []

export default defineConfig({
  resolve: { alias: [...reactAliases, ...SIBLING_ALIASES] },
  test: { environment: 'happy-dom', include: ['test/**/*.spec.ts', 'test/**/*.spec.tsx'] },
})
