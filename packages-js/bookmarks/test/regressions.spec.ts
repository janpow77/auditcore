// Befunde der unabhängigen Prüfung; jeder Test zeigt den Fehler vor seiner Behebung.
import { fireEvent, getByLabelText, getByRole, queryByRole, within } from '@testing-library/dom'
import { afterEach, describe, expect, it } from 'vitest'
import { mountBookmarkButton, type Mounted } from '../src/dom/button'
import { mountBookmarkList } from '../src/dom/list'
import { createMemoryBackend } from '../src/memoryStore'
import { parseEntry, type BookmarkEntry, type BookmarkTarget } from '../src/model'
import type { Bookmarks } from '../src/types'
import { FakeServer, manualStore } from './fakeServer'
import { browserTabs, entry, settle, started, target } from './helpers'

let mounted: Mounted[] = []
afterEach(() => {
  mounted.forEach((part) => part.destroy())
  mounted = []
  document.body.replaceChildren()
})

const host = (): HTMLElement => document.body.appendChild(document.createElement('div'))

async function mountButton(bookmarks: Bookmarks, item: BookmarkTarget): Promise<HTMLElement> {
  const root = host()
  mounted.push(mountBookmarkButton(root, { bookmarks, target: item }))
  await settle()
  return root
}

async function mountList(bookmarks: Bookmarks): Promise<HTMLElement> {
  const root = host()
  mounted.push(mountBookmarkList(root, { bookmarks }))
  await settle()
  return root
}

function gate(server: FakeServer): () => void {
  let release = (): void => undefined
  server.gate = new Promise((resolve) => (release = resolve))
  return () => {
    server.gate = null
    release()
  }
}

describe('M1: unpassende Angaben', () => {
  const pairs = (count: number): { label: string; value: string }[] => Array.from({ length: count }, (_, index) => ({ label: `L${index}`, value: 'x' }))
  it.each([
    ['Frist in anderer Schreibweise', { deadline: '15.03.2027' }, 'Frist'],
    ['Frist mit Uhrzeit ohne Zone', { deadline: '2027-03-15T12:00' }, 'Frist'],
    ['13 Eckdaten', { details: pairs(13) }, 'Eckdaten'],
    ['doppelte Bezeichnung', { details: [...pairs(2), { label: 'L0', value: 'y' }] }, 'Eckdaten'],
    ['Quelle ist kein Text', { source: 5 }, 'Quelle'],
  ])('%s: merkt trotzdem und nennt, was fehlt', async (_name, patch, field) => {
    const list = await started(createMemoryBackend().connect())
    const root = await mountButton(list, { ...target('a'), ...patch } as BookmarkTarget)
    fireEvent.click(getByRole(root, 'button'))
    await settle()
    expect(list.get('a')).toBeDefined()
    expect(getByRole(root, 'alert').textContent).toContain(field)
    expect(parseEntry(list.get('a')).ok).toBe(true)
  })

  it('merkt ohne Quelle', async () => {
    const list = await started(createMemoryBackend().connect())
    list.add({ ...target('a'), source: undefined } as unknown as BookmarkTarget)
    expect(list.get('a')?.source).toBe('')
  })

  it('behält bei zu vielen Eckdaten die ersten zwölf', async () => {
    const list = await started(createMemoryBackend().connect())
    list.add(target('a', { details: pairs(13) }))
    expect(list.get('a')?.details).toEqual(pairs(12))
  })

  it.each([
    [{ url: '/wohnung/1' }, 'Adresse'],
    [{ title: ' ' }, 'Titel'],
    [{ title: undefined }, 'Titel'],
    [{ id: '' }, 'Kennung'],
  ])('%j verhindert das Merken mit Meldung', async (patch, field) => {
    const list = await started(createMemoryBackend().connect())
    const root = await mountButton(list, { ...target('a'), ...patch } as BookmarkTarget)
    fireEvent.click(getByRole(root, 'button'))
    await settle()
    expect(list.getState().entries).toEqual([])
    expect(getByRole(root, 'alert').textContent).toContain(field)
  })
})

