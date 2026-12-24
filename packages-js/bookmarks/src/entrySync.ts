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
  /** Höchste bestätigte Fassung je Kennung, auch nach dem Löschen. */
  versions: Map<string, number>
  /** Lädt den Bestand neu, weil eine Meldung nicht zur bekannten Fassung passt. */
  reload(): void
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
  /** Nummer der letzten Änderung, die ein schon laufender Ladevorgang noch nicht kennt. */
  private touched = 0
  private timer: ReturnType<typeof setTimeout> | undefined
  private running: Promise<void> | null = null
  /** Während des Schreibens kam eine Meldung; danach wird neu geladen. */
  private stale = false
  /** Laufendes Überschreiben (Import), das nicht mit fremden Änderungen vermischt werden darf. */
  private strict: { entry: BookmarkEntry; outcome: StoreFailure | 'changed' | null } | null = null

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
    if (!this.dirty) this.failure = null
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

  /**
   * Schreibt genau diesen Eintrag oder gar nichts. Bei einem Hindernis gilt wieder der gespeicherte
   * Stand; zurück kommt der Grund, `null` = geschrieben.
   */
  async overwrite(entry: BookmarkEntry): Promise<StoreFailure | 'changed' | null> {
    const strict: NonNullable<typeof this.strict> = { entry, outcome: null }
    this.strict = strict
    this.edit(entry)
    await this.settled()
    this.strict = null
    return strict.outcome
  }

  private confirm(entry: BookmarkEntry | null): void {
    this.base = entry
    if (entry) this.host.versions.set(this.id, Math.max(entry.version, this.host.versions.get(this.id) ?? 0))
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
      this.confirm(result.entry)
      if (this.local === sent) this.local = result.entry
    } else this.refused(sent, result)
    if (this.stale) this.host.reload()
    this.stale = false
    // Während des Schreibens weiter getippt: Die Tipppause (`timer`) oder dieser Aufruf schreibt den Rest.
    if (result.ok && this.timer === undefined) this.flush()
    else this.host.changed(this)
  }

  private refused(sent: BookmarkEntry | null, result: Exclude<WriteResult, { ok: true }>): void {
    const importing = this.strict !== null && this.strict.entry === sent
    if (this.strict && importing) this.strict.outcome = result.code === 'conflict' ? 'changed' : result.code
    // Wurde während des Imports weitergetippt, gilt für das Getippte der gewöhnliche Weg.
    if (importing && this.local === sent) this.accept(result.code === 'conflict' ? result.current : this.base)
    else if (result.code === 'conflict') this.receive(result.current)
    else this.failure = this.dirty ? result.code : null
  }

  /**
   * Meldung eines anderen Fensters. Sie kann verspätet sein: Übernommen wird nur eine Fassung, die
   * neuer ist als alles Bekannte. In allen anderen Fällen entscheidet der Speicher selbst.
   */
  notice(entry: BookmarkEntry | null): void {
    if (this.running) this.stale = true
    else if (this.conflict === undefined && this.isKnown(entry)) return
    else if (this.conflict === undefined && entry && entry.version > (this.host.versions.get(this.id) ?? 0)) {
      this.touched = this.host.tick()
      this.receive(entry)
    } else this.host.reload()
  }

  /**
   * Stand aus einem Ladevorgang, der bei Nummer `since` begann. Hat sich der Eintrag seither
   * geändert, ist das Ergebnis für ihn veraltet und wird übergangen.
   */
  receiveLoaded(entry: BookmarkEntry | null, since: number): void {
    if (!this.running && this.touched < since) this.receive(entry)
  }

  /** Der Eintrag ist vorhanden, aber nicht lesbar: nicht mit „gelöscht“ verwechseln. */
  receiveUnreadable(code: 'newer' | 'corrupt', since: number): void {
    if (this.running || this.touched >= since || this.conflict !== undefined) return
    if (code === 'newer') this.failure = this.dirty ? code : null
    else {
      // Beschädigtes liegt beiseite; was hier noch angezeigt wird, ist die letzte gute Fassung.
      this.base = null
      this.flush()
    }
    this.host.changed(this)
  }

  /** Verbindlicher Stand aus dem Speicher (Laden, abgelehntes Schreiben, neuere Fassung). */
  private receive(entry: BookmarkEntry | null): void {
    if (this.conflict !== undefined) this.conflict = entry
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
    this.confirm(entry)
    this.local = merged
    if (this.timer === undefined) this.write(merged)
  }

  private accept(entry: BookmarkEntry | null): void {
    clearTimeout(this.timer)
    this.timer = undefined
    this.failure = null
    this.confirm(entry)
    this.local = entry
  }

  /** Entscheidung im Konflikt; die eigene Fassung baut danach auf der fremden auf. */
  resolve(choice: 'mine' | 'theirs'): void {
    if (this.conflict === undefined) return
    const theirs = this.conflict
    this.conflict = undefined
    if (choice === 'theirs') this.accept(theirs)
    else this.confirm(theirs)
    this.flush()
  }
}
