import { resolve } from 'node:path'
import { defineConfig } from 'vite'
import { SIBLING_ALIASES } from './aliases.ts'

// Eine JS- und eine CSS-Datei für Seiten ohne Bauwerkzeug: <script src> mit window.AuditcoreBookmarks.
export default defineConfig({
  resolve: { alias: SIBLING_ALIASES },
  build: {
    emptyOutDir: false,
    lib: {
      entry: resolve(import.meta.dirname, 'src/standalone.ts'),
      formats: ['iife'],
      name: 'AuditcoreBookmarks',
      fileName: () => 'auditcore-bookmarks.js',
      cssFileName: 'auditcore-bookmarks',
    },
    sourcemap: false,
  },
})
