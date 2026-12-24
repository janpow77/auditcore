import { describe, expect, it } from 'vitest'
import { createMemoryBackend } from '../src/memoryStore'
import { parseEntry } from '../src/model'
import { readLegacy } from '../src/legacy'
import { previewImport } from '../src/transfer'
import { entry, NOW, started } from './helpers'

const file = (entries: unknown, extra: object = {}): string => JSON.stringify({ format: 'auditcore-bookmarks', version: 1, app: 'test', entries, ...extra })

describe('Import', () => {
  it('liest den eigenen Export vollständig zurück', async () => {
    const source = await started(createMemoryBackend([entry('a', { kind: 'Wohnung', details: [{ label: 'Zimmer', value: '3' }], unavailableSince: '2026-05-01', note: 'Ünïcode "x"\nneu', deadline: '2026-06-01T12:00:00+02:00' }), entry('b')]).connect())
    const backend = createMemoryBackend()
    const list = await started(backend.connect())
    const check = list.previewImport(`\uFEFF${source.exportJson()}`)
    if (!check.ok) throw new Error(check.reason)
    expect(check.preview).toMatchObject({ added: [{ id: 'a' }, { id: 'b' }], skipped: [], canReplace: true })
    expect(backend.entries()).toEqual([])
    expect(await list.applyImport(check.preview, 'new')).toEqual({ added: 2, replaced: 0, failed: 0, code: null })
    expect(backend.entries()).toEqual([...source.getState().entries])
  })

  it.each([
    ['kein json', 'not-json'],
    ['[]', 'wrong-format'],
    ['null', 'wrong-format'],
    [file([], { format: 'x' }), 'wrong-format'],
    [file({}), 'wrong-format'],
    [file([], { version: 2 }), 'newer'],
    [file([], { app: 'fremd' }), 'other-app'],
    [file(Array(20_001).fill(0)), 'too-many'],
    [' '.repeat(20 * 1024 * 1024 + 1), 'too-large'],
  ])('lehnt eine unpassende Datei ab (%#: %s)', (text, reason) => {
    expect(previewImport(text, 'test', [])).toEqual({ ok: false, reason })
  })

  it('trennt neu, vorhanden, abweichend und ausgelassen und sperrt dann das Ersetzen', async () => {
    const backend = createMemoryBackend([entry('gleich'), entry('anders', { note: 'hier' })])
    const list = await started(backend.connect())
    const check = list.previewImport(
      file([
        entry('neu'),
        entry('gleich', { updatedAt: '2026-01-01T00:00:00Z' }),
        entry('anders', { note: 'Datei' }),
        entry('neu'),
        { ...entry('x'), url: 'javascript:alert(1)' },
        { ...entry('y'), note: 'n'.repeat(10_001) },
        { ...entry('z'), title: 7 },
        { ...entry('f'), deadline: '2026-02-30' },
        null,
      ]),
    )
    if (!check.ok) throw new Error(check.reason)
    const { preview } = check
    expect(preview.added.map(({ id }) => id)).toEqual(['neu'])
    expect(preview.unchanged.map(({ id }) => id)).toEqual(['gleich'])
    expect(preview.differing).toMatchObject([{ current: { note: 'hier' }, incoming: { note: 'Datei' } }])
    expect(preview.skipped.map(({ position, reason }) => [position, reason])).toEqual([
      [4, 'duplicate'],
      [5, 'url'],
      [6, 'note'],
      [7, 'title'],
      [8, 'deadline'],
      [9, 'entry'],
    ])
    await expect(list.applyImport(preview, 'replace')).rejects.toThrow(/vollständig/)
    await list.applyImport(preview, 'new')
    expect(backend.entries().map(({ id, note }) => [id, note])).toEqual([['gleich', ''], ['anders', 'hier'], ['neu', '']])
  })

  it('wertet andere Eckdaten und eine andere Kennzeichnung als Abweichung', () => {
    const details = [{ label: 'Zimmer', value: '3' }]
    const existing = [entry('a', { details }), entry('b'), entry('c', { details })]
    const check = previewImport(file([entry('a', { details: [{ label: 'Zimmer', value: '4' }] }), entry('b', { unavailableSince: '2026-05-01' }), entry('c', { details })]), 'test', existing)
    if (!check.ok) throw new Error(check.reason)
    expect(check.preview.differing.map(({ incoming }) => incoming.id)).toEqual(['a', 'b'])
    expect(check.preview.unchanged.map(({ id }) => id)).toEqual(['c'])
  })

  it('ersetzt Abweichendes nur, solange der Bestand der Vorschau entspricht', async () => {
    const backend = createMemoryBackend([entry('a', { note: 'alt' }), entry('b', { note: 'alt' })])
    const list = await started(backend.connect())
    const check = list.previewImport(file([entry('a', { note: 'Datei' }), entry('b', { note: 'Datei' })]))
    if (!check.ok) throw new Error(check.reason)
    list.setNote('b', 'inzwischen')
    expect(await list.applyImport(check.preview, 'replace')).toEqual({ added: 0, replaced: 1, failed: 1, code: 'changed' })
    expect(list.getState().entries.map(({ note }) => note)).toEqual(['Datei', 'inzwischen'])
  })

  it('meldet nicht Übernommenes und lässt keine halben Einträge zurück', async () => {
    const backend = createMemoryBackend()
    const list = await started(backend.connect())
    const check = list.previewImport(file([entry('a'), entry('b')]))
    if (!check.ok) throw new Error(check.reason)
    backend.failWrites('full')
    expect(await list.applyImport(check.preview, 'new')).toEqual({ added: 0, replaced: 0, failed: 2, code: 'full' })
    expect(list.getState().entries).toEqual([])
  })

  it('übernimmt keine fremden Felder und keine Fassungsnummer', () => {
    const text = file([]).replace('[]', `[${JSON.stringify(entry('a', { version: Number.MAX_SAFE_INTEGER })).replace('{', '{"__proto__":{"x":1},"extra":1,')}]`)
    const check = previewImport(text, 'test', [])
    if (!check.ok) throw new Error(check.reason)
    expect(check.preview.added).toStrictEqual([entry('a', { version: 0 })])
    expect(({} as Record<string, unknown>).x).toBeUndefined()
  })
})

