import { resolve } from 'node:path'
import { defineConfig } from 'vite'
import dts from 'vite-plugin-dts'
import { SIBLING_ALIASES } from './aliases.ts'

// ES-Module für Bündler. Die wenigen Hilfen aus common und ui-core werden aufgenommen,
// damit das Paket keine Laufzeitabhängigkeiten (und kein leaflet) mitbringt.
export default defineConfig({
  resolve: { alias: SIBLING_ALIASES },
  plugins: [dts({ include: ['src'], tsconfigPath: './tsconfig.json', entryRoot: 'src', pathsToAliases: false })],
  build: {
    lib: {
      entry: { index: resolve(import.meta.dirname, 'src/index.ts'), react: resolve(import.meta.dirname, 'src/react.tsx') },
      formats: ['es'],
    },
    rolldownOptions: {
      external: ['react', 'react/jsx-runtime'],
      // Next.js (App Router) braucht die Kennzeichnung in der ersten Zeile.
      output: { banner: (chunk) => (chunk.name === 'react' ? "'use client';" : '') },
    },
    sourcemap: true,
  },
})
