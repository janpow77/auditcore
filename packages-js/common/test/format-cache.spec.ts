import { afterEach, describe, expect, it } from 'vitest'
import {
  formatBytes,
  formatDate,
  formatDuration,
  formatEur,
  formatEurCompact,
  formatNumber,
  formatPercent,
  formatRelativeTime,
  intlFormatNumber,
  intlFormatPercent,
  toIsoDate,
} from '../src'
import { numberFormat } from '../src/format/cache'

const OriginalNumberFormat = Intl.NumberFormat
const OriginalDateTimeFormat = Intl.DateTimeFormat

/** Zählt `new Intl.NumberFormat`/`new Intl.DateTimeFormat`, ohne das Verhalten zu ändern. */
function countConstructions(): { numbers: number; dates: number } {
  const counter = { numbers: 0, dates: 0 }
  Intl.NumberFormat = new Proxy(OriginalNumberFormat, {
    construct(target, args: ConstructorParameters<typeof Intl.NumberFormat>) {
      counter.numbers += 1
      return Reflect.construct(target, args) as object
    },
  })
  Intl.DateTimeFormat = new Proxy(OriginalDateTimeFormat, {
    construct(target, args: ConstructorParameters<typeof Intl.DateTimeFormat>) {
      counter.dates += 1
      return Reflect.construct(target, args) as object
    },
  })
  return counter
}

afterEach(() => {
  Intl.NumberFormat = OriginalNumberFormat
  Intl.DateTimeFormat = OriginalDateTimeFormat
})

describe('Zwischenspeicher der Intl-Formatierer', () => {
  it('legt je Sprache und Optionen nur einen Formatierer an', () => {
    const counter = countConstructions()
    for (let index = 0; index < 5000; index += 1) {
      formatNumber(index * 1.5, { locale: 'en', digits: 3 })
      formatPercent(index / 5000, { locale: 'en', digits: 2 })
      formatEur(index * 10.005, { locale: 'en', cents: false })
      formatDate('2026-12-22T10:00:00Z', { locale: 'en' })
    }
    expect(counter.numbers).toBeLessThanOrEqual(3)
    expect(counter.dates).toBeLessThanOrEqual(1)
  })

  it('liefert dieselben Ausgaben wie ein neu angelegter Formatierer', () => {
    const values = [0, -0, 1, -1, 0.5, 1.005, -1234.5678, 2.675, 1e21, -0.0049, 1234567.891]
    for (const locale of ['de', 'en'] as const) {
      const tag = locale === 'de' ? 'de-DE' : 'en-GB'
      for (const value of values) {
        const fresh = new OriginalNumberFormat(tag, { minimumFractionDigits: 0, maximumFractionDigits: 2, useGrouping: true })
        expect(formatNumber(value, { locale })).toBe(fresh.format(value))
        const percent = new OriginalNumberFormat(tag, { style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1 })
        expect(formatPercent(value, { locale, digits: 1 })).toBe(percent.format(value))
        expect(intlFormatNumber(value, locale, { maximumFractionDigits: 4 })).toBe(new OriginalNumberFormat(tag, { maximumFractionDigits: 4 }).format(value))
        expect(intlFormatPercent(value, locale, 2)).toBe(
          new OriginalNumberFormat(tag, { style: 'percent', minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value),
        )
      }
    }
  })

  it('hält die festgelegten Ausgaben aller Formatierer bei wiederholtem Aufruf', () => {
    for (let round = 0; round < 3; round += 1) {
      expect(formatNumber(-1234.5)).toBe('-1.234,5')
      expect(formatNumber(-1234.5, { locale: 'en' })).toBe('-1,234.5')
      expect(formatPercent(0.125)).toBe('12,5\u00a0%')
      expect(formatEur(-1234.5)).toBe('-1.234,50\u00a0€')
      expect(formatEur(2.675)).toBe('2,68\u00a0€')
      expect(formatEurCompact(1_500_000)).toBe('1,5\u00a0Mio.\u00a0€')
      expect(formatBytes(1536, { locale: 'en' })).toBe('1.5 KB')
      expect(formatDuration(3200)).toBe('3,2 s')
      expect(formatDuration(245000)).toBe('4 min 5 s')
      expect(formatDate('2026-12-22')).toBe('22.12.2026')
      expect(toIsoDate('2026-12-31T23:30:00Z')).toBe('2027-01-01')
      expect(formatRelativeTime(new Date(Date.now() - 86_400_000))).toBe('gestern')
    }
  })

  it('bleibt bei vielen verschiedenen Optionen begrenzt und korrekt', () => {
    for (let digits = 0; digits <= 20; digits += 1) {
      for (const locale of ['de-DE', 'en-GB', 'fr-FR'] as const) {
        for (const grouping of [true, false]) {
          for (const style of ['decimal', 'percent'] as const) {
            const options: Intl.NumberFormatOptions = { maximumFractionDigits: digits, useGrouping: grouping, style }
            expect(numberFormat(locale, options).format(12345.678901)).toBe(new OriginalNumberFormat(locale, options).format(12345.678901))
          }
        }
      }
    }
  })

  it('gibt Fehler ungültiger Optionen weiter, ohne sie zu speichern', () => {
    expect(() => numberFormat('de-DE', { maximumFractionDigits: 101 })).toThrow(RangeError)
    expect(() => numberFormat('de-DE', { maximumFractionDigits: 101 })).toThrow(RangeError)
  })
})
