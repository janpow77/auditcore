/**
 * Beispiel des Rechners (`?example=1`, MUS-Standardansatz, 1 Zeitraum): Die
 * Beispielwerte der Blätter 02, 03, 17, 18 und 20 sind aufeinander abgestimmt.
 * Die Sollwerte sind von Hand nachgerechnet (Anhang II Nr. 1 DelVO (EU) 2023/67).
 */
import { describe, expect, it } from 'vitest'
import { SHEETS, findSheet, type AvailableSheet, type CellMap } from '../src/index'
import { computeWorkspace } from '../src/workspace/compute'

const sheetOf = (id: string): AvailableSheet => findSheet(id as never) as AvailableSheet
const inputsOf = (id: string): CellMap => sheetOf(id).sample.inputs
const units = sheetOf('17_Unterstichprobe').sample.rows ?? []
const state = {
  version: 1,
  activeMethod: '03_MUS_1Z',
  sheets: {
    '02_Grundgesamtheit': inputsOf('02_Grundgesamtheit'),
    '03_MUS_1Z': inputsOf('03_MUS_1Z'),
    '17_Unterstichprobe': [...units],
    '18_GFQ_AnhIII': inputsOf('18_GFQ_AnhIII'),
    '20_Druck_KOM': inputsOf('20_Druck_KOM'),
  },
}
const results = computeWorkspace(state as never, SHEETS) as Record<string, CellMap>
const near = (actual: unknown, expected: number, digits = 2): void => expect(actual as number).toBeCloseTo(expected, digits)

describe('Beispiel: Unterstichproben (Blatt 17)', () => {
  const totals = sheetOf('17_Unterstichprobe').totals!(units, { sheets: {}, parameters: {} } as never)

  it('acht Einheiten, zwei hochwertige und sechs der Zufallsschicht', () => {
    expect(units).toHaveLength(8)
    expect(units.filter((unit) => unit.W5 === 'hochwertige Einheit')).toHaveLength(2)
  })

  it('die Summen sind die Eingaben von Blatt 03 (ΣE_e = C37, Σ E_i/BV_i = C38)', () => {
    near(totals.highValueErrors, 18400)
    near(totals.errorRateSum, 0.62, 10)
    near(totals.errorSum, 144140)
    expect(totals.incomplete).toBe(0)
    expect(inputsOf('03_MUS_1Z')).toMatchObject({ C37: 18400, C38: 0.62 })
  })

  it('die Standardabweichung der Fehlerquoten (C39) folgt aus den sechs Quoten und 82 fehlerfreien Einheiten', () => {
    const rates = [0.2, 0.15, 0.1, 0.08, 0.05, 0.04, ...Array<number>(82).fill(0)]
    const mean = rates.reduce((sum, rate) => sum + rate, 0) / rates.length
    const sd = Math.sqrt(rates.reduce((sum, rate) => sum + (rate - mean) ** 2, 0) / (rates.length - 1))
    near(sd, inputsOf('03_MUS_1Z').C39 as number, 4)
  })
})

describe('Beispiel: Methodenblatt 03 und Blatt 18', () => {
  const m = results['03_MUS_1Z']!
  it('Stichprobenumfang und Auswahlintervall', () => {
    expect(m).toMatchObject({ C21: 92, C29: 4, C32: 88 })
    near(m.C34, 480681.82)
  })
  it('extrapolierter Fehler, Genauigkeit, obere Fehlergrenze und Gesamtfehlerquote', () => {
    near(m.C41, 298022.73)
    near(m.C42, 316422.73)
    near(m.C43, 140612.94)
    near(m.C46, 457035.67)
    near(m.C49, 0.0065242, 7)
    near(m.C51, 0.0094234, 7)
  })
  it('Blatt 18: Fehlerbetrag einschließlich Pauschale der technischen Hilfe', () => near(results['18_GFQ_AnhIII']!.C27, 320989.65))
})

describe('Beispiel: Bericht (Blatt 20)', () => {
  const r = results['20_Druck_KOM']!
  it('die Fehlerfälle sind die Einheiten aus Blatt 17', () => {
    near(r.C28, units.reduce((sum, unit) => sum + (unit.C6 as number), 0))
    near(r.D28, 18400 + 144140)
    near(r.G28, 46400)
  })
  it('Stichprobe, Finanzkorrekturen und Restfehlerquote', () => {
    expect(r).toMatchObject({ F14: 92, G14: 18600000, G41: 116140 })
    near(r.G42, 0.0041395, 7)
    expect(r.G43).toBe(0)
  })
})
