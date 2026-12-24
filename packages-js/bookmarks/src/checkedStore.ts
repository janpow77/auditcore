// Prüft alles, was ein Speicher liefert. Auch ein eigener Speicher der Anwendung kann Ungültiges
// enthalten; eine Adresse wie `javascript:…` darf nie als Link in der Anzeige landen.
import { parseEntry, type BookmarkEntry } from './model'
import type { BookmarkStore, LoadResult, StoreIssue, WriteResult } from './store'

function checkEntry(entry: unknown, id: string): BookmarkEntry | null {
  const parsed = parseEntry(entry)
  return parsed.ok && parsed.entry.id === id ? parsed.entry : null
}

/** Trennt Ungültiges ab und meldet es wie einen beschädigten Eintrag. */
function checkLoaded(result: LoadResult): LoadResult {
  const entries: BookmarkEntry[] = []
  const unreadable = [...(result.unreadable ?? [])]
  let invalid = 0
  for (const raw of result.entries as readonly unknown[]) {
    const parsed = parseEntry(raw)
    if (parsed.ok) {
      entries.push(parsed.entry)
      continue
    }
    invalid += 1
    const id = (raw as { id?: unknown } | null | undefined)?.id
    if (typeof id === 'string') unreadable.push({ id, code: 'corrupt' })
  }
  if (invalid === 0) return { ...result, entries }
  const known = result.issues.find(({ code }) => code === 'corrupt')?.count ?? 0
  const issues: StoreIssue[] = [...result.issues.filter(({ code }) => code !== 'corrupt'), { code: 'corrupt', count: known + invalid }]
  return { ...result, entries, issues, unreadable }
}

function checkWritten(result: WriteResult, id: string): WriteResult {
  const raw = result.ok ? result.entry : result.code === 'conflict' ? result.current : null
  if (raw === null) return result
  const entry = checkEntry(raw, id)
  if (!entry) return { ok: false, code: 'corrupt' }
  return result.ok ? { ok: true, entry } : { ok: false, code: 'conflict', current: entry }
}

/** Derselbe Speicher; jeder gelieferte Eintrag ist geprüft. */
export function checkedStore(store: BookmarkStore): BookmarkStore {
  return {
    writesImmediately: store.writesImmediately,
    load: async () => checkLoaded(await store.load()),
    save: async (entry, expectedVersion) => checkWritten(await store.save(entry, expectedVersion), entry.id),
    remove: async (id, expectedVersion) => checkWritten(await store.remove(id, expectedVersion), id),
    observe: (listener) =>
      store.observe((change) => {
        if (change.type === 'reload' || change.entry === null) return listener(change)
        const entry = checkEntry(change.entry, change.id)
        // Beim Neuladen wird der ungültige Eintrag als nicht lesbar gemeldet.
        listener(entry ? { ...change, entry } : { type: 'reload' })
      }),
    dismissSetAside: async (keys) => store.dismissSetAside?.(keys),
  }
}
