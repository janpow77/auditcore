// Nachgebildeter Serverdienst: prüft, dass der Speichervertrag auch über asynchrone Anfragen trägt.
// Kein Bestandteil des Pakets.
import type { BookmarkEntry } from '../src/model'
import type { BookmarkStore, StoreChange, WriteResult } from '../src/store'

type Reply = { status: 200; body: BookmarkEntry | null } | { status: 409; body: BookmarkEntry | null }

export class FakeServer {
  private readonly rows = new Map<string, BookmarkEntry>()
  private readonly clients = new Set<(change: StoreChange) => void>()
  private counter = 0
  online = true
  /** Hält Antworten zurück, bis `release` aufgerufen wird. */
  gate: Promise<void> | null = null

  private async request<T>(handle: () => T): Promise<T> {
    if (!this.online) throw new TypeError('Failed to fetch')
    const reply = JSON.parse(JSON.stringify(handle())) as T
    await this.gate
    await Promise.resolve()
    return reply
  }

  private check(id: string, expected: number | null): Reply | null {
    const current = this.rows.get(id) ?? null
    return (current?.version ?? null) === expected ? null : { status: 409, body: current }
  }

  put(entry: BookmarkEntry, expected: number | null, origin: object): Reply {
    const conflict = this.check(entry.id, expected)
    if (conflict) return conflict
    this.counter = Math.max(this.counter, entry.version, expected ?? 0) + 1
    const saved = { ...entry, version: this.counter }
    this.rows.set(entry.id, saved)
    this.publish(origin, entry.id, saved)
    return { status: 200, body: saved }
  }

  delete(id: string, expected: number, origin: object): Reply {
    if (!this.rows.has(id)) return { status: 200, body: null }
    const conflict = this.check(id, expected)
    if (conflict) return conflict
    this.rows.delete(id)
    this.publish(origin, id, null)
    return { status: 200, body: null }
  }

  private publish(origin: object, id: string, entry: BookmarkEntry | null): void {
    for (const client of this.clients) if (client !== origin) queueMicrotask(() => client({ type: 'entry', id, entry }))
  }

  connect(): BookmarkStore {
    const listeners = new Set<(change: StoreChange) => void>()
    const receive = (change: StoreChange): void => listeners.forEach((listener) => listener(change))
    this.clients.add(receive)
    const result = (reply: Reply): WriteResult => (reply.status === 200 ? { ok: true, entry: reply.body } : { ok: false, code: 'conflict', current: reply.body })
    return {
      load: async () => ({ entries: await this.request(() => [...this.rows.values()]), issues: [], setAside: [] }),
      save: async (entry, expected) => result(await this.request(() => this.put(entry, expected, receive))),
      remove: async (id, expected) => result(await this.request(() => this.delete(id, expected, receive))),
      observe(listener) {
        listeners.add(listener)
        return () => listeners.delete(listener)
      },
    }
  }
}

/** Dienst, dessen Meldungen der Test selbst und beliebig spät zustellt. */
export function manualStore(server: FakeServer): { store: BookmarkStore; tell(change: StoreChange): void } {
  const listeners = new Set<(change: StoreChange) => void>()
  const store: BookmarkStore = {
    ...server.connect(),
    observe(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
  }
  return { store, tell: (change) => listeners.forEach((listener) => listener(change)) }
}
