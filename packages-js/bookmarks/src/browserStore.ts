// Browserspeicher (localStorage). Jeder Eintrag hat einen eigenen Schlüssel: Zwei Fenster,
// die verschiedene Einträge ändern, können einander dadurch nicht überschreiben, und ein
// beschädigter Eintrag betrifft nur sich selbst.
import { parseEntry, SCHEMA_VERSION, type BookmarkEntry } from './model'
import {
  nextVersion,
  versionConflict,
  type BookmarkStore,
  type LoadResult,
  type SetAsideItem,
  type StoreChange,
  type StoreFailure,
  type StoreIssue,
  type WriteResult,
} from './store'

/** Einstellungen des Browserspeichers. */
export interface BrowserStoreOptions {
  /** Kennung der Anwendung (Kleinbuchstaben, Ziffern, Bindestrich); trennt Listen derselben Adresse. */
  app: string
  /** Anderer Web Storage, z. B. für Tests; Standard ist `localStorage`. */
  storage?: () => Storage | null
  /** Fenster, dessen `storage`-Ereignis beobachtet wird; Standard ist `window`. */
  target?: () => EventTarget | null
}

type Stored = { state: 'missing' } | { state: 'ok'; entry: BookmarkEntry } | { state: 'newer' } | { state: 'corrupt'; raw: string }

/**
 * Oberhalb dieser Zahl ist ein Fassungszähler nicht durch Schreiben entstanden, sondern beschädigt.
 * Nahe `Number.MAX_SAFE_INTEGER` wäre die nächste Fassung ungültig und der Eintrag nicht mehr lesbar.
 */
const MAX_PLAUSIBLE_VERSION = 2 ** 50

const APP_PATTERN = /^[a-z0-9][a-z0-9-]{0,63}$/

/** Prüft die Kennung der Anwendung und wirft bei ungültigen Zeichen. */
export function assertAppId(app: string): string {
  if (!APP_PATTERN.test(app)) throw new Error('app: nur Kleinbuchstaben, Ziffern und Bindestrich, höchstens 64 Zeichen')
  return app
}

function decode(raw: string | null, id: string): Stored {
  if (raw === null) return { state: 'missing' }
  let record: { v?: unknown; entry?: unknown } | null
  try {
    record = JSON.parse(raw) as typeof record
  } catch {
    return { state: 'corrupt', raw }
  }
  if (typeof record?.v === 'number' && record.v > SCHEMA_VERSION) return { state: 'newer' }
  const parsed = record?.v === SCHEMA_VERSION ? parseEntry(record.entry) : null
  return parsed?.ok && parsed.entry.id === id ? { state: 'ok', entry: parsed.entry } : { state: 'corrupt', raw }
}

/** `QuotaExceededError` in allen Schreibweisen der Browser. */
function writeFailure(error: unknown): StoreFailure {
  const name = (error as { name?: string } | null)?.name ?? ''
  return /quota/i.test(name) ? 'full' : 'blocked'
}

class LocalRecords {
  readonly entryPrefix: string
  readonly asidePrefix: string
  private readonly floorKey: string
  private readonly dismissedKey: string

  constructor(
    app: string,
    private readonly source: () => Storage | null,
  ) {
    this.entryPrefix = `auditcore-bookmarks:${app}:entry:`
    this.asidePrefix = `auditcore-bookmarks:${app}:aside:`
    this.floorKey = `auditcore-bookmarks:${app}:highest-removed-version`
    this.dismissedKey = `auditcore-bookmarks:${app}:aside-dismissed`
  }

  /** Wirft, wenn der Browser den Speicher sperrt. */
  storage(): Storage {
    const storage = this.source()
    if (!storage) throw new Error('kein Web Storage')
    return storage
  }

  keys(prefix: string): string[] {
    const storage = this.storage()
    const keys = Array.from({ length: storage.length }, (_, index) => storage.key(index))
    return keys.filter((key): key is string => key !== null && key.startsWith(prefix))
  }

  read(id: string): Stored {
    return decode(this.storage().getItem(this.entryPrefix + id), id)
  }

  write(entry: BookmarkEntry): void {
    this.storage().setItem(this.entryPrefix + entry.id, JSON.stringify({ v: SCHEMA_VERSION, entry }))
  }

  /**
   * Höchste Fassung gelöschter Einträge; neue Einträge beginnen darüber. Ein unplausibler Zähler
   * gilt wie 0; dann zählt die höchste Fassung der vorhandenen Einträge.
   */
  floor(): number {
    const value = Number(this.storage().getItem(this.floorKey) ?? 0)
    return Number.isSafeInteger(value) && value >= 0 && value <= MAX_PLAUSIBLE_VERSION ? value : this.highestStored()
  }

  private highestStored(): number {
    const stored = this.keys(this.entryPrefix).map((key) => this.read(key.slice(this.entryPrefix.length)))
    const versions = stored.map((item) => (item.state === 'ok' ? item.entry.version : 0))
    return versions.reduce((highest, version) => (version <= MAX_PLAUSIBLE_VERSION ? Math.max(highest, version) : highest), 0)
  }

  delete(entry: BookmarkEntry): void {
    const floor = entry.version <= MAX_PLAUSIBLE_VERSION ? Math.max(this.floor(), entry.version) : this.floor()
    this.storage().removeItem(this.entryPrefix + entry.id)
    // Der Platz ist gerade frei geworden; scheitert das Schreiben dennoch, gilt das Löschen trotzdem.
    try {
      this.storage().setItem(this.floorKey, String(floor))
    } catch {
      return
    }
  }