describe('M2: Fehler bleibt nicht hängen', () => {
  it('nach Rückkehr zum gespeicherten Stand', async () => {
    const backend = createMemoryBackend([entry('a')])
    const list = await started(backend.connect())
    backend.failWrites('full')
    list.setStatus('a', 'done')
    await settle()
    expect(list.status('a').state).toBe('failed')
    list.setStatus('a', 'interested')
    await settle()
    expect(list.status('a')).toMatchObject({ state: 'saved', code: null })
  })

  it('nach gesperrtem Löschen und Rückgängig', async () => {
    const backend = createMemoryBackend([entry('a')])
    const list = await started(backend.connect())
    backend.failWrites('blocked')
    list.remove('a')
    await settle()
    list.undoRemove()
    await settle()
    expect(list.getState().save.state).toBe('saved')
  })
})

describe('M3: verspätete Meldungen eines asynchronen Speichers', () => {
  it('eine ältere Fassung während des Schreibens setzt die Anzeige nicht zurück', async () => {
    const server = new FakeServer()
    const { store, tell } = manualStore(server)
    server.put(entry('a', { version: 0, note: 'alt' }), null, {})
    const list = await started(store)
    const old = list.get('a') as BookmarkEntry
    const release = gate(server)
    list.setStatus('a', 'done')
    tell({ type: 'entry', id: 'a', entry: { ...old, note: 'älter' } })
    release()
    await settle()
    await list.flush()
    expect(list.status('a').state).toBe('saved')
    expect(list.get('a')).toMatchObject({ status: 'done', note: 'alt' })
  })

  it('ein überholtes Löschen oder eine überholte Fassung danach ändert nichts', async () => {
    const server = new FakeServer()
    const { store, tell } = manualStore(server)
    const list = await started(store)
    list.add(target('a'))
    await list.flush()
    const old = list.get('a') as BookmarkEntry
    list.setStatus('a', 'done')
    await list.flush()
    tell({ type: 'entry', id: 'a', entry: old })
    tell({ type: 'entry', id: 'a', entry: null })
    await settle()
    expect(list.get('a')?.status).toBe('done')
    expect(list.status('a').state).toBe('saved')
    list.remove('a')
    await list.flush()
    tell({ type: 'entry', id: 'a', entry: old })
    await settle()
    expect(list.get('a')).toBeUndefined()
  })

  it('eine neuere Fassung während eines Ladevorgangs wird nicht vom älteren Ergebnis verdrängt', async () => {
    const server = new FakeServer()
    const { store, tell } = manualStore(server)
    server.put(entry('a', { version: 0 }), null, {})
    const list = await started(store)
    const release = gate(server)
    const loading = list.refresh()
    const base = list.get('a') as BookmarkEntry
    const reply = server.put({ ...base, note: 'neu' }, base.version, {})
    tell({ type: 'entry', id: 'a', entry: reply.body })
    release()
    await loading
    await settle()
    expect(list.get('a')?.note).toBe('neu')
    expect(list.status('a').state).toBe('saved')
  })
})

describe('M4: Import zählt richtig', () => {
  it('meldet nicht „neu“, wenn inzwischen eine fremde Fassung gespeichert ist', async () => {
    const server = new FakeServer()
    const { store } = manualStore(server)
    const list = await started(store)
    const check = list.previewImport((await started(createMemoryBackend([entry('a', { title: 'Datei' })]).connect())).exportJson())
    if (!check.ok) throw new Error(check.reason)
    server.put(entry('a', { version: 0, title: 'Fremd' }), null, {})
    expect(await list.applyImport(check.preview, 'new')).toEqual({ added: 0, replaced: 0, failed: 1, code: 'changed' })
    expect(list.get('a')?.title).toBe('Fremd')
  })

  it('schreibt beim Ersetzen keine Mischung aus Datei und fremder Fassung', async () => {
    const server = new FakeServer()
    const { store } = manualStore(server)
    const saved = server.put(entry('a', { version: 0 }), null, {}).body as BookmarkEntry
    const list = await started(store)
    const check = list.previewImport((await started(createMemoryBackend([entry('a', { note: 'Datei' })]).connect())).exportJson())
    if (!check.ok) throw new Error(check.reason)
    server.put({ ...saved, title: 'Fremd' }, saved.version, {})
    expect(await list.applyImport(check.preview, 'replace')).toMatchObject({ replaced: 0, failed: 1 })
    expect((await server.connect().load()).entries).toMatchObject([{ title: 'Fremd', note: '' }])
  })

  it('zählt eine Ablehnung auch dann, wenn währenddessen weitergetippt wurde', async () => {
    const server = new FakeServer()
    const { store } = manualStore(server)
    const saved = server.put(entry('a', { version: 0 }), null, {}).body as BookmarkEntry
    const list = await started(store)
    const check = list.previewImport((await started(createMemoryBackend([entry('a', { note: 'Datei' })]).connect())).exportJson())
    if (!check.ok) throw new Error(check.reason)
    server.put({ ...saved, note: 'Fremd' }, saved.version, {})
    const release = gate(server)
    const importing = list.applyImport(check.preview, 'replace')
    list.setNote('a', 'getippt')
    release()
    expect(await importing).toMatchObject({ replaced: 0, failed: 1, code: 'changed' })
    expect(list.status('a').state).toBe('conflict')
    expect(list.get('a')?.note).toBe('getippt')
  })
})

