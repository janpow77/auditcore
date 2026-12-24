// Merkliste mit Suche, Filter, Sortierung, Rückgängig, Export und Import.
import type { Bookmarks, BookmarksState } from '../bookmarks'
import { createText, type BookmarkText, type BookmarkTextOptions } from '../messages'
import type { BookmarkEntry } from '../model'
import { IMPORT_LIMITS } from '../transfer'
import { selectEntries, type BookmarkSort } from '../view'
import type { Mounted } from './button'
import { saveTextFile } from './download'
import { button, el, liveRegion, setText } from './element'
import { importResultText, openImportDialog } from './importDialog'
import { rejectionText, saveText } from './labels'
import { createNotices, createSaveLine, type Notices } from './notices'
import { createRow, type Row, type RowContext } from './row'
import { createToolbar, type Toolbar } from './toolbar'

/** Einstellungen der Merkliste. */
export interface BookmarkListOptions extends BookmarkTextOptions {
  bookmarks: Bookmarks
  /** Anfängliche Sortierung (Standard `deadline`). */
  sort?: BookmarkSort
  /** Uhr für die Kennzeichnung abgelaufener Fristen. */
  now?: () => Date
}

const PAGE = 50
/** Wartet das Loslassen der Maus ab, bevor die Zeilen nach einer Bearbeitung neu geordnet werden. */
const REORDER_DELAY_MS = 300

class ListView {
  private readonly t: BookmarkText
  private readonly bookmarks: Bookmarks
  private readonly rows = new Map<string, Row>()
  private readonly rowContext: RowContext
  private readonly toolbar: Toolbar
  private readonly notices: Notices
  private readonly saveLine: ReturnType<typeof createSaveLine>
  private readonly live = liveRegion()
  private readonly count = el('p', { class: 'fa-bookmark-muted', role: 'status' })
  private readonly list = el('ul', { class: 'fa-bookmark-list' })
  private readonly empty = el('p', { class: 'fa-bookmark-text' })
  private readonly reset: HTMLButtonElement
  private readonly more: HTMLButtonElement
  private readonly message = el('p', { class: 'fa-bookmark-notice', role: 'status' })
  private readonly root: HTMLElement
  private dialog: { close(): void } | null = null
  private order: string[] = []
  private limit = PAGE
  private lastSave: string
  private timer: ReturnType<typeof setTimeout> | undefined

  constructor(host: HTMLElement, options: BookmarkListOptions) {
    const t = createText(options)
    this.t = t
    this.bookmarks = options.bookmarks
    this.lastSave = options.bookmarks.getState().save.state
    this.rowContext = {
      bookmarks: options.bookmarks,
      t,
      locale: options.locale ?? 'de',
      now: options.now ?? ((): Date => new Date()),
      remove: (entry) => this.remove(entry),
    }
    this.toolbar = createToolbar(this.bookmarks, t, options.sort ?? 'deadline', () => this.requery())
    this.notices = createNotices(t, { undo: () => this.undo(), dismiss: () => this.dismiss(), saveAside: () => this.saveAside() })
    this.saveLine = createSaveLine(this.bookmarks, t, (state) => saveText(t, state.save))
    this.reset = button(t('resetFilter'), () => this.toolbar.reset())
    this.more = button('', () => this.showMore())
    this.list.addEventListener('focusout', () => this.scheduleArrange())
    this.root = el(
      'section',
      { class: 'fa-bookmark-scope fa-bookmark-panel', 'aria-label': t('listLabel') },
      this.toolbar.node,
      el('div', { class: 'fa-bookmark-bar' }, this.saveLine.node, this.transferActions()),
      this.message,
      this.notices.node,
      this.count,
      this.empty,
      this.reset,
      this.list,
      this.more,
      this.live.node,
    )
    host.append(this.root)
    this.show('')
    this.render()
  }

  private transferActions(): HTMLElement {
    const file = el('input', { type: 'file', accept: '.json,application/json', hidden: true, 'aria-label': this.t('import') })
    file.addEventListener('change', () => {
      const chosen = file.files?.[0]
      if (chosen) void this.readImport(chosen)
      file.value = ''
    })
    const day = (): string => new Date().toISOString().slice(0, 10)
    const save = button(this.t('export'), () => saveTextFile(`${this.bookmarks.app}-merkliste-${day()}.json`, this.bookmarks.exportJson()))
    return el('div', { class: 'fa-bookmark-actions' }, save, button(this.t('import'), () => file.click()), file)
  }

  private show(text: string): void {
    this.message.hidden = text === ''
    setText(this.message, text)
  }

