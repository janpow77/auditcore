// Übersetzt Gründe und Stände in Anzeigetexte.
import type { SaveSummary } from '../types'
import type { BookmarkEntry } from '../model'
import type { BookmarkMessageKey, BookmarkText } from '../messages'
import type { BookmarkStatus } from '../statuses'
import type { StoreFailure } from '../store'
import type { AddResult, TargetField } from '../target'
import type { ImportRejection, SkippedEntry } from '../transfer'

const FAILURES: Record<StoreFailure, BookmarkMessageKey> = {
  full: 'failureFull',
  blocked: 'failureBlocked',
  newer: 'failureNewer',
  corrupt: 'failureCorrupt',
  unavailable: 'failureUnavailable',
}

const REJECTIONS: Record<ImportRejection, BookmarkMessageKey> = {
  'too-large': 'rejectTooLarge',
  'not-json': 'rejectNotJson',
  'wrong-format': 'rejectWrongFormat',
  newer: 'rejectNewer',
  'other-app': 'rejectOtherApp',
  'too-many': 'rejectTooMany',
}

const SAVE_STATES: Record<SaveSummary['state'], BookmarkMessageKey> = {
  idle: 'saveIdle',
  pending: 'savePending',
  saving: 'saveSaving',
  saved: 'saveSaved',
  failed: 'saveFailed',
  conflict: 'saveConflict',
}

const FIELD_LABELS: Record<TargetField, BookmarkMessageKey> = {
  id: 'fieldId',
  title: 'fieldTitle',
  url: 'fieldUrl',
  source: 'fieldSource',
  kind: 'fieldKind',
  deadline: 'fieldDeadline',
  details: 'fieldDetails',
}

/** Meldung nach dem Merken: weggelassene Nebenangaben oder der Grund der Ablehnung; sonst leer. */
export function addText(t: BookmarkText, result: AddResult): string {
  if (!result.ok) return t('addRefused', { field: t(FIELD_LABELS[result.field]) })
  return result.omitted.length > 0 ? t('addPartial', { fields: result.omitted.map((field) => t(FIELD_LABELS[field])).join(', ') }) : ''
}

export function failureText(t: BookmarkText, code: StoreFailure | 'changed' | null): string {
  return code === 'changed' ? t('importChanged') : t(FAILURES[code ?? 'unavailable'])
}

export function rejectionText(t: BookmarkText, reason: ImportRejection): string {
  return t(REJECTIONS[reason])
}

export function saveText(t: BookmarkText, save: SaveSummary): string {
  return t(SAVE_STATES[save.state], save.state === 'failed' ? { reason: failureText(t, save.code) } : undefined)
}

export function skipText(t: BookmarkText, reason: SkippedEntry['reason']): string {
  if (reason === 'duplicate') return t('skipDuplicate')
  return reason === 'conversion' ? t('skipConversion') : t('skipField', { field: reason })
}

/** Bezeichnung eines Stands; unbekannte Kennungen werden ausdrücklich so benannt. */
export function statusLabel(t: BookmarkText, statuses: readonly BookmarkStatus[], id: string): string {
  return statuses.find((status) => status.id === id)?.label ?? t('unknownStatus', { status: id })
}

/** Stand und Notiz einer Fassung als zwei Textzeilen. */
export function versionLines(t: BookmarkText, statuses: readonly BookmarkStatus[], entry: BookmarkEntry): string[] {
  return [t('versionStatus', { status: statusLabel(t, statuses, entry.status) }), entry.note ? t('versionNote', { note: entry.note }) : t('versionNoNote')]
}
