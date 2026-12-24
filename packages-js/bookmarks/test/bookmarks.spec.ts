import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createBookmarks } from '../src/bookmarks'
import { createMemoryBackend, createMemoryStore } from '../src/memoryStore'
import { FakeServer } from './fakeServer'
import { browserTabs, entry, NOW, settle, started, target } from './helpers'

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe('Merkliste', () => {
  it('merkt mit dem ersten Stand und übernimmt nur Angaben zum Gegenstand', async () => {
    const backend = createMemoryBackend()
    const list = await started(backend.connect())
    list.add({ ...target('a', { deadline: '2026-06-01' }), status: 'fremd', version: 99 } as ReturnType<typeof target>)
    await settle()
    expect(backend.entries()).toEqual([entry('a', { deadline: '2026-06-01', version: 1 })])
    expect(list.getState().save.state).toBe('saved')
  })

  it.each([
    ['javascript:alert(1)', 'url'],
    ['/relativ', 'url'],
    ['ftp://example.org/', 'url'],
  ])('lehnt die Adresse %s ab', async (url, field) => {
    const list = await started(createMemoryStore())
    expect(list.add(target('a', { url }))).toEqual({ ok: false, field })
    expect(list.getState().entries).toEqual([])
  })

  it('kürzt überlange Titel, ohne ein Zeichen zu zerteilen', async () => {
    const list = await started(createMemoryStore())
    list.add(target('a', { title: '😀'.repeat(400) }))
    const title = list.get('a')?.title ?? ''
    expect(title.length).toBeLessThanOrEqual(500)
    expect(title.endsWith('😀…')).toBe(true)
  })

  it('speichert die Notiz nach der Tipppause, auch während eines laufenden Schreibzugriffs', async () => {
    const server = new FakeServer()
    let release = (): void => undefined
    server.gate = new Promise((resolve) => (release = resolve))
    const list = createBookmarks({ app: 'test', store: server.connect() })
    list.add(target('a'))
    list.setNote('a', 'eins')
    expect(list.status('a').state).toBe('saving')
    release()
    await settle()
    expect(list.status('a').state).toBe('pending')
    list.setNote('a', 'eins zwei')
    await vi.advanceTimersByTimeAsync(600)
    expect(list.status('a').state).toBe('saved')
    expect((await server.connect().load()).entries[0]?.note).toBe('eins zwei')
  })

  it('schreibt Ausstehendes beim Verlassen der Seite sofort', async () => {
    const backend = createMemoryBackend([entry('a')])
    const list = await started(backend.connect())
    list.setNote('a', 'noch schnell')
    expect(backend.entries()[0]?.note).toBe('')
    window.dispatchEvent(new Event('pagehide'))
    expect(backend.entries()[0]?.note).toBe('noch schnell')
  })

  it('behält Ungespeichertes in der Anzeige, warnt beim Verlassen und speichert auf Wunsch erneut', async () => {
    const backend = createMemoryBackend()
    const list = await started(backend.connect())
    backend.failWrites('full')
    list.add(target('a'))
    await settle()
    expect(list.getState()).toMatchObject({ save: { state: 'failed', code: 'full' }, entries: [{ id: 'a' }] })
    const leave = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(leave)
    expect(leave.defaultPrevented).toBe(true)
    await settle()
    await list.refresh()
    expect(list.get('a')).toBeDefined()
    backend.failWrites(null)
    expect(await list.flush()).toBe(true)
    expect(backend.entries()).toHaveLength(1)
  })

  it('lässt die Anzeige stehen, wenn der Speicher nicht erreichbar ist', async () => {
    const server = new FakeServer()
    server.put(entry('a'), null, {})
    const list = await started(server.connect())
    server.online = false
    await list.refresh()
    expect(list.getState()).toMatchObject({ issues: [{ code: 'unavailable' }], entries: [{ id: 'a' }] })
    list.setStatus('a', 'done')
    await settle()
    expect(list.status('a')).toMatchObject({ state: 'failed', code: 'unavailable' })
  })

  it('verwirft einen Ladevorgang, der von einem neueren Schreibzugriff überholt wurde', async () => {
    const server = new FakeServer()
    const list = await started(server.connect())
    let release = (): void => undefined
    server.gate = new Promise((resolve) => (release = resolve))
    const loading = list.refresh()
    server.gate = null
    list.add(target('a'))
    await settle()
    expect(list.status('a').state).toBe('saved')
    release()
    await loading
    expect(list.get('a')).toBeDefined()
  })

  it('stellt Gelöschtes samt Notiz wieder her, einzeln und nacheinander', async () => {
    const backend = createMemoryBackend([entry('a', { note: 'wichtig' }), entry('b')])
    const list = await started(backend.connect())
    list.remove('a')
    list.remove('b')
    await settle()
    expect(backend.entries()).toEqual([])
    expect(list.undoRemove()?.id).toBe('b')
    list.add(target('a'))
    await settle()
    expect(backend.entries().map(({ id, note }) => [id, note])).toEqual([['b', ''], ['a', 'wichtig']])
    expect(list.getState().removed).toEqual([])
  })

  it('behält unbekannte Stände', async () => {
    const list = await started(createMemoryStore([entry('a', { status: 'altbestand' })]))
    list.setNote('a', 'x')
    await list.flush()
    expect(list.get('a')?.status).toBe('altbestand')
  })

  it('frischt Frist und Titel auf, ohne Notiz und Änderungszeit anzutasten', async () => {
    const list = await started(createMemoryStore([entry('a', { note: 'n', deadline: '2026-06-01', updatedAt: '2026-01-01T00:00:00.000Z' })]))
    list.refreshTarget(target('a', { deadline: '2026-07-01' }))
    expect(list.get('a')).toMatchObject({ note: 'n', deadline: '2026-07-01', updatedAt: '2026-01-01T00:00:00.000Z' })
    list.refreshTarget({ id: 'a' }, { removeDeadline: true })
    expect(list.get('a')?.deadline).toBeUndefined()
  })

  it('ersetzt beim Auffrischen nie Vorhandenes durch Leeres oder Fehlendes', async () => {
    const details = [{ label: 'Zimmer', value: '3' }, { label: 'Miete', value: '800 €' }]
    const before = entry('a', { deadline: '2026-06-01', details })
    const list = await started(createMemoryStore([before]))
    const blank = { id: 'a', title: ' ', url: '', source: '', deadline: '', details: [{ label: 'Miete', value: ' ' }] }
    for (const fresh of [{ id: 'a' }, blank, { id: 'a', details: [] }]) expect(list.refreshTarget(fresh)).toBe(true)
    expect(list.get('a')).toEqual(before)
    list.refreshTarget({ id: 'a', details: [{ label: 'Balkon', value: 'ja' }, { label: 'Miete', value: '820 €' }] })
    expect(list.get('a')?.details).toEqual([{ label: 'Zimmer', value: '3' }, { label: 'Miete', value: '820 €' }, { label: 'Balkon', value: 'ja' }])
    expect(list.refreshTarget({ id: 'a', url: 'javascript:alert(1)' })).toBe(false)
    expect(list.refreshTarget({ id: 'fehlt', title: 'x' })).toBe(false)
    expect(list.get('a')?.url).toBe(before.url)
    const many = Array.from({ length: 12 }, (_, index) => ({ label: `Neu ${index}`, value: 'x' }))
    list.refreshTarget({ id: 'a', details: many })
    expect(list.get('a')?.details).toHaveLength(12)
    expect(list.get('a')?.details?.slice(0, 2).map(({ label }) => label)).toEqual(['Zimmer', 'Miete'])
  })

  it('kennzeichnet eine nicht mehr verfügbare Quelle und hebt das wieder auf', async () => {
    const backend = createMemoryBackend([entry('a', { note: 'bleibt' })])
    const list = await started(backend.connect())
    list.markUnavailable('a')
    await settle()
    expect(backend.entries()).toMatchObject([{ note: 'bleibt', unavailableSince: '2026-05-04', updatedAt: NOW.toISOString() }])
    list.markUnavailable('a', '2026-05-01')
    list.markUnavailable('a')
    expect(list.get('a')?.unavailableSince).toBe('2026-05-01')
    expect(() => list.markUnavailable('a', 'gestern')).toThrow(/JJJJ/)
    list.markAvailable('a')
    list.markAvailable('fehlt')
    await settle()
    expect(backend.entries()[0]).not.toHaveProperty('unavailableSince')
  })

  it('kennt keine Obergrenze, ab der alte Einträge wegfallen', async () => {
    const backend = createMemoryBackend()
    const list = await started(backend.connect())
    for (let index = 0; index < 1200; index += 1) list.add(target(String(index)))
    await settle()
    expect(backend.entries()).toHaveLength(1200)
  })

  it('weist ungültige Stände der Anwendung ab', () => {
    const store = createMemoryStore()
    expect(() => createBookmarks({ app: 'test', store, statuses: [] })).toThrow(/statuses/)
    expect(() => createBookmarks({ app: 'test', store, statuses: [{ id: 'a', label: 'A' }, { id: 'a', label: 'B' }] })).toThrow(/statuses/)
  })
})