  private async readImport(file: File): Promise<void> {
    if (file.size > IMPORT_LIMITS.bytes) return this.show(rejectionText(this.t, 'too-large'))
    const text = await file.text().catch(() => '')
    await this.bookmarks.flush()
    const check = this.bookmarks.previewImport(text)
    if (!check.ok) return this.show(rejectionText(this.t, check.reason))
    this.show('')
    this.dialog = openImportDialog(this.bookmarks, this.t, check.preview, (result) => this.show(importResultText(this.t, result)))
  }

  private saveAside(): void {
    const items = this.bookmarks.getState().setAside
    saveTextFile(`${this.bookmarks.app}-beiseitegelegt.json`, `${JSON.stringify(items, null, 2)}\n`)
  }

  private remove(entry: BookmarkEntry): void {
    this.bookmarks.remove(entry.id)
    this.live.say(this.t('removed', { title: entry.title }))
    this.notices.focusUndo()
  }

  private undo(): void {
    const entry = this.bookmarks.undoRemove()
    if (!entry) return
    this.live.say(this.t('restored', { title: entry.title }))
    this.arrange()
    const row = this.rows.get(entry.id)
    if (row) row.focus()
    else this.toolbar.focus()
  }

  private dismiss(): void {
    this.bookmarks.dismissRemoved()
    this.toolbar.focus()
  }

  private requery(): void {
    this.limit = PAGE
    this.arrange()
  }

  private showMore(): void {
    const next = this.order[this.limit]
    this.limit += PAGE
    this.arrange()
    if (next !== undefined) this.rows.get(next)?.focus()
  }

  private scheduleArrange(): void {
    clearTimeout(this.timer)
    this.timer = setTimeout(() => {
      if (!this.editing()) this.arrange()
    }, REORDER_DELAY_MS)
  }

  /** Solange in einer Zeile gearbeitet wird, springt nichts: weder Reihenfolge noch Filter greifen neu. */
  private editing(): boolean {
    return this.list.contains(document.activeElement)
  }

  render(): void {
    const state = this.bookmarks.getState()
    this.toolbar.update(state)
    this.notices.update(state)
    this.saveLine.update(state)
    this.announceSave(state)
    if (this.editing()) this.updateRows(this.order.filter((id) => this.bookmarks.get(id)))
    else this.arrange()
  }

  private announceSave(state: BookmarksState): void {
    const { state: save } = state.save
    if (save === this.lastSave) return
    this.lastSave = save
    if (save === 'saved' || save === 'failed' || save === 'conflict') this.live.say(saveText(this.t, state.save))
  }

  private arrange(): void {
    this.updateRows(selectEntries(this.bookmarks.getState().entries, this.toolbar.query(), this.rowContext.now()).map(({ id }) => id))
  }

  private updateRows(order: string[]): void {
    this.order = order
    const visible = order.slice(0, this.limit)
    const keep = new Set(visible)
    for (const [id, row] of this.rows) {
      if (keep.has(id)) continue
      row.node.remove()
      this.rows.delete(id)
    }
    visible.forEach((id, index) => this.place(id, index))
    this.updateSummary()
  }

  private place(id: string, index: number): void {
    const entry = this.bookmarks.get(id)
    if (!entry) return
    let row = this.rows.get(id)
    if (row) row.update(entry)
    else {
      row = createRow(this.rowContext, entry)
      this.rows.set(id, row)
    }
    const present = this.list.children[index]
    if (present !== row.node) this.list.insertBefore(row.node, present ?? null)
  }

  private updateSummary(): void {
    const { ready, entries } = this.bookmarks.getState()
    const { t, order } = this
    setText(this.count, ready ? t('count', { shown: order.length, total: entries.length }) : t('loading'))
    this.empty.hidden = !ready || order.length > 0
    setText(this.empty, entries.length === 0 ? t('empty') : t('noMatch'))
    this.reset.hidden = this.empty.hidden || entries.length === 0
    this.list.hidden = order.length === 0
    const rest = order.length - this.limit
    this.more.hidden = rest <= 0
    if (rest > 0) setText(this.more, t('more', { count: Math.min(rest, PAGE) }))
  }

  destroy(): void {
    clearTimeout(this.timer)
    this.dialog?.close()
    this.root.remove()
  }
}

/** Hängt die Merkliste in `host` ein. */
export function mountBookmarkList(host: HTMLElement, options: BookmarkListOptions): Mounted {
  const view = new ListView(host, options)
  const unsubscribe = options.bookmarks.subscribe(() => view.render())
  const stop = options.bookmarks.start()
  return {
    destroy() {
      unsubscribe()
      view.destroy()
      stop()
    },
  }
}
