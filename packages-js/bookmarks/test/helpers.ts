import { createBookmarks } from '../src/bookmarks'
import type { Bookmarks, BookmarksOptions } from '../src/types'
import { createBrowserStore } from '../src/browserStore'
import type { BookmarkEntry, BookmarkTarget } from '../src/model'
import type { BookmarkStore } from '../src/store'

export const NOW = new Date('2026-05-04T10:00:00.000Z')

export function target(id: string, extra: Partial<BookmarkTarget> = {}): BookmarkTarget {
  return { id, title: `Beispiel ${id}`, url: `https://example.org/${encodeURIComponent(id)}`, source: 'Musterportal', ...extra }
}

export function entry(id: string, extra: Partial<BookmarkEntry> = {}): BookmarkEntry {
  return { ...target(id), status: 'interested', note: '', createdAt: NOW.toISOString(), updatedAt: NOW.toISOString(), version: 1, ...extra }
}

/** Web Storage im Arbeitsspeicher mit Quote, gemeinsam für mehrere „Fenster“. */
export class FakeStorage implements Storage {
  readonly data = new Map<string, string>()
  quota = Number.POSITIVE_INFINITY
  onWrite: (key: string, value: string | null) => void = () => undefined

  get length(): number {
    return this.data.size
  }
  key(index: number): string | null {
    return [...this.data.keys()][index] ?? null
  }
  getItem(key: string): string | null {
    return this.data.get(key) ?? null
  }
  setItem(key: string, value: string): void {
    const used = [...this.data].reduce((sum, [name, text]) => sum + (name === key ? 0 : name.length + text.length), 0)
    if (used + key.length + value.length > this.quota) throw new DOMException('voll', 'QuotaExceededError')
    this.data.set(key, value)
    this.onWrite(key, value)
  }
  removeItem(key: string): void {
    if (this.data.delete(key)) this.onWrite(key, null)
  }
  clear(): void {
    this.data.clear()
  }
}

/** Fenster derselben Adresse: Schreiben löst in allen anderen das `storage`-Ereignis aus. */
export function browserTabs(storage = new FakeStorage()): { storage: FakeStorage; open(): BookmarkStore } {
  const targets: EventTarget[] = []
  let writer: EventTarget | null = null
  storage.onWrite = (key) => {
    const origin = writer
    queueMicrotask(() => {
      for (const other of targets) if (other !== origin) other.dispatchEvent(Object.assign(new Event('storage'), { key }))
    })
  }
  return {
    storage,
    open() {
      const own = new EventTarget()
      targets.push(own)
      return createBrowserStore({
        app: 'test',
        target: () => own,
        storage: () => {
          writer = own
          return storage
        },
      })
    },
  }
}

export async function settle(): Promise<void> {
  for (let round = 0; round < 20; round += 1) await Promise.resolve()
}

export async function started(store: BookmarkStore, options: Partial<BookmarksOptions> = {}): Promise<Bookmarks> {
  const bookmarks = createBookmarks({ app: 'test', store, now: () => NOW, ...options })
  bookmarks.start()
  await settle()
  return bookmarks
}
