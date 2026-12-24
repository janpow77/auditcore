// Export und Import als versionierte JSON-Datei. Eine Importdatei ist nicht vertrauenswürdig:
// Sie wird vollständig geprüft und zunächst nur mit dem Bestand verglichen.
import { parseEntry, sameContent, SCHEMA_VERSION, type BookmarkEntry, type BookmarkField } from './model'

/** Kennzeichen der Exportdatei. */
export const EXPORT_FORMAT = 'auditcore-bookmarks'

/** Grenzen einer Importdatei. */
export const IMPORT_LIMITS = { bytes: 20 * 1024 * 1024, entries: 20_000 } as const

/** Grund, aus dem eine Datei als Ganzes abgelehnt wird. */
export type ImportRejection = 'too-large' | 'not-json' | 'wrong-format' | 'newer' | 'other-app' | 'too-many'

/** Ausgelassener Eintrag: Position (ab 1), Titel soweit lesbar, Grund. */
export interface SkippedEntry {
  position: number
  title: string
  reason: BookmarkField | 'duplicate' | 'conversion'
}

/** Vergleich mit dem Bestand; ändert nichts. */
export interface ImportPreview {
  added: BookmarkEntry[]
  unchanged: BookmarkEntry[]
  differing: { current: BookmarkEntry; incoming: BookmarkEntry }[]
  skipped: SkippedEntry[]
  /** Ersetzen ist nur erlaubt, wenn jeder Eintrag der Datei lesbar war. */
  canReplace: boolean
}

/** Ergebnis der Dateiprüfung. */
export type ImportCheck = { ok: true; preview: ImportPreview } | { ok: false; reason: ImportRejection }

/** Exportdatei als Text; die interne Fassungsnummer der Einträge gehört nicht dazu. */
export function exportJson(app: string, entries: readonly BookmarkEntry[], now: Date = new Date()): string {
  const plain = entries.map(({ version: _version, ...entry }) => entry)
  return `${JSON.stringify({ format: EXPORT_FORMAT, version: SCHEMA_VERSION, app, exportedAt: now.toISOString(), entries: plain }, null, 2)}\n`
}

function readFile(text: string, app: string): { rows: unknown[] } | { reason: ImportRejection } {
  if (text.length > IMPORT_LIMITS.bytes) return { reason: 'too-large' }
  let data: unknown
  try {
    data = JSON.parse(text.replace(/^\uFEFF/, ''))
  } catch {
    return { reason: 'not-json' }
  }
  if (typeof data !== 'object' || data === null) return { reason: 'wrong-format' }
  const file = data as Record<string, unknown>
  if (file.format !== EXPORT_FORMAT || typeof file.version !== 'number') return { reason: 'wrong-format' }
  if (file.version > SCHEMA_VERSION) return { reason: 'newer' }
  if (file.version !== SCHEMA_VERSION || !Array.isArray(file.entries)) return { reason: 'wrong-format' }
  if (file.app !== app) return { reason: 'other-app' }
  return file.entries.length > IMPORT_LIMITS.entries ? { reason: 'too-many' } : { rows: file.entries }
}

export function titleOf(row: unknown): string {
  const title = typeof row === 'object' && row !== null ? (row as Record<string, unknown>).title : undefined
  return typeof title === 'string' ? title.slice(0, 120) : ''
}

/** Vergleicht geprüfte Zeilen mit dem Bestand; `read` liefert den Eintrag oder den Grund des Auslassens. */
export function compareRows(
  rows: readonly unknown[],
  existing: readonly BookmarkEntry[],
  read: (row: unknown) => BookmarkEntry | SkippedEntry['reason'],
  title: (row: unknown) => string = titleOf,
): ImportPreview {
  const known = new Map(existing.map((entry) => [entry.id, entry]))
  const seen = new Set<string>()
  const preview: ImportPreview = { added: [], unchanged: [], differing: [], skipped: [], canReplace: false }
  rows.forEach((row, index) => {
    const result = read(row)
    const entry = typeof result === 'string' ? null : result
    if (!entry || seen.has(entry.id)) {
      preview.skipped.push({ position: index + 1, title: title(row), reason: typeof result === 'string' ? result : 'duplicate' })
      return
    }
    seen.add(entry.id)
    const current = known.get(entry.id)
    if (!current) preview.added.push(entry)
    else if (sameContent(current, entry)) preview.unchanged.push(entry)
    else preview.differing.push({ current, incoming: entry })
  })
  preview.canReplace = preview.skipped.length === 0
  return preview
}

/** Prüft eine Exportdatei und vergleicht sie mit dem Bestand. */
export function previewImport(text: string, app: string, existing: readonly BookmarkEntry[]): ImportCheck {
  const file = readFile(text, app)
  if ('reason' in file) return { ok: false, reason: file.reason }
  const read = (row: unknown): BookmarkEntry | SkippedEntry['reason'] => {
    const parsed = parseEntry(row)
    return parsed.ok ? { ...parsed.entry, version: 0 } : parsed.field
  }
  return { ok: true, preview: compareRows(file.rows, existing, read) }
}
