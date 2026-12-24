import { describe, expect, it, vi } from 'vitest'
import { createBrowserStore } from '../src/browserStore'
import { createMemoryBackend } from '../src/memoryStore'
import type { BookmarkStore, StoreChange } from '../src/store'
import { FakeServer } from './fakeServer'
import { browserTabs, entry, FakeStorage, settle } from './helpers'

const environments: Record<string, () => () => BookmarkStore> = {
  Browserspeicher: () => browserTabs().open,
  Arbeitsspeicher: () => createMemoryBackend().connect,
  'nachgebildeter Dienst': () => {
    const server = new FakeServer()
    return () => server.connect()
  },
}

describe.each(Object.entries(environments))('Speichervertrag: %s', (_name, environment) => {
  it('speichert, vergibt steigende Fassungen und lädt', async () => {
    const store = environment()()
    const first = await store.save(entry('a', { version: 0 }), null)
    if (!first.ok || !first.entry) throw new Error('nicht gespeichert')
    const second = await store.save({ ...first.entry, note: 'neu' }, first.entry.version)
    if (!second.ok || !second.entry) throw new Error('nicht gespeichert')
    expect(second.entry.version).toBeGreaterThan(first.entry.version)
    expect((await store.load()).entries).toEqual([second.entry])
  })

  it('meldet einen Konflikt und ändert dabei nichts', async () => {
    const open = environment()
    const [left, right] = [open(), open()]
    const saved = await left.save(entry('a', { version: 0 }), null)
    if (!saved.ok || !saved.entry) throw new Error('nicht gespeichert')
    const changed = await right.save({ ...saved.entry, note: 'rechts' }, saved.entry.version)
    const late = await left.save({ ...saved.entry, note: 'links' }, saved.entry.version)
    expect(late).toEqual({ ok: false, code: 'conflict', current: changed.ok ? changed.entry : null })
    expect(await left.save(entry('a'), null)).toMatchObject({ code: 'conflict' })
    expect(await left.remove('a', saved.entry.version)).toMatchObject({ code: 'conflict' })
    expect((await left.load()).entries[0]?.note).toBe('rechts')
  })

  it('löscht; Fehlendes gilt als gelöscht, erneutes Anlegen erhält eine höhere Fassung', async () => {
    const store = environment()()
    const saved = await store.save(entry('a', { version: 0 }), null)
    if (!saved.ok || !saved.entry) throw new Error('nicht gespeichert')
    expect(await store.remove('a', saved.entry.version)).toEqual({ ok: true, entry: null })
    expect(await store.remove('a', saved.entry.version)).toEqual({ ok: true, entry: null })
    expect(await store.save(saved.entry, saved.entry.version)).toEqual({ ok: false, code: 'conflict', current: null })
    const again = await store.save(saved.entry, null)
    expect(again.ok && again.entry && again.entry.version > saved.entry.version).toBe(true)
  })

  it('meldet Änderungen anderer Fenster, nicht die eigenen', async () => {
    const open = environment()
    const [left, right] = [open(), open()]
    const [seenLeft, seenRight]: [StoreChange[], StoreChange[]] = [[], []]
    left.observe((change) => seenLeft.push(change))
    const stop = right.observe((change) => seenRight.push(change))
    const saved = await left.save(entry('a', { version: 0 }), null)
    await settle()
    expect(seenLeft).toEqual([])
    expect(seenRight).toEqual([{ type: 'entry', id: 'a', entry: saved.ok ? saved.entry : null }])
    stop()
    await left.remove('a', saved.ok ? (saved.entry?.version ?? 0) : 0)
    await settle()
    expect(seenRight).toHaveLength(1)
  })
})

const KEY = 'auditcore-bookmarks:test:entry:'
const open = (storage: Storage | null): BookmarkStore => createBrowserStore({ app: 'test', storage: () => storage, target: () => null })