describe('zwei Fenster', () => {
  it('ändern verschiedene Einträge, ohne einander zu überschreiben', async () => {
    const tabs = browserTabs()
    const [left, right] = [await started(tabs.open()), await started(tabs.open())]
    left.add(target('a'))
    right.add(target('b'))
    await settle()
    for (const list of [left, right]) expect(list.getState().entries.map(({ id }) => id).sort()).toEqual(['a', 'b'])
  })

  it('melden einen Konflikt, wenn dieselbe Notiz geändert wird, und lösen ihn nach Wahl', async () => {
    const tabs = browserTabs()
    const [left, right] = [await started(tabs.open()), await started(tabs.open())]
    left.add(target('a'))
    await settle()
    left.setNote('a', 'links')
    right.setNote('a', 'rechts')
    await right.flush()
    await settle()
    expect(left.status('a')).toMatchObject({ state: 'conflict', theirs: { note: 'rechts' } })
    expect(left.get('a')?.note).toBe('links')
    left.setNote('a', 'links länger')
    await vi.advanceTimersByTimeAsync(1000)
    expect(right.get('a')?.note).toBe('rechts')
    left.resolveConflict('a', 'mine')
    await settle()
    expect(right.get('a')?.note).toBe('links länger')
    expect(right.status('a').state).toBe('saved')
  })

  it('übernehmen auf Wunsch die andere Fassung oder das Löschen', async () => {
    const tabs = browserTabs()
    const [left, right] = [await started(tabs.open()), await started(tabs.open())]
    left.add(target('a'))
    await settle()
    left.setNote('a', 'links')
    right.remove('a')
    await settle()
    expect(left.status('a')).toMatchObject({ state: 'conflict', theirs: null })
    left.resolveConflict('a', 'theirs')
    expect(left.get('a')).toBeUndefined()
    right.undoRemove()
    await settle()
    expect(left.get('a')).toBeDefined()
  })

  it('melden keinen Konflikt, wenn anderswo nur die Frist aufgefrischt wurde', async () => {
    const tabs = browserTabs()
    const [left, right] = [await started(tabs.open()), await started(tabs.open())]
    left.add(target('a'))
    await settle()
    left.setNote('a', 'getippt')
    right.refreshTarget(target('a', { deadline: '2026-07-01' }))
    await settle()
    expect(left.status('a').state).toBe('pending')
    await vi.advanceTimersByTimeAsync(600)
    for (const list of [left, right]) expect(list.get('a')).toMatchObject({ note: 'getippt', deadline: '2026-07-01' })
  })

  it('führen Kennzeichnung im einen und Notiz im anderen Fenster zusammen', async () => {
    const server = new FakeServer()
    const quiet = (store: ReturnType<FakeServer['connect']>) => ({ ...store, observe: () => () => undefined })
    const left = await started(quiet(server.connect()))
    left.add(target('a'))
    await settle()
    const right = await started(quiet(server.connect()))
    right.setNote('a', 'getippt')
    await right.flush()
    left.markUnavailable('a')
    expect(await left.flush()).toBe(true)
    const [stored] = (await server.connect().load()).entries
    expect(stored).toMatchObject({ note: 'getippt', unavailableSince: '2026-05-04' })
    expect(left.status('a').state).toBe('saved')
    right.markAvailable('a')
    right.setStatus('a', 'done')
    expect(await right.flush()).toBe(true)
    expect(right.get('a')).toMatchObject({ status: 'done', unavailableSince: '2026-05-04' })
  })

  it('erkennen eine fast gleichzeitig überschriebene, schon bestätigte Fassung', async () => {
    const tabs = browserTabs()
    const left = await started(tabs.open())
    left.add(target('a'))
    left.setStatus('a', 'done')
    await settle()
    const saved = left.get('a')
    // Das andere Fenster hatte die Fassung noch nicht gesehen und schreibt dieselbe Nummer.
    tabs.storage.setItem('auditcore-bookmarks:test:entry:a', JSON.stringify({ v: 1, entry: { ...saved, status: 'dismissed' } }))
    await left.refresh()
    expect(left.status('a')).toMatchObject({ state: 'conflict', theirs: { status: 'dismissed' } })
    expect(left.get('a')?.status).toBe('done')
  })

  it('löschen nicht, was anderswo inzwischen geändert wurde', async () => {
    const server = new FakeServer()
    const [left, other] = [await started(server.connect()), server.connect()]
    left.add(target('a'))
    await settle()
    const version = left.get('a')?.version ?? 0
    left.remove('a')
    // Änderung erreicht den Dienst vor dem Löschen eines zweiten, veralteten Fensters.
    left.undoRemove()
    await settle()
    const stale = await started({ ...other, observe: () => () => undefined })
    left.setStatus('a', 'done')
    await settle()
    stale.remove('a')
    await settle()
    expect(version).toBeGreaterThan(0)
    expect(stale.getState()).toMatchObject({ refusedRemoval: { id: 'a', status: 'done' }, removed: [], entries: [{ id: 'a' }] })
  })
})
