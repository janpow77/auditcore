// Abgleich eines einzelnen Eintrags mit dem Speicher: was gespeichert ist (`base`), was
// angezeigt wird (`local`) und was dazwischen noch aussteht. Schreibzugriffe laufen je Eintrag nacheinander.
import { rebaseEntry, sameContent, sameInput, type BookmarkEntry } from './model'
import type { BookmarkStore, StoreFailure, WriteResult } from './store'

/** Speicherstand eines Eintrags. */
export type EntrySaveState = 'saved' | 'pending' | 'saving' | 'failed' | 'conflict'

/** Rückmeldungen an die Merkliste. */
export interface SyncHost {
  store: BookmarkStore
  /** Fortlaufende Nummer; ordnet Schreibzugriffe und Ladevorgänge zeitlich. */
  tick(): number
  changed(sync: EntrySync): void
  /** Löschen unterblieb, weil der Eintrag inzwischen anderswo geändert wurde. */
  removalRefused(entry: BookmarkEntry): void
}

/**
 * Gleiche oder ältere Fassung mit anderem Inhalt: Ein anderes Fenster hat fast gleichzeitig
 * geschrieben und den eigenen, schon bestätigten Stand überschrieben.
 */
function isOverwritten(entry: BookmarkEntry | null, base: BookmarkEntry | null): boolean {
  return entry !== null && base !== null && entry.version <= base.version && !sameContent(entry, base)
}

/** Stand und Notiz nur auf einer Seite oder auf beiden gleich geändert? */
function inputsAgree(base: BookmarkEntry, mine: BookmarkEntry, theirs: BookmarkEntry): boolean {
  return sameInput(theirs, base) || sameInput(mine, base) || sameInput(mine, theirs)
}

export class EntrySync {
  base: BookmarkEntry | null = null
  local: BookmarkEntry | null = null
  /** Fassung aus dem Speicher, die der eigenen widerspricht; `null` = dort gelöscht. */
  conflict: BookmarkEntry | null | undefined = undefined
  failure: StoreFailure | null = null
  /** Nummer des letzten eigenen Schreibzugriffs (Beginn oder Ende). */
  private touched = 0
  private timer: ReturnType<typeof setTimeout> | undefined
  private running: Promise<void> | null = null
  private deferred: { entry: BookmarkEntry | null } | null = null

  constructor(
    readonly id: string,
    private readonly host: SyncHost,
  ) {}

  get dirty(): boolean {
    if (this.local === null || this.base === null) return this.local !== this.base
    return !sameContent(this.local, this.base)
  }

  /** Weder gespeichert noch angezeigt: kann aus der Liste fallen. */
  get empty(): boolean {
    return this.local === null && this.base === null && !this.running && this.conflict === undefined
  }

  get state(): EntrySaveState {
    if (this.conflict !== undefined) return 'conflict'
    if (this.running) return 'saving'
    if (this.failure) return 'failed'
    return this.dirty ? 'pending' : 'saved'
  }

  /** Neuer örtlicher Stand; gespeichert wird sofort (`delay` 0) oder nach einer Tipppause. */
  edit(local: BookmarkEntry | null, delay = 0): void {
    this.local = local
    clearTimeout(this.timer)
    this.timer = delay > 0 ? setTimeout(() => this.flush(), delay) : undefined
    if (delay > 0) this.host.changed(this)
    else this.flush()
  }

  /** Schreibt Ausstehendes sofort. */
  flush(): void {
    clearTimeout(this.timer)
    this.timer = undefined
    if (!this.running && this.conflict === undefined && this.dirty) this.write(this.local)
    this.host.changed(this)
  }

  /** Wartet auf laufende Schreibzugriffe. */
  async settled(): Promise<void> {
    while (this.running) await this.running
  }

  /** Verwirft Ausstehendes und kehrt zum gespeicherten Stand zurück. */
  revert(): void {
    clearTimeout(this.timer)
    this.local = this.base
    this.failure = null
    this.conflict = undefined
    this.host.changed(this)
  }

  /**
   * Stand aus einem Ladevorgang, der bei Nummer `since` begann. Wurde seither geschrieben,
   * ist er für diesen Eintrag veraltet und wird übergangen.
   */
  receiveLoaded(entry: BookmarkEntry | null, since: number): void {
    if (!this.running && this.touched < since) this.receive(entry)
  }

  private write(sent: BookmarkEntry | null): void {
    this.failure = null
    this.touched = this.host.tick()
    const { store } = this.host
    const attempt = async (): Promise<WriteResult> =>
      sent ? store.save(sent, this.base?.version ?? null) : store.remove(this.id, this.base?.version ?? 0)
    this.running = attempt()
      .catch((): WriteResult => ({ ok: false, code: 'unavailable' }))
      .then((result) => this.settle(sent, result))
  }

  private settle(sent: BookmarkEntry | null, result: WriteResult): void {
    this.running = null
    this.touched = this.host.tick()
    if (result.ok) {
      this.base = result.entry
      if (this.local === sent) this.local = result.entry
    } else if (result.code === 'conflict') this.receive(result.current)
    else this.failure = result.code
    const { deferred } = this
    this.deferred = null
    if (deferred) this.receive(deferred.entry)
    // Während des Schreibens weiter getippt: Die Tipppause (`timer`) oder dieser Aufruf schreibt den Rest.
    if (result.ok && this.timer === undefined) this.flush()
    else this.host.changed(this)
  }

  /** Stand aus dem Speicher (anderes Fenster, Neuladen, abgelehntes Schreiben). */
  receive(entry: BookmarkEntry | null): void {
    if (this.running) this.deferred = { entry }
    else if (this.conflict !== undefined) this.conflict = entry
    else if (!this.isKnown(entry)) this.merge(entry)
    this.host.changed(this)
  }

  private isKnown(entry: BookmarkEntry | null): boolean {
    if (entry === null || this.base === null) return entry === this.base
    return entry.version === this.base.version && sameContent(entry, this.base)
  }

  private merge(entry: BookmarkEntry | null): void {
    const { base, local } = this
    const overwritten = isOverwritten(entry, base)
    if (!this.dirty && !overwritten) this.accept(entry)
    else if (local === null) {
      this.accept(entry)
      if (entry) this.host.removalRefused(entry)
    } else if (entry && base && !overwritten && inputsAgree(base, local, entry)) this.rebase(entry, rebaseEntry(base, local, entry))
    else if (entry && sameInput(entry, local)) this.accept(entry)
    else this.conflict = entry
  }

  /** Stand und Notiz widersprechen sich nicht: Eigenes und Fremdes gelten nebeneinander. */
  private rebase(entry: BookmarkEntry, merged: BookmarkEntry): void {
    if (sameContent(entry, merged)) return this.accept(entry)
    this.base = entry
    this.local = merged
    if (this.timer === undefined) this.write(merged)
  }

  private accept(entry: BookmarkEntry | null): void {
    clearTimeout(this.timer)
    this.timer = undefined
    this.failure = null
    this.base = entry
    this.local = entry
  }

  /** Entscheidung im Konflikt; die eigene Fassung baut danach auf der fremden auf. */
  resolve(choice: 'mine' | 'theirs'): void {
    if (this.conflict === undefined) return
    const theirs = this.conflict
    this.conflict = undefined
    if (choice === 'theirs') this.accept(theirs)
    else this.base = theirs
    this.flush()
  }
}
