// Eine Zeile der Merkliste. Zeilen bleiben über Änderungen hinweg dieselben Elemente,
// damit Fokus und Schreibmarke in der Notiz erhalten bleiben.
import type { Bookmarks } from '../types'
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
  /** Fokusziel, falls diese Zeile gleich verschwindet; vor der Änderung aufrufen. */
  leave(id: string): () => void
}

/** Eckdaten als Beschreibungsliste; neu aufgebaut nur bei geändertem Inhalt. */
function detailList(): { node: HTMLElement; update(entry: BookmarkEntry): void } {
  const node = el('dl', { class: 'fa-bookmark-details' })
  let shown = ''
  return {
    node,
    update({ details = [] }) {
      const key = JSON.stringify(details)
      node.hidden = details.length === 0
      if (key === shown) return
      shown = key
      node.replaceChildren(...details.map(({ label, value }) => el('div', {}, el('dt', {}, label), el('dd', {}, value))))
    },
  }
}

export function createRow(context: RowContext, first: BookmarkEntry): Row {
  const { bookmarks, t, locale } = context
  let entry = first
  const link = el('a', { class: 'fa-bookmark-link', target: '_blank', rel: 'noopener noreferrer' })
  const source = el('span')
  const kind = el('span')
  const deadline = el('span')
  const updated = el('span')
  const unavailable = el('p', { class: 'fa-bookmark-unavailable' })
  const details = detailList()
  const editor = createEditor(bookmarks, t, entry, () => context.leave(first.id))
  const remove = button(t('remove'), () => context.remove(entry), { icon: 'trash' })
  const update = (next: BookmarkEntry): void => {
    entry = next
    setText(link, next.title)
    // `next.url` ist durch parseEntry gelaufen und damit immer http oder https.
    if (link.getAttribute('href') !== next.url) link.setAttribute('href', next.url)
    setText(source, next.source ? t('source', { source: next.source }) : '')
    source.hidden = !next.source
    setText(kind, next.kind ? t('kind', { kind: next.kind }) : '')
    kind.hidden = !next.kind
    const overdue = isOverdue(next, context.now())
    setText(deadline, next.deadline ? t(overdue ? 'overdue' : 'deadline', { date: formatDeadline(next.deadline, locale) }) : t('noDeadline'))
    deadline.classList.toggle('fa-bookmark-error', overdue)
    setText(updated, t('updated', { date: formatInstant(next.updatedAt, locale) }))
    unavailable.hidden = next.unavailableSince === undefined
    setText(unavailable, next.unavailableSince ? t('unavailable', { date: formatDeadline(next.unavailableSince, locale) }) : '')
    details.update(next)
    remove.setAttribute('aria-label', t('removeOf', { title: next.title }))
    editor.update(next)
  }
  update(first)
  const node = el(
    'li',
    { class: 'fa-bookmark-item' },
    el('h3', { class: 'fa-bookmark-item__title' }, link),
    el('p', { class: 'fa-bookmark-meta' }, kind, source, deadline, updated),
    unavailable,
    details.node,
    editor.node,
    el('div', { class: 'fa-bookmark-actions' }, remove),
  )
  return { node, update, focus: () => link.focus() }
}
