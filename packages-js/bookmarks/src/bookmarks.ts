// Merkliste: hält den angezeigten Stand, speichert Änderungen je Eintrag und meldet, was
// nicht gespeichert werden konnte. Oberfläche und React lesen nur `getState()`.
import { toIsoDate } from '@auditcore/common'
import { assertAppId } from './browserStore'
import { EntrySync, type EntrySaveState } from './entrySync'
import { clipTarget, LIMITS, parseEntry, refreshEntry, sameContent, type BookmarkEntry, type BookmarkRefresh, type BookmarkTarget } from './model'
import { bindPage } from './page'
import { checkStatuses, DEFAULT_STATUSES, type BookmarkStatus } from './statuses'
import type { BookmarkStore, SetAsideItem, StoreFailure, StoreIssue } from './store'
import { exportJson, previewImport, previewLegacy, type ImportCheck, type ImportPreview, type LegacyConverter } from './transfer'

/** Einstellungen der Merkliste. */
export interface BookmarksOptions {
  /** Kennung der Anwendung; steht in der Exportdatei und wird beim Import verglichen. */
  app: string
  store: BookmarkStore
  /** Stände der Anwendung; der erste gilt für neue Einträge. */
  statuses?: readonly BookmarkStatus[]
  /** Tipppause bis zum Speichern der Notiz in ms (Standard 600). */
  noteDelayMs?: number
  /** Uhr für Tests. */
  now?: () => Date
}

/** Gesamter Speicherstand; `code` nennt den Grund bei `failed`. */
export interface SaveSummary {
  state: 'idle' | EntrySaveState
  code: StoreFailure | null
}

/** Unveränderlicher Stand der Merkliste; gleiche Referenz bis zur nächsten Änderung. */
export interface BookmarksState {
  /** `false`, bis der Speicher einmal gelesen wurde. */
  ready: boolean
  entries: readonly BookmarkEntry[]
  save: SaveSummary
  /** Hinweise des letzten Ladens. */
  issues: readonly StoreIssue[]
  setAside: readonly SetAsideItem[]
  /** Gelöschte Einträge, die sich wiederherstellen lassen; der letzte steht am Ende. */
  removed: readonly BookmarkEntry[]
  /** Eintrag, der nicht gelöscht wurde, weil er anderswo geändert worden ist. */
  refusedRemoval: BookmarkEntry | null
}

/** Speicherstand und mögliche fremde Fassung eines Eintrags. */
export interface EntryStatus {
  state: EntrySaveState
  code: StoreFailure | null
  /** Nur bei `conflict`: gespeicherte Fassung, `null` = dort gelöscht. */
  theirs: BookmarkEntry | null
}

/** `new` übernimmt nur neue Einträge, `replace` ersetzt zusätzlich abweichende. */
export type ImportMode = 'new' | 'replace'

/** Ergebnis der Übernahme; `failed` wurde nicht übernommen und ist unverändert. */
export interface ImportResult {
  added: number
  replaced: number
  failed: number
  code: StoreFailure | 'changed' | null
}

