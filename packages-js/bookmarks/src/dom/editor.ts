// Stand, Notiz, Speicherstand und Konflikt eines Eintrags; benutzt vom Dialog und von der Liste.
import type { Bookmarks } from '../types'
import type { BookmarkText } from '../messages'
import { LIMITS, type BookmarkEntry } from '../model'
import { button, domId, el, setText } from './element'
import { saveText, statusLabel, versionLines } from './labels'

const MAX_ROWS = 16

/**
 * Lässt das Notizfeld mit dem Text wachsen. Das übernimmt der Browser (`field-sizing` in
 * bookmarks.css); wo er es nicht kann, zählt diese Funktion die Zeilen ohne Stilattribut hoch.
 */
function growWithText(note: HTMLTextAreaElement): () => void {
  if (globalThis.CSS?.supports?.('field-sizing', 'content')) return () => undefined
  const measure = (): void => {
    let rows = 2
    note.rows = rows
    while (note.scrollHeight > note.clientHeight && rows < MAX_ROWS) {
      rows += 1
      note.rows = rows
    }
  }
  // Beim ersten Füllen ist das Feld noch nicht in der Seite und hat keine Maße.
  return () => (note.isConnected ? measure() : void requestAnimationFrame(measure))
}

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

interface EditorFocus {
  stay(): void
  leave(): () => void
}

function conflictBox(bookmarks: Bookmarks, t: BookmarkText, id: string, focus: EditorFocus): (box: HTMLElement) => void {
  let shown = ''
  const decide = (choice: 'mine' | 'theirs') => (): void => {
    const leave = focus.leave()
    bookmarks.resolveConflict(id, choice)
    if (bookmarks.get(id)) focus.stay()
    else leave()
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

/** Felder eines Eintrags. `leave` merkt sich vorab das Fokusziel für den Fall, dass der Eintrag verschwindet. */
export function createEditor(bookmarks: Bookmarks, t: BookmarkText, entry: BookmarkEntry, leave: EditorFocus['leave'] = () => () => undefined): Editor {
  const { id } = entry
  const [statusId, noteId] = [domId('status'), domId('note')]
  const select = el('select', { id: statusId, class: 'fa-bookmark-input', 'aria-label': t('statusOf', { title: entry.title }) })
  const note = el('textarea', { id: noteId, class: 'fa-bookmark-input fa-bookmark-note', rows: '2', maxlength: String(LIMITS.note), 'aria-label': t('noteOf', { title: entry.title }) })
  const grow = growWithText(note)
  const state = el('p', { class: 'fa-bookmark-muted fa-bookmark-state' })
  const box = el('div', { class: 'fa-bookmark-conflict', role: 'alert' })
  const showConflict = conflictBox(bookmarks, t, id, { stay: () => select.focus(), leave })
  select.addEventListener('change', () => bookmarks.setStatus(id, select.value))
  note.addEventListener('input', () => {
    bookmarks.setNote(id, note.value)
    grow()
  })
  note.addEventListener('change', () => void bookmarks.flush())
  const update = (next: BookmarkEntry): void => {
    syncOptions(select, bookmarks, t, next.status)
    if (note.value !== next.note) {
      note.value = next.note
      grow()
    }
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
    el('div', { class: 'fa-bookmark-field fa-bookmark-notefield' }, el('label', { for: noteId }, t('note')), note),
    state,
    box,
  )
  return { node, update }
}