describe('N1 bis N3: Rückmeldungen der Oberfläche', () => {
  it('N1: „Gemerkt“ erscheint und wird angesagt erst nach dem Schreiben', async () => {
    const server = new FakeServer()
    const list = await started(server.connect())
    const root = await mountButton(list, target('a'))
    const release = gate(server)
    fireEvent.click(getByRole(root, 'button'))
    await settle()
    expect(root.textContent).not.toContain('Gemerkt')
    expect(root.textContent).toContain('Wird gespeichert')
    release()
    await settle()
    expect(getByRole(root, 'button').textContent).toBe('Gemerkt: interessant')
    expect(getByRole(root, 'status').textContent).toContain('Gemerkt')
  })

  it('N1: ein gescheiterter Versuch heißt nicht „Gemerkt“', async () => {
    const backend = createMemoryBackend()
    backend.failWrites('full')
    const root = await mountButton(await started(backend.connect()), target('a'))
    fireEvent.click(getByRole(root, 'button'))
    await settle()
    expect(root.textContent).not.toContain('Gemerkt')
    expect(getByRole(root, 'status').textContent).toBe('')
  })

  it('N2: nach „Erneut speichern“ geht der Fokus nicht verloren', async () => {
    const backend = createMemoryBackend([entry('a')])
    const list = await started(backend.connect())
    const root = await mountList(list)
    backend.failWrites('full')
    list.setStatus('a', 'done')
    await settle()
    const retry = getByRole(root, 'button', { name: 'Erneut speichern' })
    retry.focus()
    fireEvent.click(retry)
    await settle()
    expect(document.activeElement).toBe(retry)
    backend.failWrites(null)
    fireEvent.click(retry)
    await settle()
    expect(root.contains(document.activeElement)).toBe(true)
    expect(document.activeElement?.textContent).toBe('Gespeichert')
  })

  it('N2: nach „Löschen übernehmen“ steht der Fokus auf dem nächsten Eintrag, sonst auf der Suche', async () => {
    const backend = createMemoryBackend([entry('a'), entry('b')])
    const list = await started(backend.connect())
    const other = backend.connect()
    const root = await mountList(list)
    const drop = async (id: string): Promise<void> => {
      fireEvent.input(getByLabelText(root, `Notiz zu Beispiel ${id}`), { target: { value: 'offen' } })
      await other.remove(id, 1)
      await settle()
      const accept = getByRole(root, 'button', { name: 'Löschen übernehmen' })
      accept.focus()
      fireEvent.click(accept)
      await settle()
    }
    await drop('a')
    expect(document.activeElement?.textContent).toBe('Beispiel b')
    await drop('b')
    expect(document.activeElement).toBe(getByLabelText(root, /^Suche/))
  })

  it('N3: „wurde entfernt“ bleibt als Ansage stehen', async () => {
    const root = await mountList(await started(createMemoryBackend([entry('a'), entry('b')]).connect()))
    fireEvent.click(getByRole(root, 'button', { name: 'Entfernen: Beispiel a' }))
    await settle()
    const spoken = within(root).getAllByRole('status').map((node) => node.textContent)
    expect(spoken).toContain('„Beispiel a“ wurde entfernt.')
    expect(spoken).not.toContain('Gespeichert')
  })
})

const KEY = 'auditcore-bookmarks:test:entry:a'

