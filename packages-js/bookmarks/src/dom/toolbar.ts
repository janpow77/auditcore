// Suche, Filter nach Stand und Sortierung.
import type { Bookmarks, BookmarksState } from '../types'
import type { BookmarkText } from '../messages'
import { kindOptions, statusOptions, type BookmarkQuery, type BookmarkSort } from '../view'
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

const kindValue = (kind: string | null): string => (kind === null ? 'none' : `kind:${kind}`)

/** Filter nach Art; sichtbar und wirksam nur, solange mehr als eine Art vorkommt. */
function kindFilter(t: BookmarkText, changed: () => void): { node: HTMLElement; query(): Pick<BookmarkQuery, 'kind'>; update(state: BookmarksState): void; reset(): void } {
  const select = el('select', { class: 'fa-bookmark-input' })
  select.addEventListener('change', changed)
  const node = field(t('kindFilter'), select)
  let kinds: (string | null)[] = []
  let shown = ''
  return {
    node,
    query() {
      const kind = node.hidden ? undefined : kinds.find((candidate) => kindValue(candidate) === select.value)
      return kind === undefined ? {} : { kind }
    },
    update({ entries }) {
      const selected = select.value
      kinds = kindOptions(entries)
      node.hidden = kinds.filter((kind) => kind !== null).length < 2
      const count = (kind: string | null): number => entries.filter((entry) => (entry.kind ?? null) === kind).length
      const options = kinds.map((kind) => ({ id: kindValue(kind), text: kind === null ? t('kindNone', { count: count(kind) }) : t('kindOption', { kind, count: count(kind) }) }))
      const key = JSON.stringify(options)
      if (key === shown) return
      shown = key
      select.replaceChildren(el('option', { value: '' }, t('kindAll')), ...options.map(({ id, text }) => el('option', { value: id }, text)))
      select.value = options.some(({ id }) => id === selected) ? selected : ''
    },
    reset() {
      select.value = ''
    },
  }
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
  const kind = kindFilter(t, changed)
  let shown = ''
  return {
    node: el('div', { class: 'fa-bookmark-toolbar', role: 'search' }, field(t('search'), search), field(t('filter'), filter), kind.node, field(t('sort'), order)),
    query: () => ({ ...kind.query(), search: search.value, status: filter.value, sort: order.value === 'updated' ? 'updated' : 'deadline' }),
    update(state) {
      const { entries } = state
      kind.update(state)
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
      kind.reset()
      changed()
      search.focus()
    },
    focus: () => search.focus(),
  }
}