  private dismissed(): string[] {
    try {
      const keys: unknown = JSON.parse(this.storage().getItem(this.dismissedKey) ?? '[]')
      return Array.isArray(keys) ? keys.filter((key): key is string => typeof key === 'string') : []
    } catch {
      return []
    }
  }

  dismiss(keys: readonly string[]): void {
    this.storage().setItem(this.dismissedKey, JSON.stringify([...new Set([...this.dismissed(), ...keys])]))
  }

  /** Kopiert Unlesbares unter einen eigenen Schlüssel und gibt erst danach den Platz frei. */
  setAside(id: string, raw: string): boolean {
    const storage = this.storage()
    const base = `${this.asidePrefix}${new Date().toISOString()}:`
    let key = base + id
    for (let index = 2; storage.getItem(key) !== null; index += 1) key = `${base}${index}:${id}`
    try {
      storage.setItem(key, raw)
      if (storage.getItem(key) !== raw) return false
    } catch {
      return false
    }
    storage.removeItem(this.entryPrefix + id)
    return true
  }

  asideItems(): SetAsideItem[] {
    const dismissed = new Set(this.dismissed())
    return this.keys(this.asidePrefix)
      .sort()
      .map((key) => ({ key, raw: this.storage().getItem(key) ?? '', dismissed: dismissed.has(key) }))
  }

  /** Vor dem Schreiben: Grund, der es verbietet, sonst der vorhandene Eintrag. */
  current(id: string): { failure: StoreFailure } | { entry: BookmarkEntry | null } {
    const stored = this.read(id)
    if (stored.state === 'newer') return { failure: 'newer' }
    if (stored.state === 'corrupt') return this.setAside(id, stored.raw) ? { entry: null } : { failure: 'corrupt' }
    return { entry: stored.state === 'ok' ? stored.entry : null }
  }
}

function loadAll(records: LocalRecords): LoadResult {
  const entries: BookmarkEntry[] = []
  const unreadable: { id: string; code: 'newer' | 'corrupt' }[] = []
  for (const key of records.keys(records.entryPrefix)) {
    const id = key.slice(records.entryPrefix.length)
    const stored = records.read(id)
    if (stored.state === 'ok') entries.push(stored.entry)
    if (stored.state === 'corrupt') records.setAside(id, stored.raw)
    if (stored.state === 'corrupt' || stored.state === 'newer') unreadable.push({ id, code: stored.state })
  }
  const issues = (['corrupt', 'newer'] as const).map((code): StoreIssue => ({ code, count: unreadable.filter((item) => item.code === code).length }))
  return { entries, issues: issues.filter(({ count }) => count > 0), setAside: records.asideItems(), unreadable }
}

function defaultStorage(): Storage | null {
  return globalThis.localStorage ?? null
}

/** Merkliste im `localStorage` dieses Browsers; gilt je Gerät, Browser und Adresse. */
export function createBrowserStore(options: BrowserStoreOptions): BookmarkStore {
  const records = new LocalRecords(assertAppId(options.app), options.storage ?? defaultStorage)
  const eventTarget = options.target ?? ((): EventTarget | null => (typeof window === 'undefined' ? null : window))

  // Bewusst ohne `await` vor dem Schreiben: Beim Verlassen der Seite ist der Eintrag damit sicher abgelegt.
  const write = (id: string, expected: number | null, action: (current: BookmarkEntry | null) => BookmarkEntry | null): WriteResult => {
    try {
      const current = records.current(id)
      if ('failure' in current) return { ok: false, code: current.failure }
      return versionConflict(current.entry, expected) ?? { ok: true, entry: action(current.entry) }
    } catch (error) {
      return { ok: false, code: writeFailure(error) }
    }
  }

  const readChange = (event: StorageEvent): StoreChange | null => {
    if (event.key === null) return { type: 'reload' }
    if (!event.key.startsWith(records.entryPrefix)) return null
    const id = event.key.slice(records.entryPrefix.length)
    const stored = records.read(id)
    if (stored.state === 'ok') return { type: 'entry', id, entry: stored.entry }
    return stored.state === 'missing' ? { type: 'entry', id, entry: null } : { type: 'reload' }
  }

  return {
    writesImmediately: true,
    async load() {
      try {
        return loadAll(records)
      } catch {
        return { entries: [], issues: [{ code: 'blocked', count: 0 }], setAside: [] }
      }
    },
    async save(entry, expectedVersion) {
      return write(entry.id, expectedVersion, () => {
        const saved = { ...entry, version: nextVersion(entry, expectedVersion, records.floor()) }
        records.write(saved)
        return saved
      })
    },
    async remove(id, expectedVersion) {
      const result = write(id, expectedVersion, (current) => {
        if (current) records.delete(current)
        return null
      })
      return !result.ok && result.code === 'conflict' && result.current === null ? { ok: true, entry: null } : result
    },
    async dismissSetAside(keys) {
      try {
        records.dismiss(keys)
      } catch {
        // Voller oder gesperrter Speicher: Der Hinweis erscheint beim nächsten Laden wieder.
      }
    },
    observe(listener) {
      const target = eventTarget()
      const handler = (event: Event): void => {
        const change = readChange(event as StorageEvent)
        if (change) listener(change)
      }
      target?.addEventListener('storage', handler)
      return () => target?.removeEventListener('storage', handler)
    },
  }
}
