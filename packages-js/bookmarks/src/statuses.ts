import { LIMITS } from './model'

/** Stand, den ein Eintrag haben kann; `id` wird gespeichert, `label` angezeigt. */
export interface BookmarkStatus {
  id: string
  label: string
}

/** Voreingestellte Stände: interessant, in Arbeit, erledigt, verworfen. */
export const DEFAULT_STATUSES: readonly BookmarkStatus[] = [
  { id: 'interested', label: 'interessant' },
  { id: 'in-progress', label: 'in Arbeit' },
  { id: 'done', label: 'erledigt' },
  { id: 'dismissed', label: 'verworfen' },
]

/** Prüft die Stände der Anwendung: mindestens einer, Kennungen eindeutig, nichts leer. */
export function checkStatuses(statuses: readonly BookmarkStatus[]): readonly BookmarkStatus[] {
  const ids = new Set(statuses.map((status) => status.id))
  const valid = statuses.every((status) => status.id.trim() && status.id.length <= LIMITS.status && status.label.trim())
  if (statuses.length === 0 || ids.size !== statuses.length || !valid) {
    throw new Error('statuses: mindestens ein Stand, Kennungen eindeutig, Kennung und Bezeichnung nicht leer')
  }
  return statuses
}
