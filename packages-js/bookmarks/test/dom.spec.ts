import { fireEvent, getByLabelText, getByRole, queryByRole, within } from '@testing-library/dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Bookmarks } from '../src/types'
import { mountBookmarkButton, type Mounted } from '../src/dom/button'
import { mountBookmarkList, type BookmarkListOptions } from '../src/dom/list'
import { createMemoryBackend } from '../src/memoryStore'
import { messagesDe, messagesEn } from '../src/messages'
import type { BookmarkEntry } from '../src/model'
import { entry, settle, started, target } from './helpers'

let mounted: Mounted[] = []

afterEach(() => {
  mounted.forEach((part) => part.destroy())
  mounted = []
  document.body.replaceChildren()
  vi.useRealTimers()
})

function host(): HTMLElement {
  return document.body.appendChild(document.createElement('div'))
}

async function list(entries: BookmarkEntry[], options: Partial<BookmarkListOptions> = {}): Promise<{ bookmarks: Bookmarks; root: HTMLElement; backend: ReturnType<typeof createMemoryBackend> }> {
  const backend = createMemoryBackend(entries)
  const bookmarks = await started(backend.connect())
  const root = host()
  mounted.push(mountBookmarkList(root, { bookmarks, now: () => new Date(2026, 4, 4), ...options }))
  await settle()
  return { bookmarks, root, backend }
}

const titles = (root: HTMLElement): (string | null)[] => within(root).queryAllByRole('link').map((link) => link.textContent)

