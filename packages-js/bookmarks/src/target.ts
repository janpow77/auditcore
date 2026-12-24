// Angaben der Anwendung zu einem Gegenstand: annehmen, was brauchbar ist, und benennen, was nicht.
import { clip, DETAIL_LIMITS, isDeadline, LIMITS, safeUrl, type BookmarkDetail, type BookmarkEntry, type BookmarkTarget } from './model'

/** Feld einer Angabe der Anwendung. */
export type TargetField = keyof BookmarkTarget

/** Neue Angaben zu einem gemerkten Gegenstand; was fehlt oder leer ist, bleibt wie gemerkt. */
export type BookmarkRefresh = Pick<BookmarkTarget, 'id'> & Partial<BookmarkTarget>

/**
 * Ergebnis des Merkens. `omitted` nennt unpassende Nebenangaben, die ganz oder teilweise fehlen.
 * Nur ohne Kennung, Titel oder gültige Adresse wird nichts gemerkt; `field` nennt die erste davon.
 */
export type AddResult = { ok: true; entry: BookmarkEntry; omitted: TargetField[] } | { ok: false; field: 'id' | 'title' | 'url' }

/** Brauchbare Werte; Fehlendes und Leeres kommt nicht vor, Unpassendes steht in `invalid`. */
export interface CleanTarget {
  values: Partial<BookmarkTarget>
  invalid: TargetField[]
}

const isBlank = (value: unknown): boolean => value === undefined || value === null || (typeof value === 'string' && value.trim() === '')

/** Liefert `null` für einen unpassenden Wert. */
const READERS: { [K in Exclude<TargetField, 'details'>]: (value: string) => string | null } = {
  id: (value) => (value.length <= LIMITS.id ? value : null),
  title: (value) => clip(value, LIMITS.title),
  url(value) {
    const url = safeUrl(value)
    return url !== null && url.length <= LIMITS.url ? url : null
  },
  source: (value) => clip(value, LIMITS.source),
  kind: (value) => clip(value, LIMITS.kind),
  deadline: (value) => (isDeadline(value) ? value : null),
}

function readPair(pair: unknown): BookmarkDetail | 'blank' | null {
  if (typeof pair !== 'object' || pair === null) return null
  const { label, value } = pair as Record<string, unknown>
  if (isBlank(label) || isBlank(value)) return 'blank'
  if (typeof label !== 'string' || typeof value !== 'string') return null
  return { label: clip(label, DETAIL_LIMITS.label), value: clip(value, DETAIL_LIMITS.value) }
}

/** Behält die ersten zwölf brauchbaren Paare; `complete: false`, wenn dabei etwas wegfiel. */
function readDetails(value: unknown): { pairs: BookmarkDetail[]; complete: boolean } {
  if (isBlank(value)) return { pairs: [], complete: true }
  if (!Array.isArray(value)) return { pairs: [], complete: false }
  const pairs = new Map<string, BookmarkDetail>()
  let complete = true
  for (const item of value as unknown[]) {
    const pair = readPair(item)
    if (pair === 'blank') continue
    if (pair && !pairs.has(pair.label) && pairs.size < DETAIL_LIMITS.count) pairs.set(pair.label, pair)
    else complete = false
  }
  return { pairs: [...pairs.values()], complete }
}

/** Prüft jede Angabe für sich, damit eine unpassende die anderen nicht mitreißt. */
export function cleanTarget(target: Partial<Record<TargetField, unknown>>): CleanTarget {
  const values: Partial<BookmarkTarget> = {}
  const invalid: TargetField[] = []
  for (const field of Object.keys(READERS) as (keyof typeof READERS)[]) {
    const raw = target[field]
    if (isBlank(raw)) continue
    const value = typeof raw === 'string' ? READERS[field](raw) : null
    if (value === null) invalid.push(field)
    else values[field] = value
  }
  const { pairs, complete } = readDetails(target.details)
  if (pairs.length > 0) values.details = pairs
  if (!complete) invalid.push('details')
  return { values, invalid }
}

/** Vorhandene Eckdaten behalten Platz und, ohne neuen Wert, ihren Inhalt; neue kommen ans Ende, solange Platz ist. */
function mergeDetails(old: readonly BookmarkDetail[], fresh: readonly BookmarkDetail[]): BookmarkDetail[] {
  const values = new Map(fresh.map(({ label, value }) => [label, value]))
  const known = new Set(old.map(({ label }) => label))
  const kept = old.map(({ label, value }) => ({ label, value: values.get(label) ?? value }))
  return [...kept, ...fresh.filter(({ label }) => !known.has(label))].slice(0, DETAIL_LIMITS.count)
}

/** Frischt die Angaben der Anwendung auf; Leeres, Fehlendes und Unpassendes ersetzt nie Vorhandenes. */
export function refreshEntry(entry: BookmarkEntry, { values }: CleanTarget, removeDeadline: boolean): BookmarkEntry {
  const merged: BookmarkEntry = { ...entry, ...values, id: entry.id }
  if (removeDeadline && values.deadline === undefined) delete merged.deadline
  const details = mergeDetails(entry.details ?? [], values.details ?? [])
  if (details.length > 0) merged.details = details
  return merged
}
