// Stand, Notiz, Speicherstand und Konflikt eines Eintrags; benutzt vom Dialog und von der Liste.
import type { Bookmarks } from '../bookmarks'
import type { BookmarkText } from '../messages'
import { LIMITS, type BookmarkEntry } from '../model'
import { button, domId, el, setText } from './element'
import { saveText, statusLabel, versionLines } from './labels'

export interface Editor {
  node: HTMLElement
  update(entry: BookmarkEntry): void
}

function syncOptions(select: HTMLSelectElement, bookmarks: Bookmarks, t: BookmarkText, status: string): void {
  const known = bookmarks.statuses.map(({ id, label }) => ({ id, label }))
  const options = known.some(({ id }) => id === status) ? known : [...known, { id: status, label: statusLabel(t, known, status) }]
  const current = Array.from(select.options, (option) => option.value)
  if (options.length !== current.length || options.some(({ id }, index) => id !== current[index])) {
    select.replaceChildren(...options.map(({ id, label }) => el('option', { value: id }, label)))
  }
  if (select.value !== status) select.value = status
}

function conflictBox(bookmarks: Bookmarks, t: BookmarkText, id: string, focusBack: () => void): (box: HTMLElement) => void {
  let shown = ''
  const decide = (choice: 'mine' | 'theirs') => (): void => {
    bookmarks.resolveConflict(id, choice)
    focusBack()
  }
  return (box) => {
    const { state, theirs } = bookmarks.status(id)
    const key = state === 'conflict' ? JSON.stringify(theirs) : ''
    if (key === shown) return
    shown = key
    if (!key) return box.replaceChildren()
    const lines = theirs ? [t('conflictChanged'), ...versionLines(t, bookmarks.statuses, theirs)] : [t('conflictRemoved')]
    box.replaceChildren(
      el(
        'div',
        { class: 'fa-bookmark-notice fa-bookmark-notice--alert' },
        ...lines.map((line) => el('p', { class: 'fa-bookmark-text' }, line)),
        el('div', { class: 'fa-bookmark-actions' }, button(t('conflictMine'), decide('mine')), button(t(theirs ? 'conflictTheirs' : 'conflictAcceptRemoval'), decide('theirs'))),
      ),
    )
  }
}

/** Felder eines Eintrags. `focusBack` setzt den Fokus, wenn eine Entscheidung ihre Schaltfläche entfernt. */
export function createEditor(bookmarks: Bookmarks, t: BookmarkText, entry: BookmarkEntry): Editor {
  const { id } = entry
  const [statusId, noteId] = [domId('status'), domId('note')]
  const select = el('select', { id: statusId, class: 'fa-bookmark-input', 'aria-label': t('statusOf', { title: entry.title }) })
  const note = el('textarea', { id: noteId, class: 'fa-bookmark-input', rows: '3', maxlength: String(LIMITS.note), 'aria-label': t('noteOf', { title: entry.title }) })
  const state = el('p', { class: 'fa-bookmark-muted' })
  const box = el('div', { role: 'alert' })
  const showConflict = conflictBox(bookmarks, t, id, () => select.focus())
  select.addEventListener('change', () => bookmarks.setStatus(id, select.value))
  note.addEventListener('input', () => bookmarks.setNote(id, note.value))
  note.addEventListener('change', () => void bookmarks.flush())
  const update = (next: BookmarkEntry): void => {
    syncOptions(select, bookmarks, t, next.status)
    if (note.value !== next.note) note.value = next.note
    const status = bookmarks.status(id)
    setText(state, saveText(t, status))
    state.classList.toggle('fa-bookmark-error', status.state === 'failed' || status.state === 'conflict')
    showConflict(box)
  }
  update(entry)
  const node = el(
    'div',
    { class: 'fa-bookmark-editor' },
    el('div', { class: 'fa-bookmark-field' }, el('label', { for: statusId }, t('status')), select),
    el('div', { class: 'fa-bookmark-field' }, el('label', { for: noteId }, t('note')), note),
    state,
    box,
  )
  return { node, update }
}