describe('Merken-Knopf', () => {
  it('merkt, öffnet Stand und Notiz und bietet nach dem Entfernen Rückgängig an', async () => {
    const backend = createMemoryBackend()
    const bookmarks = await started(backend.connect())
    const root = host()
    mounted.push(mountBookmarkButton(root, { bookmarks, target: target('a') }))
    await settle()
    const main = getByRole(root, 'button', { name: 'Merken: Beispiel a' })
    fireEvent.click(main)
    await settle()
    expect(main.textContent).toBe('Gemerkt: interessant')
    main.focus()
    fireEvent.click(main)
    const dialog = getByRole(document.body, 'dialog', { name: 'Gemerkter Eintrag' })
    fireEvent.change(getByLabelText(dialog, 'Stand von Beispiel a'), { target: { value: 'in-progress' } })
    fireEvent.input(getByLabelText(dialog, 'Notiz zu Beispiel a'), { target: { value: 'anrufen' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Schließen' }))
    await settle()
    expect(backend.entries()[0]).toMatchObject({ status: 'in-progress', note: 'anrufen' })
    expect(document.activeElement).toBe(main)
    fireEvent.click(main)
    fireEvent.click(within(document.body).getByRole('button', { name: 'Entfernen' }))
    await settle()
    expect(queryByRole(document.body, 'dialog')).toBeNull()
    fireEvent.click(getByRole(root, 'button', { name: /rückgängig/ }))
    await settle()
    expect(backend.entries()[0]?.note).toBe('anrufen')
  })

  it('zeigt einen fehlgeschlagenen Schreibzugriff an', async () => {
    const backend = createMemoryBackend()
    backend.failWrites('blocked')
    const bookmarks = await started(backend.connect())
    const root = host()
    mounted.push(mountBookmarkButton(root, { bookmarks, target: target('a') }))
    await settle()
    fireEvent.click(getByRole(root, 'button'))
    await settle()
    expect(getByRole(root, 'alert').textContent).toContain('Nicht gespeichert')
  })
})

describe('Merkliste', () => {
  it('gibt Inhalte nur als Text aus', async () => {
    const evil = '<img src=x onerror="alert(1)">'
    const { root } = await list([entry('a', { title: evil, note: evil, source: evil, status: evil })])
    expect(root.querySelector('img')).toBeNull()
    expect(titles(root)).toEqual([evil])
    expect(root.querySelector('[style]')).toBeNull()
    expect(root.textContent).toContain(`Unbekannter Stand: ${evil}`)
  })

  it('zeigt Eckdaten als Text und die fehlende Quelle mit Datum', async () => {
    const { root, bookmarks } = await list([entry('a', { details: [{ label: 'Zimmer', value: '<b>3</b>' }] })])
    expect(within(root).getByRole('term').textContent).toBe('Zimmer')
    expect(within(root).getByRole('definition').textContent).toBe('<b>3</b>')
    const note = getByLabelText(root, 'Notiz zu Beispiel a')
    note.focus()
    bookmarks.markUnavailable('a', '2026-05-01')
    expect(within(root).getByText('Quelle nicht mehr verfügbar, vermerkt am 01.05.2026').hidden).toBe(false)
    expect(document.activeElement).toBe(note)
    bookmarks.markAvailable('a')
    expect(within(root).queryByText(/Quelle nicht mehr/)).toBeNull()
    expect(titles(root)).toEqual(['Beispiel a'])
  })

  it('zählt die Zeilen der Notiz hoch, wo der Browser das Feld nicht selbst wachsen lässt', async () => {
    vi.stubGlobal('CSS', undefined)
    const { root } = await list([entry('a')])
    const note = getByLabelText(root, 'Notiz zu Beispiel a') as HTMLTextAreaElement
    Object.defineProperties(note, { scrollHeight: { get: () => note.value.split('\n').length * 20 }, clientHeight: { get: () => Number(note.rows) * 20 } })
    fireEvent.input(note, { target: { value: 'eins\nzwei\ndrei\nvier' } })
    expect(Number(note.rows)).toBe(4)
    fireEvent.input(note, { target: { value: 'eins' } })
    expect(Number(note.rows)).toBe(2)
    fireEvent.input(note, { target: { value: '\n'.repeat(80) } })
    expect(Number(note.rows)).toBe(16)
    vi.unstubAllGlobals()
  })

  it('bietet den Filter nach Art nur bei mehreren Arten an', async () => {
    const { root, bookmarks } = await list([entry('a', { kind: 'Wohnung' }), entry('b', { kind: 'Stelle' })])
    const filter = getByLabelText(root, 'Art anzeigen')
    fireEvent.change(filter, { target: { value: 'kind:Stelle' } })
    expect(titles(root)).toEqual(['Beispiel b'])
    bookmarks.remove('b')
    await settle()
    expect(filter.parentElement?.hidden).toBe(true)
    expect(titles(root)).toEqual(['Beispiel a'])
  })

  it('speichert Fristen der angezeigten Einträge, Notizen nur auf Wunsch', async () => {
    const saved: Blob[] = []
    vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => {
      saved.push(blob as Blob)
      return 'blob:x'
    })
    const { root } = await list([entry('a', { deadline: '2026-06-01', note: 'geheim' }), entry('b', { deadline: '2026-06-02', status: 'done' }), entry('c')])
    fireEvent.change(getByLabelText(root, 'Stand anzeigen'), { target: { value: 'interested' } })
    for (const notes of [false, true]) {
      fireEvent.click(getByRole(root, 'button', { name: 'Fristen für den Kalender' }))
      const dialog = getByRole(document.body, 'dialog', { name: 'Fristen als Kalenderdatei' })
      expect((getByRole(dialog, 'checkbox') as HTMLInputElement).checked).toBe(false)
      if (notes) fireEvent.click(getByRole(dialog, 'checkbox'))
      fireEvent.click(getByRole(dialog, 'button', { name: 'Datei speichern' }))
    }
    const [plain, full] = await Promise.all(saved.map((blob) => blob.text()))
    expect(plain?.match(/BEGIN:VEVENT/g)).toHaveLength(1)
    expect(plain).not.toContain('geheim')
    expect(full).toContain('geheim')
    vi.restoreAllMocks()
  })

  it('sucht, filtert, sortiert und setzt zurück', async () => {
    const { root } = await list([entry('a', { deadline: '2026-06-02' }), entry('b', { deadline: '2026-06-01', status: 'done' }), entry('c', { updatedAt: '2026-05-05T00:00:00.000Z', deadline: '2026-05-01' })])
    expect(titles(root)).toEqual(['Beispiel b', 'Beispiel a', 'Beispiel c'])
    expect(root.textContent).toContain('Frist abgelaufen: 01.05.2026')
    fireEvent.change(getByLabelText(root, 'Sortieren nach'), { target: { value: 'updated' } })
    expect(titles(root)[0]).toBe('Beispiel c')
    fireEvent.change(getByLabelText(root, 'Stand anzeigen'), { target: { value: 'done' } })
    expect(titles(root)).toEqual(['Beispiel b'])
    fireEvent.input(getByLabelText(root, /^Suche/), { target: { value: 'nichts' } })
    expect(root.textContent).toContain('Kein Eintrag passt')
    fireEvent.click(getByRole(root, 'button', { name: 'Suche und Filter zurücksetzen' }))
    expect(titles(root)).toHaveLength(3)
  })

  it('lässt die Zeile während der Bearbeitung stehen und ordnet erst danach neu', async () => {
    vi.useFakeTimers()
    const { root } = await list([entry('a'), entry('b')])
    fireEvent.change(getByLabelText(root, 'Stand anzeigen'), { target: { value: 'interested' } })
    const select = getByLabelText(root, 'Stand von Beispiel a')
    select.focus()
    fireEvent.change(select, { target: { value: 'done' } })
    await settle()
    expect(document.activeElement).toBe(select)
    expect(titles(root)).toHaveLength(2)
    getByLabelText(root, /^Suche/).focus()
    await vi.advanceTimersByTimeAsync(400)
    expect(titles(root)).toEqual(['Beispiel b'])
  })

  it('führt den Fokus nach Entfernen und Rückgängig weiter', async () => {
    const { root, backend } = await list([entry('a'), entry('b')])
    const remove = getByRole(root, 'button', { name: 'Entfernen: Beispiel a' })
    remove.focus()
    fireEvent.click(remove)
    await settle()
    const undo = getByRole(root, 'button', { name: 'Entfernen rückgängig machen: Beispiel a' })
    expect(document.activeElement).toBe(undo)
    fireEvent.click(undo)
    await settle()
    expect(document.activeElement?.textContent).toBe('Beispiel a')
    expect(backend.entries()).toHaveLength(2)
  })

  it('zeigt lange Listen in Abschnitten vollständig', async () => {
    const { root } = await list(Array.from({ length: 120 }, (_, index) => entry(String(index))))
    expect(titles(root)).toHaveLength(50)
    fireEvent.click(getByRole(root, 'button', { name: 'Weitere 50 anzeigen' }))
    fireEvent.click(getByRole(root, 'button', { name: 'Weitere 20 anzeigen' }))
    expect(titles(root)).toHaveLength(120)
  })

  it('zeigt den Konflikt mit beiden Fassungen und lässt wählen', async () => {
    const { root, bookmarks, backend } = await list([entry('a')])
    const other = backend.connect()
    fireEvent.input(getByLabelText(root, 'Notiz zu Beispiel a'), { target: { value: 'meine' } })
    await other.save(entry('a', { note: 'andere' }), 1)
    await settle()
    expect(root.textContent).toContain('Notiz: andere')
    fireEvent.click(getByRole(root, 'button', { name: 'Andere Fassung übernehmen' }))
    expect(bookmarks.get('a')?.note).toBe('andere')
    expect(queryByRole(root, 'button', { name: 'Meine Fassung behalten' })).toBeNull()
  })

  it('prüft eine Importdatei und übernimmt erst nach Bestätigung', async () => {
    const { root, backend } = await list([entry('a', { note: 'hier' })])
    const source = await started(createMemoryBackend([entry('a', { note: 'Datei' }), entry('b')]).connect())
    const input = root.querySelector<HTMLInputElement>('input[type=file]')
    if (!input) throw new Error('Dateifeld fehlt')
    const choose = async (text: string): Promise<void> => {
      Object.defineProperty(input, 'files', { configurable: true, value: [new File([text], 'liste.json')] })
      fireEvent.change(input)
      await new Promise((resolve) => setTimeout(resolve, 20))
    }
    await choose('{')
    expect(root.textContent).toContain('kein gültiges JSON')
    await choose(source.exportJson())
    const dialog = getByRole(document.body, 'dialog', { name: 'Import prüfen' })
    expect(dialog.textContent).toContain('Neu: 1')
    expect(dialog.textContent).toContain('Notiz: hier „hier“, in der Datei „Datei“')
    expect(backend.entries()).toHaveLength(1)
    fireEvent.click(within(dialog).getByRole('button', { name: /abweichende ersetzen \(2\)/ }))
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(root.textContent).toContain('Übernommen: 1 neu, 1 ersetzt.')
    expect(backend.entries().map(({ note }) => note)).toEqual(['Datei', ''])
  })

  it('spricht Englisch und nimmt eigene Texte an', async () => {
    const { root } = await list([], { locale: 'en', messages: { empty: 'No flats yet.' } })
    expect(root.textContent).toContain('No flats yet.')
    expect(getByRole(root, 'button', { name: 'Export' })).toBeDefined()
    const placeholders = (text: string): string[] => (text.match(/\{\w+\}/g) ?? []).sort()
    for (const key of Object.keys(messagesDe) as (keyof typeof messagesDe)[]) expect(placeholders(messagesEn[key]), key).toEqual(placeholders(messagesDe[key]))
  })
})
