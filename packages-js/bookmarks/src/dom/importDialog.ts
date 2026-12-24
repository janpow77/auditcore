// Vorschau eines Imports: neu, vorhanden, abweichend, ausgelassen. Übernommen wird erst auf Knopfdruck.
import type { Bookmarks, ImportMode, ImportResult } from '../bookmarks'
import type { BookmarkText } from '../messages'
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

const FIELDS = { title: 'fieldTitle', url: 'fieldUrl', source: 'fieldSource', deadline: 'fieldDeadline', status: 'status', note: 'note' } as const

/** Je abweichendem Feld eine Zeile mit beiden Werten. */
function differences(bookmarks: Bookmarks, t: BookmarkText, here: BookmarkEntry, file: BookmarkEntry): string[] {
  const shown = (entry: BookmarkEntry, field: keyof typeof FIELDS): string =>
    (field === 'status' ? statusLabel(t, bookmarks.statuses, entry.status) : entry[field]) || t('importMissing')
  return (Object.keys(FIELDS) as (keyof typeof FIELDS)[])
    .filter((field) => here[field] !== file[field])
    .map((field) => t('importDifference', { field: t(FIELDS[field]), here: shown(here, field), file: shown(file, field) }))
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
