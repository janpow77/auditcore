// Vorschau eines Imports: neu, vorhanden, abweichend, ausgelassen. Übernommen wird erst auf Knopfdruck.
import type { Bookmarks, ImportMode, ImportResult } from '../types'
import type { BookmarkMessageKey, BookmarkText } from '../messages'
import type { BookmarkEntry } from '../model'
import type { ImportPreview } from '../transfer'
import { button, el, openDialog } from './element'
import { failureText, skipText, statusLabel } from './labels'

const SHOWN = 50

function group(t: BookmarkText, label: string, rows: readonly Node[]): HTMLElement {
  if (rows.length === 0) return el('p', { class: 'fa-bookmark-text' }, label)
  const more = rows.length > SHOWN ? [el('li', {}, t('importMore', { count: rows.length - SHOWN }))] : []
  return el('details', { class: 'fa-bookmark-group' }, el('summary', {}, label), el('ul', {}, ...rows.slice(0, SHOWN), ...more))
}

type Shown = { key: BookmarkMessageKey; value(entry: BookmarkEntry): string | undefined }

/** Eckdaten: je Bezeichnung, die nicht auf beiden Seiten gleich ist, ein Paar aus beiden Werten. */
function detailDifferences(here: BookmarkEntry, file: BookmarkEntry): [string, string | undefined, string | undefined][] {
  const values = (entry: BookmarkEntry): Map<string, string> => new Map((entry.details ?? []).map(({ label, value }) => [label, value]))
  const [left, right] = [values(here), values(file)]
  return [...new Set([...left.keys(), ...right.keys()])].filter((label) => left.get(label) !== right.get(label)).map((label) => [label, left.get(label), right.get(label)])
}

/** Je abweichender Angabe eine Zeile mit beiden Werten. */
function differences(bookmarks: Bookmarks, t: BookmarkText, here: BookmarkEntry, file: BookmarkEntry): string[] {
  const fields: Shown[] = [
    { key: 'fieldTitle', value: (entry) => entry.title },
    { key: 'fieldUrl', value: (entry) => entry.url },
    { key: 'fieldSource', value: (entry) => entry.source },
    { key: 'fieldKind', value: (entry) => entry.kind },
    { key: 'fieldDeadline', value: (entry) => entry.deadline },
    { key: 'fieldUnavailable', value: (entry) => entry.unavailableSince },
    { key: 'status', value: (entry) => statusLabel(t, bookmarks.statuses, entry.status) },
    { key: 'note', value: (entry) => entry.note },
  ]
  const line = (field: string, left?: string, right?: string): string => t('importDifference', { field, here: left || t('importMissing'), file: right || t('importMissing') })
  const lines = [
    ...fields.filter(({ value }) => value(here) !== value(file)).map(({ key, value }) => line(t(key), value(here), value(file))),
    ...detailDifferences(here, file).map(([label, left, right]) => line(label, left, right)),
  ]
  if (lines.length > 0) return lines
  // Es bleibt nur eine andere Reihenfolge der Eckdaten.
  const order = (entry: BookmarkEntry): string => (entry.details ?? []).map(({ label }) => label).join(', ')
  return [line(t('fieldDetails'), order(here), order(file))]
}

function groups(bookmarks: Bookmarks, t: BookmarkText, preview: ImportPreview): HTMLElement[] {
  const titles = (entries: readonly BookmarkEntry[]): Node[] => entries.map((entry) => el('li', {}, entry.title))
  const differing = preview.differing.map(({ current, incoming }) =>
    el(
      'li',
      {},
      current.title,
      ...differences(bookmarks, t, current, incoming).map((line) => el('p', { class: 'fa-bookmark-text' }, line)),
    ),
  )
  const skipped = preview.skipped.map(({ position, title, reason }) =>
    el('li', {}, t('importPosition', { position, title: title || t('importUntitled'), reason: skipText(t, reason) })),
  )
  return [
    group(t, t('importNew', { count: preview.added.length }), titles(preview.added)),
    group(t, t('importUnchanged', { count: preview.unchanged.length }), titles(preview.unchanged)),
    group(t, t('importDiffering', { count: preview.differing.length }), differing),
    group(t, t('importSkipped', { count: preview.skipped.length }), skipped),
  ]
}

export function importResultText(t: BookmarkText, result: ImportResult): string {
  const { added, replaced, failed } = result
  return failed ? t('importPartial', { added, replaced, failed, reason: failureText(t, result.code) }) : t('importDone', { added, replaced })
}

/** Zeigt die Vorschau; `done` erhält das Ergebnis einer Übernahme. */
export function openImportDialog(bookmarks: Bookmarks, t: BookmarkText, preview: ImportPreview, done: (result: ImportResult) => void): { close(): void } {
  const apply = (mode: ImportMode) => (): void => {
    for (const node of [onlyNew, replace]) node.disabled = true
    void bookmarks.applyImport(preview, mode).then((result) => {
      dialog.close()
      done(result)
    })
  }
  const [added, differing] = [preview.added.length, preview.differing.length]
  const onlyNew = button(t('importApplyNew', { count: added }), apply('new'), { tone: 'primary' })
  const replace = button(t('importApplyReplace', { count: added + differing }), apply('replace'))
  onlyNew.hidden = added === 0
  replace.hidden = differing === 0 || !preview.canReplace
  const hints = [
    ...(added + differing === 0 ? [t('importNothing')] : []),
    ...(differing > 0 && !preview.canReplace ? [t('importReplaceBlocked')] : []),
  ].map((text) => el('p', { class: 'fa-bookmark-notice' }, text))
  const body = [el('p', { class: 'fa-bookmark-text' }, t('importIntro')), ...groups(bookmarks, t, preview), ...hints, el('div', { class: 'fa-bookmark-actions' }, onlyNew, replace)]
  const dialog = openDialog(t('importTitle'), body, { closeLabel: t('close'), onClose: () => undefined })
  return dialog
}
