// Unplausibles und Ungültiges aus dem Speicher darf weder Einträge verderben noch in die Anzeige gelangen.
import { afterEach, describe, expect, it } from 'vitest'
import { mountBookmarkList } from '../src/dom/list'
import type { Mounted } from '../src/dom/button'
import { createMemoryBackend } from '../src/memoryStore'
import type { BookmarkEntry } from '../src/model'
import type { BookmarkStore } from '../src/store'
import type { Bookmarks } from '../src/types'
import { FakeServer, manualStore } from './fakeServer'
import { browserTabs, entry, settle, started, target } from './helpers'

const KEY = 'auditcore-bookmarks:test:entry:a'
let mounted: Mounted | null = null
afterEach(() => {
  mounted?.destroy()
  document.body.replaceChildren()
})

async function mountList(bookmarks: Bookmarks): Promise<HTMLElement> {
  const root = document.body.appendChild(document.createElement('div'))
  mounted = mountBookmarkList(root, { bookmarks })
  await settle()
  return root
}

describe('Fassungszähler im Browserspeicher', () => {
  const FLOOR = 'auditcore-bookmarks:test:highest-removed-version'
  const version = async (store: BookmarkStore, id: string): Promise<number> => {
    const result = await store.save(entry(id, { version: 0 }), null)
    return result.ok ? (result.entry?.version ?? -1) : -1
  }

  it.each([Number.MAX_SAFE_INTEGER, Number.MAX_SAFE_INTEGER - 1])('%d gilt wie 0, aber nicht unter vorhandenen Fassungen', async (floor) => {
    const tabs = browserTabs()
    tabs.storage.setItem(FLOOR, String(floor))
    const store = tabs.open()
    expect(await version(store, 'a')).toBe(1)
    await store.save(entry('a', { version: 41 }), 1)
    expect(await version(store, 'b')).toBe(43)
    expect((await store.load()).entries).toHaveLength(2)
  })

  it('ein Eintrag mit unplausibler Fassung verdirbt beim Löschen den Zähler nicht', async () => {
    const tabs = browserTabs()
    tabs.storage.setItem(FLOOR, '7')
    tabs.storage.setItem(KEY, JSON.stringify({ v: 1, entry: entry('a', { version: Number.MAX_SAFE_INTEGER }) }))
    const store = tabs.open()
    await store.remove('a', Number.MAX_SAFE_INTEGER)
    expect(tabs.storage.getItem(FLOOR)).toBe('7')
    expect(await version(store, 'b')).toBe(8)
  })
})

describe('Einträge aus fremden Speichern', () => {
  const evil = (id: string, version = 1): BookmarkEntry => entry(id, { url: 'javascript:alert(1)', version })

  it('zeigt beim Laden nur gültige Einträge und meldet die übrigen', async () => {
    const store = createMemoryBackend().connect()
    const broken: BookmarkStore = { ...store, load: async () => ({ ...(await store.load()), entries: [evil('a'), entry('b'), null as unknown as BookmarkEntry] }) }
    const list = await started(broken)
    const root = await mountList(list)
    expect(list.getState().entries.map(({ id }) => id)).toEqual(['b'])
    expect(list.getState().issues).toEqual([{ code: 'corrupt', count: 2 }])
    expect([...root.querySelectorAll('a')].map((link) => link.getAttribute('href'))).toEqual(['https://example.org/b'])
    expect(root.textContent).toContain('Nicht lesbare Einträge: 2')
  })

  it('übernimmt auch über Meldung, Konflikt und Schreibantwort keine ungültige Adresse', async () => {
    const server = new FakeServer()
    const { store, tell } = manualStore(server)
    server.put(entry('a', { version: 0 }), null, {})
    const list = await started(store)
    const root = await mountList(list)
    const safe = (): void => {
      expect(list.get('a')?.url).toBe('https://example.org/a')
      expect(list.status('a').theirs).toBeNull()
      expect(root.innerHTML).not.toContain('javascript:')
    }
    tell({ type: 'entry', id: 'a', entry: evil('a', 9) })
    await settle()
    safe()
    server.put(evil('a', 1), 1, {})
    list.setStatus('a', 'done')
    await settle()
    safe()
    expect(list.status('a')).toMatchObject({ state: 'failed', code: 'corrupt' })
    await list.refresh()
    await settle()
    safe()
    expect(list.getState().issues).toEqual([{ code: 'corrupt', count: 1 }])
    expect((await server.connect().load()).entries).toMatchObject([{ url: 'javascript:alert(1)' }])

    const memory = createMemoryBackend().connect()
    const other = await started({ ...memory, save: async (sent) => ({ ok: true, entry: { ...sent, version: 1, url: 'javascript:alert(1)' } }) })
    other.add(target('b'))
    await settle()
    expect(other.get('b')?.url).toBe('https://example.org/b')
    expect(other.status('b')).toMatchObject({ state: 'failed', code: 'corrupt' })
  })
})
