import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitest/config'

// Node ohne DOM: Der Kern darf weder `document` noch `window` brauchen.
export default defineConfig({
  resolve: {
    alias: [
      { find: /^@auditcore\/common\/browser$/, replacement: fileURLToPath(new URL('../common/src/browser.ts', import.meta.url)) },
      { find: /^@auditcore\/common$/, replacement: fileURLToPath(new URL('../common/src/index.ts', import.meta.url)) },
    ],
  },
  // Reine Rechentests ohne Wartezeiten: Auf ausgelasteten Rechnern überschritten einzelne die 5 s
  // der Voreinstellung (Blatt 07: 3 bis 9 s je nach Last).
  test: { environment: 'node', include: ['test/**/*.spec.ts'], testTimeout: 30_000 },
})