describe('N4: Eintrag aus einer neueren Programmfassung', () => {
  it('gilt nicht als gelöscht; die eigene Notiz bleibt stehen', async () => {
    const tabs = browserTabs()
    const list = await started(tabs.open())
    list.add(target('a'))
    await settle()
    list.setNote('a', 'noch offen')
    const newer = JSON.stringify({ v: 2, entry: { ganz: 'anders' } })
    tabs.storage.setItem(KEY, newer)
    await list.refresh()
    expect(list.status('a')).toMatchObject({ state: 'failed', code: 'newer' })
    expect(list.get('a')?.note).toBe('noch offen')
    expect(tabs.storage.getItem(KEY)).toBe(newer)
  })

  it('beschädigte Daten verdrängen den angezeigten Eintrag nicht', async () => {
    const tabs = browserTabs()
    const list = await started(tabs.open())
    list.add(target('a'))
    list.setNote('a', 'wichtig')
    await list.flush()
    tabs.storage.setItem(KEY, '{kaputt')
    await list.refresh()
    await settle()
    expect(list.get('a')?.note).toBe('wichtig')
    expect(tabs.storage.getItem(KEY)).toContain('wichtig')
    expect(list.getState().setAside).toHaveLength(1)
  })
})

describe('N5: Zeitpunkte', () => {
  it.each(['2026-02-30T10:00:00Z', '0000-05-01T00:00:00Z', '9999-12-31T23:00:00-05:00', '0001-01-01T00:00:00+05:00', '2026-04-31T00:00Z'])('%s wird abgelehnt', (createdAt) => {
    expect(parseEntry({ ...entry('a'), createdAt })).toEqual({ ok: false, field: 'createdAt' })
  })
  it.each(['2024-02-29T10:00:00Z', '0001-01-02T00:00:00Z', '9999-12-31T23:00:00Z'])('%s ist gültig und bleibt lesbar', (createdAt) => {
    const parsed = parseEntry({ ...entry('a'), createdAt })
    expect(parsed.ok && parseEntry(parsed.entry).ok).toBe(true)
  })
})

describe('N6: Fassung nach Löschen und Neuanlage', () => {
  it.each([
    ['Browserspeicher', () => browserTabs().open],
    ['Arbeitsspeicher', () => createMemoryBackend().connect],
  ])('%s: ein veraltetes Fenster überschreibt den neuen Eintrag nicht', async (_name, environment) => {
    const open = environment()
    const [store, fresh] = [open(), open()]
    const first = await store.save(entry('a', { version: 0 }), null)
    if (!first.ok || !first.entry) throw new Error('nicht gespeichert')
    await store.remove('a', first.entry.version)
    const again = await fresh.save(entry('a', { version: 0, note: 'neu' }), null)
    expect(again.ok && (again.entry?.version ?? 0) > first.entry.version).toBe(true)
    expect(await store.save({ ...first.entry, note: 'veraltet' }, first.entry.version)).toMatchObject({ ok: false, code: 'conflict' })
  })
})

describe('N8: Hinweis auf beiseitegelegte Einträge', () => {
  it('lässt sich nach dem Sichern schließen, bleibt nach dem Neuladen zu und löscht nichts', async () => {
    const tabs = browserTabs()
    tabs.storage.setItem(KEY, '{kaputt')
    const list = await started(tabs.open())
    const root = await mountList(list)
    const notice = (area: HTMLElement): HTMLElement | null => queryByRole(area, 'button', { name: 'Als Datei sichern' })
    expect(within(root).queryByRole('button', { name: 'Hinweis schließen' })).toBeNull()
    fireEvent.click(notice(root) as HTMLElement)
    fireEvent.click(within(root).getByRole('button', { name: 'Hinweis schließen' }))
    await settle()
    expect(notice(root)).toBeNull()
    expect(root.contains(document.activeElement)).toBe(true)
    expect([...tabs.storage.data.values()]).toContain('{kaputt')
    const later = await mountList(await started(tabs.open()))
    expect(notice(later)).toBeNull()
  })

  it('verlangt erneutes Sichern, sobald ein weiterer beschädigter Eintrag hinzukommt', async () => {
    const tabs = browserTabs()
    tabs.storage.setItem(KEY, '{kaputt')
    const list = await started(tabs.open())
    const root = await mountList(list)
    const close = (): HTMLElement | null => queryByRole(root, 'button', { name: 'Hinweis schließen' })
    const save = getByRole(root, 'button', { name: 'Als Datei sichern' })
    fireEvent.click(save)
    close()?.focus()
    tabs.storage.setItem(KEY.replace(/a$/, 'b'), '{auch kaputt')
    await list.refresh()
    expect(list.getState().setAside).toHaveLength(2)
    expect(close()).toBeNull()
    expect(document.activeElement).toBe(save)
    fireEvent.click(save)
    fireEvent.click(close() as HTMLElement)
    await settle()
    expect(list.getState().setAside.every(({ dismissed }) => dismissed)).toBe(true)
  })
})
