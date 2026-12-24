// Eine Zeile der Merkliste. Zeilen bleiben über Änderungen hinweg dieselben Elemente,
// damit Fokus und Schreibmarke in der Notiz erhalten bleiben.
import type { Bookmarks } from '../bookmarks'
import { formatDeadline, formatInstant, type BookmarkLocale } from '../dates'
import type { BookmarkText } from '../messages'
import type { BookmarkEntry } from '../model'
import { isOverdue } from '../view'
import { createEditor } from './editor'
import { button, el, setText } from './element'

export interface Row {
  node: HTMLLIElement
  update(entry: BookmarkEntry): void
  focus(): void
}

export interface RowContext {
  bookmarks: Bookmarks
  t: BookmarkText
  locale: BookmarkLocale
  now(): Date
  remove(entry: BookmarkEntry): void
}

export function createRow(context: RowContext, first: BookmarkEntry): Row {
  const { bookmarks, t, locale } = context
  let entry = first
  const link = el('a', { class: 'fa-bookmark-link', target: '_blank', rel: 'noopener noreferrer' })
  const source = el('span')
  const deadline = el('span')
  const updated = el('span')
  const editor = createEditor(bookmarks, t, entry)
  const remove = button(t('remove'), () => context.remove(entry), { icon: 'trash' })
  const update = (next: BookmarkEntry): void => {
    entry = next
    setText(link, next.title)
    // `next.url` ist durch parseEntry gelaufen und damit immer http oder https.
    if (link.getAttribute('href') !== next.url) link.setAttribute('href', next.url)
    setText(source, next.source ? t('source', { source: next.source }) : '')
    source.hidden = !next.source
    const overdue = isOverdue(next, context.now())
    setText(deadline, next.deadline ? t(overdue ? 'overdue' : 'deadline', { date: formatDeadline(next.deadline, locale) }) : t('noDeadline'))
    deadline.classList.toggle('fa-bookmark-error', overdue)
    setText(updated, t('updated', { date: formatInstant(next.updatedAt, locale) }))
    remove.setAttribute('aria-label', t('removeOf', { title: next.title }))
    editor.update(next)
  }
  update(first)
  const node = el(
    'li',
    { class: 'fa-bookmark-item' },
    el('h3', { class: 'fa-bookmark-item__title' }, link),
    el('p', { class: 'fa-bookmark-meta' }, source, deadline, updated),
    editor.node,
    el('div', { class: 'fa-bookmark-actions' }, remove),
  )
  return { node, update, focus: () => link.focus() }
}