describe('Browserspeicher', () => {
  it('legt Beschädigtes beiseite, zeigt den Rest und verliert den Inhalt nicht', async () => {
    const storage = new FakeStorage()
    await open(storage).save(entry('gut', { version: 0 }), null)
    storage.setItem(`${KEY}kaputt`, '{"v":1,"entry":{"id"')
    storage.setItem(`${KEY}falsch`, JSON.stringify({ v: 1, entry: { ...entry('falsch'), url: 'javascript:alert(1)' } }))
    const loaded = await open(storage).load()
    expect(loaded.entries.map(({ id }) => id)).toEqual(['gut'])
    expect(loaded.issues).toEqual([{ code: 'corrupt', count: 2 }])
    expect(loaded.setAside.map(({ raw }) => raw)).toContain('{"v":1,"entry":{"id"')
    expect(storage.getItem(`${KEY}kaputt`)).toBeNull()
    const again = await open(storage).load()
    expect(again.issues).toEqual([])
    expect(again.setAside).toHaveLength(2)
  })

  it('lässt Beschädigtes liegen, wenn kein Platz zum Beiseitelegen ist, und überschreibt es nicht', async () => {
    const storage = new FakeStorage()
    storage.setItem(`${KEY}a`, 'x'.repeat(100))
    storage.quota = 150
    const store = open(storage)
    expect((await store.load()).issues).toEqual([{ code: 'corrupt', count: 1 }])
    expect(await store.save(entry('a', { version: 0 }), null)).toEqual({ ok: false, code: 'corrupt' })
    expect(storage.getItem(`${KEY}a`)).toBe('x'.repeat(100))
  })

  it('rührt Einträge einer neueren Fassung nicht an', async () => {
    const storage = new FakeStorage()
    const raw = JSON.stringify({ v: 2, entry: { ganz: 'anders' } })
    storage.setItem(`${KEY}a`, raw)
    const store = open(storage)
    expect(await store.load()).toMatchObject({ entries: [], issues: [{ code: 'newer', count: 1 }], setAside: [] })
    expect(await store.save(entry('a'), null)).toEqual({ ok: false, code: 'newer' })
    expect(await store.remove('a', 1)).toEqual({ ok: false, code: 'newer' })
    expect(storage.getItem(`${KEY}a`)).toBe(raw)
  })

  it('meldet vollen und gesperrten Speicher', async () => {
    const storage = new FakeStorage()
    storage.quota = 10
    expect(await open(storage).save(entry('a'), null)).toEqual({ ok: false, code: 'full' })
    const locked = createBrowserStore({
      app: 'test',
      target: () => null,
      storage: () => {
        throw new DOMException('gesperrt', 'SecurityError')
      },
    })
    for (const store of [open(null), locked]) {
      expect((await store.load()).issues).toEqual([{ code: 'blocked', count: 0 }])
      expect(await store.save(entry('a'), null)).toEqual({ ok: false, code: 'blocked' })
    }
  })

  it('hat schon vor dem ersten await geschrieben', () => {
    const storage = new FakeStorage()
    void open(storage).save(entry('a'), null)
    expect(storage.length).toBe(1)
  })

  it('trennt Anwendungen und lässt fremde Schlüssel unberührt', async () => {
    const storage = new FakeStorage()
    storage.setItem('fremd', 'bleibt')
    await open(storage).save(entry('a'), null)
    const other = createBrowserStore({ app: 'andere', storage: () => storage, target: () => null })
    expect((await other.load()).entries).toEqual([])
    expect(storage.getItem('fremd')).toBe('bleibt')
    expect(() => createBrowserStore({ app: 'A:B' })).toThrow(/app/)
  })

  it('fordert nach dem Leeren des Speichers zum Neuladen auf', () => {
    const window = new EventTarget()
    const listener = vi.fn()
    createBrowserStore({ app: 'test', storage: () => new FakeStorage(), target: () => window }).observe(listener)
    window.dispatchEvent(Object.assign(new Event('storage'), { key: null }))
    window.dispatchEvent(Object.assign(new Event('storage'), { key: 'fremd' }))
    expect(listener.mock.calls).toEqual([[{ type: 'reload' }]])
  })
})
