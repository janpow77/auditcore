/**
 * Eingabe am Feld: kurze Meldungen ohne Zellbezug, Prüfung der Prozentspanne,
 * deutsches Zahlenformat im Feld und die Kennzeichen „freiwillig“ und „Vorgabe“.
 */
import { describe, expect, it } from 'vitest'
import { formatFieldInput, parseFieldInput } from '../src/format/numbers'
import { createTranslate } from '../src/i18n/messages'
import { defaultInputs } from '../src/model/definition'
import { createContext } from '../src/model/sheet'
import { sheet } from '../src/sheets/03_MUS_1Z/index'
import { checkFieldInput, inputErrorText } from '../src/view/inputError'
import { buildSections } from '../src/view/sheetView'

const t = createTranslate()
const en = createTranslate(undefined, 'en')
const percent = { type: 'percent' } as const
const amount = { type: 'amount' } as const
const integer = { type: 'integer' } as const

describe('Validierungsmeldungen', () => {
  it('nach dem Feldtyp, kurz und ohne Zellbezug', () => {
    expect(inputErrorText(percent, 'invalid', t)).toBe('Bitte eine Zahl zwischen 0 und 100 eingeben.')
    expect(inputErrorText(amount, 'invalid', t)).toBe('Bitte einen Betrag eingeben, z. B. 1.250,00.')
    expect(inputErrorText(integer, 'invalid', t)).toBe('Bitte eine ganze Zahl eingeben.')
    expect(inputErrorText({ type: 'decimal' }, 'invalid', t)).toBe('Bitte eine Zahl eingeben.')
    for (const reason of ['invalid', 'ambiguous', 'negative', 'integer', 'cents', 'decimals'] as const) {
      const text = inputErrorText(amount, reason, t)
      expect(text).not.toMatch(/\b[A-Z]{1,2}\d+\b/)
      expect(text.length).toBeLessThan(90)
    }
  })

  it('nach dem Grund der Ablehnung', () => {
    expect(inputErrorText(amount, 'cents', t)).toBe('Bitte höchstens zwei Nachkommastellen eingeben.')
    expect(inputErrorText(amount, 'negative', t)).toBe('Bitte keinen negativen Wert eingeben.')
    expect(inputErrorText(percent, 'decimals', t)).toContain('10')
    expect(inputErrorText(percent, 'invalid', en)).toBe('Please enter a number between 0 and 100.')
  })

  it('Prozentfelder: 0 bis 100 %, sonst die Meldung am Feld', () => {
    expect(checkFieldInput(percent, '2', t)).toEqual({ ok: true, value: 0.02 })
    expect(checkFieldInput(percent, '100', t)).toEqual({ ok: true, value: 1 })
    expect(checkFieldInput(percent, '150', t)).toEqual({ ok: false, message: 'Bitte eine Zahl zwischen 0 und 100 eingeben.' })
    expect(checkFieldInput(percent, 'abc', t)).toEqual({ ok: false, message: 'Bitte eine Zahl zwischen 0 und 100 eingeben.' })
    expect(checkFieldInput(percent, '', t)).toEqual({ ok: true, value: null })
    // Beträge über 100 bleiben selbstverständlich gültig.
    expect(checkFieldInput(amount, '48.500.000', t)).toEqual({ ok: true, value: 48500000 })
    expect(checkFieldInput(amount, '1,234', t)).toMatchObject({ ok: false })
  })
})

describe('Zahlformatierung im Feld', () => {
  it('Tausendertrenner und Dezimalkomma nach dem Verlassen des Felds', () => {
    expect(formatFieldInput(amount, 48500000)).toBe('48.500.000,00')
    expect(formatFieldInput(amount, 1234.5)).toBe('1.234,50')
    expect(formatFieldInput(integer, 12000)).toBe('12.000')
    expect(formatFieldInput(percent, 0.02)).toBe('2')
    expect(formatFieldInput(percent, 0.0301)).toBe('3,01')
    expect(formatFieldInput({ type: 'decimal' }, 0.0301)).toBe('0,0301')
    expect(formatFieldInput(amount, null)).toBe('')
  })

  it('eingegeben wird, wie es dasteht: mit oder ohne Trenner, mit Einheit', () => {
    expect(parseFieldInput(amount, '48.500.000,00 €')).toEqual({ ok: true, value: 48500000 })
    expect(parseFieldInput(amount, '48500000')).toEqual({ ok: true, value: 48500000 })
    expect(parseFieldInput(integer, '1.200')).toEqual({ ok: true, value: 1200 })
    expect(parseFieldInput(percent, '2 %')).toEqual({ ok: true, value: 0.02 })
    // Rundlauf: formatierter Text liest sich wieder als derselbe Wert.
    for (const [field, value] of [[amount, 116140.25], [integer, 420], [percent, 0.007]] as const) {
      expect(parseFieldInput(field, formatFieldInput(field, value))).toEqual({ ok: true, value })
    }
  })
})

describe('Pflichtangaben und Vorgaben', () => {
  const rows = (inputs = defaultInputs(sheet.definition)) => buildSections(sheet, inputs, sheet.compute(inputs, createContext()), createContext(), t).flatMap((section) => [...section.rows])

  it('freiwillige Angaben sind gekennzeichnet, Pflichtangaben nicht', () => {
    const all = rows()
    expect(all.find((row) => row.cell === 'C7')).toMatchObject({ optional: false })
    // Hochwertige Einheiten und systembedingte Fehler: leer heißt „gibt es nicht“.
    expect(all.filter((row) => row.optional).map((row) => row.cell)).toContain('C37')
    expect(all.filter((row) => row.kind === 'formula' || row.kind === 'result').every((row) => !row.optional)).toBe(true)
  })

  it('Vorgabe der Vorlage mit Einheit, als solche erkennbar, solange sie nicht geändert ist', () => {
    expect(rows().find((row) => row.cell === 'C14')).toMatchObject({ defaultText: '2 %', isDefault: true })
    expect(rows({ ...defaultInputs(sheet.definition), C14: 0.015 }).find((row) => row.cell === 'C14')).toMatchObject({ defaultText: '2 %', isDefault: false })
    expect(rows().find((row) => row.cell === 'C7')).toMatchObject({ defaultText: '', isDefault: false })
  })
})
