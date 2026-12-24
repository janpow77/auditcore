// Übernahme älterer Merklisten: Der alte Bestand wird nur gelesen, nie verändert.
import { parseEntry, type BookmarkCandidate, type BookmarkEntry, type ParseDefaults } from './model'
import { compareRows, titleOf, type ImportPreview, type SkippedEntry } from './transfer'

/** Rechnet einen Eintrag der alten Liste um; `null`, wenn er nicht übernommen werden kann. */
export type LegacyConverter<T> = (item: T) => BookmarkCandidate | null

/** Zusätzliche Angaben zur Übernahme. */
export interface LegacyOptions {
  /**
   * Ordnet einer alten Kennung die heutige zu, etwa nach dem Zusammenführen zweier Einträge.
   * Ohne Ergebnis bleibt die alte Kennung.
   */
  mapId?: (oldId: string) => string | null | undefined
}

/** Gelesene alte Liste oder der Grund, aus dem sie nicht lesbar ist. */
export type LegacyRead = { ok: true; items: unknown[] } | { ok: false; reason: 'not-json' | 'wrong-format' }

/**
 * Liest eine alte Liste aus gespeichertem Text und wirft nie. `null` (nichts gespeichert) ergibt eine
 * leere Liste. `pick` holt die Liste heraus, wenn sie nicht selbst das äußerste Element ist.
 */
export function readLegacy(text: string | null, pick: (data: unknown) => unknown = (data) => data): LegacyRead {
  if (text === null) return { ok: true, items: [] }
  let data: unknown
  try {
    data = JSON.parse(text)
  } catch {
    return { ok: false, reason: 'not-json' }
  }
  try {
    const items = pick(data)
    return Array.isArray(items) ? { ok: true, items } : { ok: false, reason: 'wrong-format' }
  } catch {
    return { ok: false, reason: 'wrong-format' }
  }
}

/** Der Titel steht in der alten Liste meist unter einem anderen Namen, deshalb nach der Umrechnung suchen. */
function titleAfter<T>(row: T, convert: LegacyConverter<T>): string {
  try {
    return titleOf(convert(row))
  } catch {
    return ''
  }
}

/** Vergleicht eine ältere Merkliste mit dem Bestand. Vorhandene Einträge werden nie ersetzt. */
export function previewLegacy<T>(
  items: readonly T[],
  convert: LegacyConverter<T>,
  existing: readonly BookmarkEntry[],
  defaults: ParseDefaults,
  options: LegacyOptions = {},
): ImportPreview {
  const read = (row: unknown): BookmarkEntry | SkippedEntry['reason'] => {
    try {
      const candidate = convert(row as T)
      if (!candidate) return 'conversion'
      const parsed = parseEntry({ ...candidate, id: options.mapId?.(candidate.id) ?? candidate.id }, defaults)
      return parsed.ok ? { ...parsed.entry, version: 0 } : parsed.field
    } catch {
      return 'conversion'
    }
  }
  return { ...compareRows(items, existing, read, (row) => titleAfter(row as T, convert)), canReplace: false }
}
