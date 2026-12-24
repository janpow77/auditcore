// Merkliste: hält den angezeigten Stand, speichert Änderungen je Eintrag und meldet, was
// nicht gespeichert werden konnte. Oberfläche und React lesen nur `getState()`.
import { toIsoDate } from '@auditcore/common'
import { assertAppId } from './browserStore'
import { checkedStore } from './checkedStore'
import { EntrySync, type EntrySaveState } from './entrySync'
import { previewLegacy, type LegacyConverter, type LegacyOptions } from './legacy'
import { LIMITS, parseEntry, sameContent, type BookmarkEntry, type BookmarkTarget } from './model'
import { bindPage } from './page'
import { checkStatuses, DEFAULT_STATUSES, type BookmarkStatus } from './statuses'
import type { BookmarkStore, LoadResult, SetAsideItem, StoreIssue } from './store'
import { cleanTarget, refreshEntry, type AddResult, type BookmarkRefresh } from './target'
import { exportJson, previewImport, type ImportCheck, type ImportPreview } from './transfer'
import type { Bookmarks, BookmarksOptions, BookmarksState, EntryStatus, ImportMode, ImportResult, SaveSummary } from './types'

const SEVERITY: readonly EntrySaveState[] = ['conflict', 'failed', 'saving', 'pending']

class BookmarkList implements Bookmarks {
  readonly app: string
  readonly statuses: readonly BookmarkStatus[]
  private readonly store: BookmarkStore
  private readonly noteDelay: number
  private readonly now: () => Date
  private readonly items = new Map<string, EntrySync>()
  private readonly listeners = new Set<() => void>()
  private snapshot: BookmarksState | null = null
  private ready = false
  private written = false
  private issues: readonly StoreIssue[] = []
  private setAside: readonly SetAsideItem[] = []
  private removed: readonly BookmarkEntry[] = []
  private refusedRemoval: BookmarkEntry | null = null
  private users = 0
  private stopPage: () => void = () => undefined
  private quiet = false
  private clock = 0
  private lastLoad = 0
  private reloadQueued = false
  private readonly versions = new Map<string, number>()

  constructor(options: BookmarksOptions) {
    this.app = assertAppId(options.app)
    this.statuses = checkStatuses(options.statuses ?? DEFAULT_STATUSES)
    this.store = checkedStore(options.store)
    this.noteDelay = options.noteDelayMs ?? 600
    this.now = options.now ?? ((): Date => new Date())
  }

  getState(): BookmarksState {
    this.snapshot ??= {
      ready: this.ready,
      entries: [...this.items.values()].flatMap((item) => (item.local ? [item.local] : [])),
      save: this.summary(),
      issues: this.issues,
      setAside: this.setAside,
      removed: this.removed,
      refusedRemoval: this.refusedRemoval,
    }
    return this.snapshot
  }