describe('Übernahme einer älteren Liste', () => {
  it('liest alten Text, ohne zu werfen', () => {
    const boom = (): never => {
      throw new Error('unerwarteter Aufbau')
    }
    expect(readLegacy(null)).toEqual({ ok: true, items: [] })
    expect(readLegacy('[1]')).toEqual({ ok: true, items: [1] })
    expect(readLegacy('{"liste":[1]}', (data) => (data as { liste: unknown }).liste)).toEqual({ ok: true, items: [1] })
    expect(readLegacy('{kaputt')).toEqual({ ok: false, reason: 'not-json' })
    expect(readLegacy('{}')).toEqual({ ok: false, reason: 'wrong-format' })
    expect(readLegacy('null', boom)).toEqual({ ok: false, reason: 'wrong-format' })
  })

  it('ordnet alte Kennungen heutigen zu und meldet Zusammengefallenes', async () => {
    const list = await started(createMemoryBackend([entry('neu-2')]).connect())
    const convert = (id: string) => ({ id, title: `Alt ${id}`, url: 'https://example.org/', source: '' })
    const ids: Record<string, string> = { a: 'neu-1', b: 'neu-1', c: 'neu-2' }
    const preview = list.previewLegacy(['a', 'b', 'c', 'd'], convert, { mapId: (id) => ids[id] })
    expect(preview.added.map(({ id }) => id)).toEqual(['neu-1', 'd'])
    expect(preview.skipped).toEqual([{ position: 2, title: 'Alt b', reason: 'duplicate' }])
    expect(preview.differing.map(({ current }) => current.id)).toEqual(['neu-2'])
  })

  it('rechnet um, ergänzt Fehlendes, ist wiederholbar und lässt den alten Bestand liegen', async () => {
    const old = Object.freeze([Object.freeze({ key: '1', name: 'Alt', link: 'https://example.org/1' }), Object.freeze({ key: '2', name: 'Ohne Adresse', link: '' }), Object.freeze({ key: '', name: 'wirft', link: '' })])
    const convert = (item: (typeof old)[number]) => {
      if (!item.key) throw new Error('unlesbar')
      return { id: `alt-${item.key}`, title: item.name, url: item.link, source: '' }
    }
    const list = await started(createMemoryBackend().connect())
    const preview = list.previewLegacy(old, convert)
    expect(preview.skipped.map(({ reason }) => reason)).toEqual(['url', 'conversion'])
    await list.applyImport(preview, 'new')
    expect(list.get('alt-1')).toMatchObject({ status: 'interested', note: '', createdAt: NOW.toISOString() })
    list.setNote('alt-1', 'eigene Notiz')
    const again = list.previewLegacy(old, convert)
    expect(again).toMatchObject({ added: [], canReplace: false })
    expect(list.get('alt-1')?.note).toBe('eigene Notiz')
  })
})

describe('Prüfung eines Eintrags', () => {
  it.each([
    [{ id: ' ' }, 'id'],
    [{ id: 'x'.repeat(301) }, 'id'],
    [{ createdAt: 'gestern' }, 'createdAt'],
    [{ updatedAt: '2026-05-04' }, 'updatedAt'],
    [{ version: -1 }, 'version'],
    [{ status: '' }, 'status'],
    [{ source: undefined }, 'source'],
    [{ kind: ' ' }, 'kind'],
    [{ kind: 'x'.repeat(101) }, 'kind'],
    [{ details: 'Text' }, 'details'],
    [{ details: [null] }, 'details'],
    [{ details: [{ label: 'a', value: 3 }] }, 'details'],
    [{ details: [{ label: ' ', value: 'x' }] }, 'details'],
    [{ details: [{ label: 'x'.repeat(101), value: 'x' }] }, 'details'],
    [{ details: [{ label: 'a', value: 'x'.repeat(501) }] }, 'details'],
    [{ details: [{ label: 'a', value: '1' }, { label: 'a', value: '2' }] }, 'details'],
    [{ details: Array.from({ length: 13 }, (_, index) => ({ label: String(index), value: 'x' })) }, 'details'],
    [{ unavailableSince: '2026-02-30' }, 'unavailableSince'],
    [{ unavailableSince: '2026-05-04T10:00:00Z' }, 'unavailableSince'],
    [{ deadline: '2026-06-01T12:00' }, 'deadline'],
  ])('%j → %s', (patch, field) => {
    expect(parseEntry({ ...entry('a'), ...patch })).toEqual({ ok: false, field })
  })
})