/** Merkliste einer Seite; je Seite genügt eine. */
export interface Bookmarks {
  readonly app: string
  readonly statuses: readonly BookmarkStatus[]
  getState(): BookmarksState
  subscribe(listener: () => void): () => void
  /** Lädt und beobachtet den Speicher; Rückgabe beendet das. Mehrfach aufrufbar. */
  start(): () => void
  get(id: string): BookmarkEntry | undefined
  status(id: string): EntryStatus
  /** Merkt einen Gegenstand; ein eben gelöschter Eintrag kommt mit seiner Notiz zurück. */
  add(target: BookmarkTarget): BookmarkEntry
  setStatus(id: string, status: string): void
  /** Übernimmt die Notiz sofort in die Anzeige und speichert sie nach einer Tipppause. */
  setNote(id: string, note: string): void
  /**
   * Frischt Titel, Adresse, Quelle, Frist und Eckdaten eines gemerkten Eintrags auf. Fehlendes und
   * Leeres ersetzt nie Vorhandenes; nur `removeDeadline` löscht eine Frist, zu der keine neue vorliegt.
   * `false`: nicht gemerkt oder Angaben ungültig, dann bleibt alles unverändert.
   */
  refreshTarget(target: BookmarkRefresh, options?: { removeDeadline?: boolean }): boolean
  /**
   * Kennzeichnet die Quelle als nicht mehr verfügbar, seit `since` (`JJJJ-MM-TT`) oder heute. Ohne
   * `since` bleibt ein schon vermerkter Tag stehen. Der Eintrag wird dadurch nie gelöscht.
   */
  markUnavailable(id: string, since?: string): void
  /** Hebt die Kennzeichnung wieder auf. */
  markAvailable(id: string): void
  remove(id: string): void
  /** Stellt den zuletzt gelöschten Eintrag oder den mit dieser Kennung wieder her. */
  undoRemove(id?: string): BookmarkEntry | null
  /** Verzichtet auf das Wiederherstellen und schließt den Hinweis. */
  dismissRemoved(): void
  resolveConflict(id: string, choice: 'mine' | 'theirs'): void
  /** Schreibt Ausstehendes und Fehlgeschlagenes sofort; `true`, wenn danach alles gespeichert ist. */
  flush(): Promise<boolean>
  /** Gleicht mit dem Speicher ab. */
  refresh(): Promise<void>
  exportJson(): string
  previewImport(text: string): ImportCheck
  previewLegacy<T>(items: readonly T[], convert: LegacyConverter<T>): ImportPreview
  applyImport(preview: ImportPreview, mode: ImportMode): Promise<ImportResult>
}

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

  constructor(options: BookmarksOptions) {
    this.app = assertAppId(options.app)
    this.statuses = checkStatuses(options.statuses ?? DEFAULT_STATUSES)
    this.store = options.store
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
      else this.item(change.id).receive(change.entry)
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

  async refresh(): Promise<void> {
    const since = (this.clock += 1)
    const result = await this.store.load().catch(() => null)
    this.issues = result?.issues ?? [{ code: 'unavailable', count: 0 }]
    this.setAside = result?.setAside ?? this.setAside
    this.ready = true
    // Nicht lesbarer Speicher heißt nicht „alles gelöscht“: Die Anzeige bleibt stehen.
    const readable = result !== null && !result.issues.some((issue) => issue.code === 'blocked' || issue.code === 'unavailable')
    if (readable) this.batch(() => this.receiveAll(result.entries, since))
    this.emit()
  }

  private receiveAll(entries: readonly BookmarkEntry[], since: number): void {
    const loaded = new Set(entries.map((entry) => entry.id))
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
    return { state: item?.state ?? 'saved', code: item?.failure ?? null, theirs: item?.conflict ?? null }
  }

  private write(id: string, entry: BookmarkEntry | null, delay = 0): void {
    this.written = true
    this.item(id).edit(entry, delay)
  }

  private stamp(): string {
    return this.now().toISOString()
  }

  add(target: BookmarkTarget): BookmarkEntry {
    const present = this.get(target.id) ?? this.undoRemove(target.id)
    if (present) return present
    const parsed = parseEntry(clipTarget(target), { status: this.statuses[0]?.id ?? '', now: this.stamp() })
    if (!parsed.ok) throw new Error(`Eintrag kann nicht gemerkt werden: ${parsed.field} fehlt oder ist ungültig`)
    this.write(target.id, { ...parsed.entry, version: 0 })
    return parsed.entry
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
    const parsed = refreshEntry(entry, target, options.removeDeadline ?? false)
    if (parsed.ok && !sameContent(parsed.entry, entry)) this.write(entry.id, parsed.entry)
    return parsed.ok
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

  previewLegacy<T>(items: readonly T[], convert: LegacyConverter<T>): ImportPreview {
    return previewLegacy(items, convert, this.getState().entries, { status: this.statuses[0]?.id ?? '', now: this.stamp() })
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
    const present = this.get(entry.id)
    const unchanged = expected ? present !== undefined && sameContent(present, expected) : present === undefined
    const item = this.item(entry.id)
    if (unchanged && (result.code === null || result.code === 'changed')) {
      this.write(entry.id, { ...entry, version: present?.version ?? 0 })
      await item.settled()
      if (item.state === 'saved') {
        result[expected ? 'replaced' : 'added'] += 1
        return
      }
      result.code = item.failure ?? 'changed'
      item.revert()
    } else result.code ??= 'changed'
    result.failed += 1
  }
}

/** Legt eine Merkliste an. Gelesen wird erst mit `start()`; die Oberfläche ruft das selbst auf. */
export function createBookmarks(options: BookmarksOptions): Bookmarks {
  return new BookmarkList(options)
}