  private summary(): SaveSummary {
    const items = [...this.items.values()]
    const states = new Set(items.map((item) => item.state))
    const state = SEVERITY.find((candidate) => states.has(candidate))
    if (!state) return { state: this.written ? 'saved' : 'idle', code: null }
    return { state, code: state === 'failed' ? (items.find((item) => item.state === 'failed')?.failure ?? null) : null }
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  private emit(): void {
    this.snapshot = null
    if (!this.quiet) for (const listener of [...this.listeners]) listener()
  }

  start(): () => void {
    this.users += 1
    if (this.users === 1) this.connect()
    let active = true
    return () => {
      if (!active) return
      active = false
      this.users -= 1
      if (this.users > 0) return
      void this.flush()
      this.stopPage()
    }
  }

  private connect(): void {
    const unobserve = this.store.observe((change) => {
      if (change.type === 'reload') void this.refresh()
      else this.item(change.id).notice(change.entry)
    })
    const unbind = bindPage({
      leave: () => void this.flush(),
      resume: () => void this.refresh(),
      unsaved: () => this.unsaved(),
    })
    this.stopPage = () => {
      unobserve()
      unbind()
    }
    void this.refresh()
  }

  /** Ginge beim Verlassen der Seite etwas verloren? */
  private unsaved(): boolean {
    const risky: EntrySaveState[] = this.store.writesImmediately ? ['conflict', 'failed'] : ['conflict', 'failed', 'saving', 'pending']
    return [...this.items.values()].some((item) => risky.includes(item.state))
  }

  private item(id: string): EntrySync {
    let item = this.items.get(id)
    if (!item) {
      item = new EntrySync(id, {
        store: this.store,
        tick: () => (this.clock += 1),
        versions: this.versions,
        reload: () => this.queueReload(),
        changed: (sync) => {
          if (sync.empty && this.items.get(id) === sync) this.items.delete(id)
          this.emit()
        },
        removalRefused: (entry) => {
          this.refusedRemoval = entry
          this.removed = this.removed.filter((other) => other.id !== entry.id)
        },
      })
      this.items.set(id, item)
    }
    return item
  }

  /** Fasst mehrere Anlässe zu einem Ladevorgang zusammen. */
  private queueReload(): void {
    if (this.reloadQueued) return
    this.reloadQueued = true
    queueMicrotask(() => {
      this.reloadQueued = false
      void this.refresh()
    })
  }

  async refresh(): Promise<void> {
    const since = (this.clock += 1)
    const result = await this.store.load().catch(() => null)
    // Ein später begonnener Ladevorgang war schneller; dieses Ergebnis ist überholt.
    if (since < this.lastLoad) return
    this.lastLoad = since
    this.issues = result?.issues ?? [{ code: 'unavailable', count: 0 }]
    this.setAside = result?.setAside ?? this.setAside
    this.ready = true
    // Nicht lesbarer Speicher heißt nicht „alles gelöscht“: Die Anzeige bleibt stehen.
    const readable = result !== null && !result.issues.some((issue) => issue.code === 'blocked' || issue.code === 'unavailable')
    if (readable) this.batch(() => this.receiveAll(result, since))
    this.emit()
  }

  private receiveAll({ entries, unreadable = [] }: LoadResult, since: number): void {
    const loaded = new Set([...entries, ...unreadable].map(({ id }) => id))
    for (const { id, code } of unreadable) this.items.get(id)?.receiveUnreadable(code, since)
    for (const entry of entries) this.item(entry.id).receiveLoaded(entry, since)
    for (const item of [...this.items.values()]) if (!loaded.has(item.id)) item.receiveLoaded(null, since)
  }

  private batch(action: () => void): void {
    const before = this.quiet
    this.quiet = true
    try {
      action()
    } finally {
      this.quiet = before
    }
  }

  get(id: string): BookmarkEntry | undefined {
    return this.items.get(id)?.local ?? undefined
  }

  status(id: string): EntryStatus {
    const item = this.items.get(id)
    return { state: item?.state ?? 'saved', code: item?.failure ?? null, theirs: item?.conflict ?? null, stored: Boolean(item?.base) }
  }

  private write(id: string, entry: BookmarkEntry | null, delay = 0): void {
    this.written = true
    this.item(id).edit(entry, delay)
  }

  private stamp(): string {
    return this.now().toISOString()
  }

  add(target: BookmarkTarget): AddResult {
    const present = this.get(target.id) ?? this.undoRemove(target.id)
    if (present) return { ok: true, entry: present, omitted: [] }
    const { values, invalid } = cleanTarget(target)
    const missing = (['id', 'title', 'url'] as const).find((field) => values[field] === undefined)
    if (missing) return { ok: false, field: missing }
    const parsed = parseEntry({ ...values, version: this.versions.get(target.id) ?? 0 }, { status: this.statuses[0]?.id ?? '', now: this.stamp() })
    if (!parsed.ok) throw new Error(`Unerwartet ungültige Angabe: ${parsed.field}`)
    this.write(parsed.entry.id, parsed.entry)
    return { ok: true, entry: parsed.entry, omitted: invalid }
  }

  private edit(id: string, patch: Partial<BookmarkEntry>, delay = 0): void {
    const entry = this.get(id)
    if (entry) this.write(id, { ...entry, ...patch }, delay)
  }

  setStatus(id: string, status: string): void {
    if (!status.trim() || status.length > LIMITS.status) throw new Error('Ungültiger Stand')
    if (this.get(id)?.status !== status) this.edit(id, { status, updatedAt: this.stamp() })
  }

  setNote(id: string, note: string): void {
    if (note.length > LIMITS.note) throw new Error(`Notiz länger als ${LIMITS.note} Zeichen`)
    if (this.get(id)?.note !== note) this.edit(id, { note, updatedAt: this.stamp() }, this.noteDelay)
  }

  refreshTarget(target: BookmarkRefresh, options: { removeDeadline?: boolean } = {}): boolean {
    const entry = this.get(target.id)
    if (!entry) return false
    const clean = cleanTarget(target)
    const fresh = refreshEntry(entry, clean, options.removeDeadline ?? false)
    if (!sameContent(fresh, entry)) this.write(entry.id, fresh)
    return clean.invalid.length === 0
  }

  markUnavailable(id: string, since?: string): void {
    const entry = this.get(id)
    if (!entry) return
    const day = since ?? entry.unavailableSince ?? toIsoDate(this.now())
    const parsed = parseEntry({ ...entry, unavailableSince: day })
    if (!parsed.ok) throw new Error('since: Tag als JJJJ-MM-TT angeben')
    if (day !== entry.unavailableSince) this.write(id, parsed.entry)
  }

  markAvailable(id: string): void {
    const entry = this.get(id)
    if (entry?.unavailableSince === undefined) return
    const { unavailableSince: _since, ...rest } = entry
    this.write(id, rest)
  }

  remove(id: string): void {
    const entry = this.get(id)
    if (!entry) return
    this.removed = [...this.removed.filter((other) => other.id !== id), entry]
    const item = this.item(id)
    // Löschen entscheidet auch einen offenen Konflikt.
    if (item.conflict !== undefined) {
      item.base = item.conflict
      item.conflict = undefined
    }
    this.write(id, null)
  }

  undoRemove(id?: string): BookmarkEntry | null {
    const entry = id === undefined ? this.removed.at(-1) : this.removed.find((other) => other.id === id)
    if (!entry) return null
    this.removed = this.removed.filter((other) => other !== entry)
    // Inzwischen anderswo neu angelegt: beide Fassungen zur Auswahl stellen.
    const present = this.get(entry.id)
    if (present && !sameContent(present, entry)) {
      const item = this.item(entry.id)
      item.local = entry
      item.conflict = present
      this.emit()
    } else if (!present) this.write(entry.id, entry)
    return entry
  }

  dismissRemoved(): void {
    this.removed = []
    this.refusedRemoval = null
    this.emit()
  }

  async dismissSetAside(): Promise<void> {
    const keys = this.setAside.map(({ key }) => key)
    this.setAside = this.setAside.map((item) => ({ ...item, dismissed: true }))
    this.emit()
    await this.store.dismissSetAside?.(keys)
  }

  resolveConflict(id: string, choice: 'mine' | 'theirs'): void {
    this.items.get(id)?.resolve(choice)
  }

  async flush(): Promise<boolean> {
    const items = [...this.items.values()]
    this.batch(() => items.forEach((item) => item.flush()))
    this.emit()
    await Promise.all(items.map((item) => item.settled()))
    return items.every((item) => item.state === 'saved')
  }

  exportJson(): string {
    return exportJson(this.app, this.getState().entries, this.now())
  }

  previewImport(text: string): ImportCheck {
    return previewImport(text, this.app, this.getState().entries)
  }

  previewLegacy<T>(items: readonly T[], convert: LegacyConverter<T>, options?: LegacyOptions): ImportPreview {
    return previewLegacy(items, convert, this.getState().entries, { status: this.statuses[0]?.id ?? '', now: this.stamp() }, options)
  }

  async applyImport(preview: ImportPreview, mode: ImportMode): Promise<ImportResult> {
    if (mode === 'replace' && !preview.canReplace) throw new Error('Ersetzen ist nur mit einer vollständig lesbaren Datei möglich')
    const result: ImportResult = { added: 0, replaced: 0, failed: 0, code: null }
    const replacements = mode === 'replace' ? preview.differing : []
    this.quiet = true
    try {
      for (const entry of preview.added) await this.importOne(entry, undefined, result)
      for (const { current, incoming } of replacements) await this.importOne(incoming, current, result)
    } finally {
      this.quiet = false
      this.emit()
    }
    return result
  }

  private async importOne(entry: BookmarkEntry, expected: BookmarkEntry | undefined, result: ImportResult): Promise<void> {
    const blocked = result.code !== null && result.code !== 'changed'
    const obstacle = blocked ? result.code : await this.writeImported(entry, expected)
    if (obstacle === null) result[expected ? 'replaced' : 'added'] += 1
    else {
      result.failed += 1
      result.code = obstacle
    }
  }

  /** Schreibt nur, solange der Bestand der Vorschau entspricht; `null` = geschrieben. */
  private async writeImported(entry: BookmarkEntry, expected: BookmarkEntry | undefined): Promise<ImportResult['code']> {
    const present = this.get(entry.id)
    const unchanged = expected ? present !== undefined && sameContent(present, expected) : present === undefined
    if (!unchanged || this.status(entry.id).state !== 'saved') return 'changed'
    this.written = true
    const version = Math.max(present?.version ?? 0, this.versions.get(entry.id) ?? 0)
    return this.item(entry.id).overwrite({ ...entry, version })
  }
}

/** Legt eine Merkliste an. Gelesen wird erst mit `start()`; die Oberfläche ruft das selbst auf. */
export function createBookmarks(options: BookmarksOptions): Bookmarks {
  return new BookmarkList(options)
}
