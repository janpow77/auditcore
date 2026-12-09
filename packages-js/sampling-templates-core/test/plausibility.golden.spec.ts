/**
 * Unplausible Eingaben der Golden-Fälle: Die Webfassung (`model/plausibility.ts`)
 * erkennt genau die Eingaben, die `scripts/delvo_plausibility.py` unabhängig
 * nach den Regeln der Vorlage ermittelt (`test/golden-delvo`, Feld `implausible`).
 */
import { describe, expect, it } from 'vitest'
import { caseImplausible, goldenFiles, readGoldenFile, selectedSheets } from './golden'

describe.each(selectedSheets().map((sheet) => [sheet.id, sheet] as const))('Plausibilität %s', (_, sheet) => {
  for (const file of goldenFiles(sheet.id)) {
    it(`${file}: dieselben unplausiblen Eingaben wie die unabhängige Nachrechnung`, () => {
      const differing = readGoldenFile(file).flatMap((golden, position) => {
        const actual = caseImplausible(sheet, golden)
        const expected = golden.delvo?.implausible ?? {}
        return JSON.stringify(Object.entries(actual).sort()) === JSON.stringify(Object.entries(expected).sort()) ? [] : [{ position, name: golden.name, actual, expected }]
      })
      expect(differing).toEqual([])
    }, 600000)
  }
})
