// Suche, Filter nach Stand und Sortierung.
import type { Bookmarks, BookmarksState } from '../bookmarks'
import type { BookmarkText } from '../messages'
import { statusOptions, type BookmarkQuery, type BookmarkSort } from '../view'
import { domId, el } from './element'

export interface Toolbar {
  node: HTMLElement
  query(): BookmarkQuery
  update(state: BookmarksState): void
  reset(): void
  focus(): void
}

function field(label: string, control: HTMLElement): HTMLElement {
  control.id = domId('control')
  return el('div', { class: 'fa-bookmark-field' }, el('label', { for: control.id }, label), control)
}

export function createToolbar(bookmarks: Bookmarks, t: BookmarkText, sort: BookmarkSort, changed: () => void): Toolbar {
  const search = el('input', { type: 'search', class: 'fa-bookmark-input', autocomplete: 'off' })
  const filter = el('select', { class: 'fa-bookmark-input' })
  const order = el(
    'select',
    { class: 'fa-bookmark-input' },
    el('option', { value: 'deadline', selected: sort === 'deadline' }, t('sortDeadline')),
    el('option', { value: 'updated', selected: sort === 'updated' }, t('sortUpdated')),
  )
  search.addEventListener('input', changed)
  filter.addEventListener('change', changed)
  order.addEventListener('change', changed)
  let shown = ''
  return {
    node: el('div', { class: 'fa-bookmark-toolbar', role: 'search' }, field(t('search'), search), field(t('filter'), filter), field(t('sort'), order)),
    query: () => ({ search: search.value, status: filter.value, sort: order.value === 'updated' ? 'updated' : 'deadline' }),
    update({ entries }) {
      const selected = filter.value
      const count = (id: string): number => entries.filter((entry) => entry.status === id).length
      const options = statusOptions(entries, bookmarks.statuses).map(({ id, label, known }) => ({
        id,
        text: t('filterOption', { status: known ? label : t('unknownStatus', { status: id }), count: count(id) }),
      }))
      // Der gewählte unbekannte Stand bleibt wählbar, auch wenn sein letzter Eintrag gerade umgestellt wurde.
      if (selected && !options.some(({ id }) => id === selected)) options.push({ id: selected, text: t('filterOption', { status: t('unknownStatus', { status: selected }), count: 0 }) })
      const all = [{ id: '', text: t('filterAll', { count: entries.length }) }, ...options]
      const key = JSON.stringify(all)
      if (key === shown) return
      shown = key
      filter.replaceChildren(...all.map(({ id, text }) => el('option', { value: id }, text)))
      filter.value = selected
    },
    reset() {
      search.value = ''
      filter.value = ''
      changed()
      search.focus()
    },
    focus: () => search.focus(),
  }
}
