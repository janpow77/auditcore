import { describe, expect, it } from 'vitest'
import { detectDecimal, parseDecimal, parseDecimalResult, parseDecimalString, parseNumber, parseTable } from '../src'

describe('parseDecimal', () => {
  it('liefert Zahl oder Dezimal-String', () => {
    expect(parseDecimal('1.234,56')).toBe(1234.56)
    expect(parseDecimalString('12.345.678,90')).toBe('12345678.90')
    expect(parseDecimalString('1.234,56', { mode: 'de' })).toBe('1234.56')
    expect(parseDecimalString('1,234.56', { mode: 'en' })).toBe('1234.56')
    expect(parseDecimal('abc')).toBeNull()
    expect(parseDecimal(null)).toBeNull()
  })

  it('nennt den Ablehnungsgrund', () => {
    expect(parseDecimalResult('1.5')).toEqual({ ok: false, reason: 'ambiguous' })
    expect(parseDecimalResult(' € ')).toEqual({ ok: false, reason: 'empty' })
    expect(parseDecimalResult('12a')).toEqual({ ok: false, reason: 'invalid' })
    expect(parseDecimalResult('-5', { allowNegative: false })).toEqual({ ok: false, reason: 'negative' })
    expect(parseDecimalResult(undefined)).toEqual({ ok: false, reason: 'empty' })
  })

  it('beachtet Optionen', () => {
    expect(parseDecimalString('1,2345', { maxFractionDigits: 4 })).toBe('1.2345')
    expect(parseDecimalString('0,5 %')).toBeNull()
    expect(parseDecimalString('5 €', { stripCurrency: false })).toBeNull()
    expect(parseDecimalString('1234.5678', { mode: 'auto' })).toBe('1234.5678')
    expect(parseDecimalString('1.234.567', { mode: 'auto' })).toBe('1234567')
    expect(parseDecimalString('1,234,567', { mode: 'auto' })).toBe('1234567')
    expect(parseDecimalString('12 345.5', { mode: 'en' })).toBe('12345.5')
  })
})

describe('Tabellen-Einlesen (aus @auditcore/ui tabular, unverändert)', () => {
  it('liest Zellen mit ausdrücklichem Dezimaltrenner', () => {
    expect(parseNumber('1.234,56', ',')).toBe(1234.56)
    expect(parseNumber('(12,5)', ',')).toBe(-12.5)
    expect(parseNumber('', ',')).toBeNull()
    expect(parseNumber('abc', ',')).toBeUndefined()
    expect(detectDecimal(['1.234,5'], ';')).toBe(',')
    const table = parseTable('a;b\n1;2\n', true)
    expect(table.header).toEqual(['a', 'b'])
    expect(table.rows).toEqual([['1', '2']])
  })
})

describe('parseTable bei großen Dateien', () => {
  const big = (rows: number): string => ['Beleg;Betrag;Kostenstelle', ...Array.from({ length: rows }, (_, index) => `B-${index};${index},50;K${index % 7}`)].join('\n')

  it('liest 200 000 Zeilen ohne RangeError', () => {
    const table = parseTable(big(200_000), true)
    expect(table.rows).toHaveLength(200_000)
    expect(table.header).toEqual(['Beleg', 'Betrag', 'Kostenstelle'])
    expect(table.rows[199_999]).toEqual(['B-199999', '199999,50', 'K2'])
    expect(table.totalRows).toBe(200_000)
    expect(table.truncated).toBe(false)
  })

  it('zerlegt mit maxRows nur die ersten Zeilen und meldet die Kürzung', () => {
    const table = parseTable(big(200_000), true, 'Spalte', { maxRows: 5000 })
    expect(table.rows).toHaveLength(5000)
    expect(table.rows[4999]).toEqual(['B-4999', '4999,50', 'K1'])
    expect(table.totalRows).toBe(200_000)
    expect(table.truncated).toBe(true)
  })

  it('bildet die Breite nur aus Kopfzeile und übernommenen Zeilen', () => {
    const text = 'a;b\n1;2\n3;4;5;6'
    expect(parseTable(text, true, 'Spalte', { maxRows: 1 }).header).toEqual(['a', 'b'])
    expect(parseTable(text, true).header).toEqual(['a', 'b', 'Spalte 3', 'Spalte 4'])
    expect(parseTable(text, false, 'Spalte', { maxRows: 2 }).header).toEqual(['Spalte 1', 'Spalte 2'])
  })

  it('ohne Kopfzeile und mit maxRows 0 bestimmt die erste Datenzeile die Breite', () => {
    const table = parseTable('1;2;3\n4;5;6;7', false, 'Spalte', { maxRows: 0 })
    expect(table).toMatchObject({ rows: [], totalRows: 2, truncated: true })
    expect(table.header).toEqual(['Spalte 1', 'Spalte 2', 'Spalte 3'])
    expect(parseTable('1;2\n3;4;5;6', false, 'Spalte', { maxRows: 1 }).header).toEqual(['Spalte 1', 'Spalte 2'])
  })

  it('behandelt Grenzwerte von maxRows', () => {
    expect(parseTable('a\n1\n2', true, 'Spalte', { maxRows: 2 })).toMatchObject({ totalRows: 2, truncated: false })
    expect(parseTable('a\n1\n2', true, 'Spalte', { maxRows: 0 })).toMatchObject({ rows: [], header: ['a'], totalRows: 2, truncated: true })
    expect(parseTable('a\n1\n2', true, 'Spalte', { maxRows: 1.9 }).rows).toEqual([['1']])
    expect(parseTable('a\n1\n2', true, 'Spalte', { maxRows: Number.NaN }).rows).toHaveLength(2)
    expect(parseTable('a\n1\n2', true, 'Spalte', { maxRows: -1 })).toMatchObject({ rows: [['1'], ['2']], totalRows: 2, truncated: false })
    expect(parseTable('a\n1\n2', true, 'Spalte', { maxRows: Number.NEGATIVE_INFINITY }).rows).toHaveLength(2)
    expect(parseTable('a\n1\n2', true, 'Spalte', { maxRows: Number.POSITIVE_INFINITY }).rows).toHaveLength(2)
    expect(parseTable('', true)).toEqual({ delimiter: ';', header: [], rows: [], totalRows: 0, truncated: false })
    expect(parseTable('\ufeff\n\n', false)).toMatchObject({ header: [], rows: [], totalRows: 0 })
  })
})
