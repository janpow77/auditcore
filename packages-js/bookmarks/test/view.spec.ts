import { describe, expect, it } from 'vitest'
import { isOverdue, kindOptions, selectEntries, statusOptions } from '../src/view'
import { DEFAULT_STATUSES } from '../src/statuses'
import { entry } from './helpers'

const entries = [
  entry('ohne', { details: [{ label: 'Lage', value: 'Beispielhausen' }], updatedAt: '2026-05-03T00:00:00.000Z', note: 'Größe prüfen' }),
  entry('spät', { deadline: '2026-07-01', updatedAt: '2026-05-01T00:00:00.000Z', status: 'done' }),
  entry('vorbei', { deadline: '2026-05-01', updatedAt: '2026-04-01T00:00:00.000Z' }),
  entry('früh', { deadline: '2026-06-01T10:00:00Z', updatedAt: '2026-05-02T00:00:00.000Z', status: 'alt' }),
]
const ids = (query: Partial<Parameters<typeof selectEntries>[1]>): string[] => selectEntries(entries, { status: '', search: '', sort: 'deadline', ...query }, new Date('2026-05-04T10:00:00Z')).map(({ id }) => id)

describe('Auswahl', () => {
  it('sortiert nach Frist (abgelaufene und fehlende am Ende) und nach Änderung', () => {
    expect(ids({})).toEqual(['früh', 'spät', 'vorbei', 'ohne'])
    expect(ids({ sort: 'updated' })).toEqual(['ohne', 'früh', 'spät', 'vorbei'])
  })

  it('sucht alle Wörter ohne Rücksicht auf Großschreibung und filtert nach Stand', () => {
    expect(ids({ search: 'GRÖSSE' })).toEqual([])
    expect(ids({ search: 'größe  muster' })).toEqual(['ohne'])
    expect(ids({ status: 'done' })).toEqual(['spät'])
  })

  it('findet Bezeichnung und Wert der Eckdaten', () => {
    expect(ids({ search: 'lage beispielhausen' })).toEqual(['ohne'])
  })

  it('filtert nach Art und kennt Einträge ohne Art', () => {
    const mixed = [entry('a', { kind: 'Wohnung' }), entry('b', { kind: 'Stelle' }), entry('c')]
    const find = (kind?: string | null): string[] => selectEntries(mixed, { status: '', search: '', sort: 'updated', kind }, new Date()).map(({ id }) => id)
    expect(kindOptions(mixed)).toEqual(['Stelle', 'Wohnung', null])
    expect(find('Stelle')).toEqual(['b'])
    expect(find(null)).toEqual(['c'])
    expect(find()).toEqual(['a', 'b', 'c'])
  })

  it('hängt unbekannte Stände an', () => {
    expect(statusOptions(entries, DEFAULT_STATUSES).at(-1)).toEqual({ id: 'alt', label: 'alt', known: false })
  })

  it('zählt den Fristtag noch mit', () => {
    const due = entry('a', { deadline: '2026-06-01' })
    expect(isOverdue(due, new Date(2026, 5, 1, 23, 0))).toBe(false)
    expect(isOverdue(due, new Date(2026, 5, 2, 0, 1))).toBe(true)
  })
})
