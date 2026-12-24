import type { BookmarkEntry } from './model'
import { nextVersion, versionConflict, type BookmarkStore, type StoreChange, type StoreFailure, type WriteResult } from './store'

/** Gemeinsamer Arbeitsspeicher; jede Verbindung verhält sich wie ein eigenes Fenster. */
export interface MemoryBackend {
  /** Neue Verbindung („Fenster“). */
  connect(): BookmarkStore
  /** Lässt alle Schreibzugriffe mit diesem Grund scheitern; `null` hebt das auf. */
  failWrites(code: StoreFailure | null): void
  /** Aktueller Bestand als Kopie. */
  entries(): BookmarkEntry[]
}

/** Arbeitsspeicher für Tests und Vorschauen; nach dem Neuladen ist er leer. */
export function createMemoryBackend(initial: readonly BookmarkEntry[] = []): MemoryBackend {
  const records = new Map(initial.map((entry) => [entry.id, { ...entry }]))
  const listeners = new Map<object, Set<(change: StoreChange) => void>>()
  let floor = 0
  let failure: StoreFailure | null = null

  const notify = (origin: object, id: string, entry: BookmarkEntry | null): void => {
    for (const [owner, set] of listeners) {
      if (owner !== origin) set.forEach((listener) => queueMicrotask(() => listener({ type: 'entry', id, entry: entry && { ...entry } })))
    }
  }

  const connect = (): BookmarkStore => {
    const origin = {}
    const own = new Set<(change: StoreChange) => void>()
    listeners.set(origin, own)
    return {
      writesImmediately: true,
      load: async () => ({ entries: [...records.values()].map((entry) => ({ ...entry })), issues: [], setAside: [] }),
      async save(entry, expectedVersion): Promise<WriteResult> {
        if (failure) return { ok: false, code: failure }
        const conflict = versionConflict(records.get(entry.id) ?? null, expectedVersion)
        if (conflict) return conflict
        const saved = { ...entry, version: nextVersion(entry, expectedVersion, floor) }
        records.set(entry.id, saved)
        notify(origin, entry.id, saved)
        return { ok: true, entry: { ...saved } }
      },
      async remove(id, expectedVersion): Promise<WriteResult> {
        if (failure) return { ok: false, code: failure }
        const current = records.get(id)
        if (!current) return { ok: true, entry: null }
        const conflict = versionConflict(current, expectedVersion)
        if (conflict) return conflict
        records.delete(id)
        floor = Math.max(floor, current.version)
        notify(origin, id, null)
        return { ok: true, entry: null }
      },
      observe(listener) {
        own.add(listener)
        return () => own.delete(listener)
      },
    }
  }

  return {
    connect,
    failWrites(code) {
      failure = code
    },
    entries: () => [...records.values()].map((entry) => ({ ...entry })),
  }
}

/** Einzelner Speicher im Arbeitsspeicher. */
export function createMemoryStore(initial: readonly BookmarkEntry[] = []): BookmarkStore {
  return createMemoryBackend(initial).connect()
}
