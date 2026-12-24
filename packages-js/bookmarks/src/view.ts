// Auswahl und Reihenfolge der Liste.
import { deadlineTime } from './dates'
import type { BookmarkEntry } from './model'
import type { BookmarkStatus } from './statuses'

/** Sortierung: nächste Frist zuerst (abgelaufene und fehlende am Ende) oder zuletzt geändert zuerst. */
export type BookmarkSort = 'deadline' | 'updated'

/** Filter der Liste; `status` leer = alle. */
export interface BookmarkQuery {
  status: string
  search: string
  /** Art; `null` = ohne Art, fehlend = alle. */
  kind?: string | null
  sort: BookmarkSort
}

function fold(text: string): string {
  return text.normalize('NFKC').toLocaleLowerCase('de')
}

function compareText(left: string, right: string): number {
  return left < right ? -1 : Number(left > right)
}

/** Kommende Fristen aufsteigend, danach abgelaufene (jüngste zuerst), zuletzt Einträge ohne Frist. */
function deadlineOrder(entry: BookmarkEntry, now: number): [group: number, order: number] {
  if (entry.deadline === undefined) return [2, 0]
  const time = deadlineTime(entry.deadline)
  return time >= now ? [0, time] : [1, -time]
}

/** Filtert und sortiert; alle Suchwörter müssen in Titel, Quelle, Art, Notiz oder Eckdaten vorkommen. */
export function selectEntries(entries: readonly BookmarkEntry[], query: BookmarkQuery, now: Date): BookmarkEntry[] {
  const words = fold(query.search).split(/\s+/).filter(Boolean)
  const matches = entries.filter((entry) => {
    if (query.status !== '' && entry.status !== query.status) return false
    if (query.kind !== undefined && (entry.kind ?? null) !== query.kind) return false
    const details = (entry.details ?? []).map(({ label, value }) => `${label} ${value}`)
    const haystack = fold([entry.title, entry.source, entry.kind ?? '', entry.note, ...details].join('\n'))
    return words.every((word) => haystack.includes(word))
  })
  const byUpdate = (a: BookmarkEntry, b: BookmarkEntry): number => compareText(b.updatedAt, a.updatedAt) || compareText(a.id, b.id)
  const byDeadline = (a: BookmarkEntry, b: BookmarkEntry): number => {
    const [left, right] = [deadlineOrder(a, now.getTime()), deadlineOrder(b, now.getTime())]
    return left[0] - right[0] || left[1] - right[1] || byUpdate(a, b)
  }
  return matches.sort(query.sort === 'deadline' ? byDeadline : byUpdate)
}

/** Bekannte Stände und dahinter alle unbekannten, die im Bestand vorkommen (`known: false`). */
export function statusOptions(entries: readonly BookmarkEntry[], statuses: readonly BookmarkStatus[]): (BookmarkStatus & { known: boolean })[] {
  const known = new Set(statuses.map((status) => status.id))
  const unknown = [...new Set(entries.map((entry) => entry.status))].filter((id) => !known.has(id)).sort(compareText)
  return [...statuses.map((status) => ({ ...status, known: true })), ...unknown.map((id) => ({ id, label: id, known: false }))]
}

/** Vorkommende Arten nach Namen, dahinter `null`, wenn es Einträge ohne Art gibt. */
export function kindOptions(entries: readonly BookmarkEntry[]): (string | null)[] {
  const kinds = [...new Set(entries.flatMap(({ kind }) => (kind === undefined ? [] : [kind])))].sort((a, b) => a.localeCompare(b, 'de'))
  return entries.some(({ kind }) => kind === undefined) ? [...kinds, null] : kinds
}

/** Ist die Frist abgelaufen? */
export function isOverdue(entry: BookmarkEntry, now: Date): boolean {
  return entry.deadline !== undefined && deadlineTime(entry.deadline) < now.getTime()
}
