import { fileURLToPath } from 'node:url'

const sibling = (path: string): string => fileURLToPath(new URL(`../${path}`, import.meta.url))

/** Bau und Tests lesen die Quellen der Nachbarpakete; der Bau nimmt nur die benutzten Hilfen auf. */
export const SIBLING_ALIASES = [
  { find: /^@auditcore\/ui-core$/, replacement: sibling('ui-core/src/index.ts') },
  { find: /^@auditcore\/kanban-core$/, replacement: sibling('kanban-core/src/index.ts') },
  { find: /^@auditcore\/common\/browser$/, replacement: sibling('common/src/browser.ts') },
  { find: /^@auditcore\/common$/, replacement: sibling('common/src/index.ts') },
]
