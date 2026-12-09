import { describe, expect, it } from 'vitest'
import { createTranslate } from '../src/i18n/messages'
import { evaluateSheet } from '../src/model/evaluate'
import { TEMPLATE_POLICY } from '../src/model/policy'
import { fieldsOf } from '../src/model/definition'
import { createContext, localizeSheet, type AvailableSheet } from '../src/model/sheet'
import type { CellMap } from '../src/model/types'
import { availableSheets, findAvailableSheet } from '../src/sheets/registry'
import { CAPPED_STATEMENT } from '../src/sheets/20_Druck_KOM/compute'
import { AVERAGE_AT_LEAST_90, AVERAGE_AT_MOST_60, CAPPED_MATERIALITY, UPPER_LIMIT_UNDETERMINED, assessment, checkConfidence } from '../src/sheets/shared/statistical'
import { buildSummary } from '../src/view/summaryView'
import { computeWorkspace, contextFor } from '../src/workspace/compute'
import { emptyWorkspace, type WorkspaceState } from '../src/workspace/types'

/**
 * Plausibilität der Eingaben, Würdigung gegen höchstens 2 %, Würdigung ohne
 * obere Fehlergrenze und Prüfung des Konfidenzniveaus bei mittlerer
 * Zuverlässigkeit, Bezeichnungen ohne doppelten Klammerzusatz (Befunde 1, 2,
 * 4, 7, 8 und 9 der Prüfung vom 23.11.2026).
 */
const t = createTranslate()
const context = createContext()
const nbsp = (text: string): string => text.replaceAll(String.fromCharCode(160), ' ')
const sheetOf = (id: string): AvailableSheet => findAvailableSheet(id)!
const mus = sheetOf('03_MUS_1Z')

function state(method: string, changes: Record<string, CellMap> = {}): WorkspaceState {
  const sheets: Record<string, CellMap> = {}
  for (const id of ['02_Grundgesamtheit', method, '18_GFQ_AnhIII', '20_Druck_KOM']) sheets[id] = { ...sheetOf(id).sample.inputs, ...changes[id] }
  return { ...emptyWorkspace(), activeMethod: method, sheets }
}

describe('Unplausible Eingaben', () => {
  it('Buchwert −5 €: Gesamtfehlerquote offen, Meldung nennt Eingabe und Regel; die Vorlage rechnet weiter', () => {
    const inputs = { ...mus.sample.inputs, C7: -5 }
    const evaluation = evaluateSheet(mus, inputs, context)
    expect(evaluation.implausible.get('C7')).toEqual({ rule: 'negative' })
    expect(evaluation.complete).toBe(false)
    expect(evaluation.cells.C50 ?? null).toBeNull()
    expect(evaluation.cells.C52 ?? null).toBeNull()
    const summary = buildSummary(mus, inputs, evaluation.cells, context, t)
    expect(summary.invalidNote).toContain('darf nicht negativ sein')
    expect(summary.hints.some((hint) => hint.id === 'implausible-C7' && hint.tone === 'danger')).toBe(true)
    const template = evaluateSheet(mus, inputs, createContext({ policy: TEMPLATE_POLICY }))
    expect(template.implausible.size).toBe(0)
    expect(typeof template.cells.C50).toBe('number')
  })

  it('Fehler über dem Buchwert der hochwertigen Einheiten', () => {
    const bookValue = mus.compute(mus.sample.inputs, context).C30 as number
    const evaluation = evaluateSheet(mus, { ...mus.sample.inputs, C37: bookValue + 1 }, context)
    expect(evaluation.implausible.get('C37')).toEqual({ rule: 'aboveBookValue', against: 'C30' })
    expect(evaluation.cells.C50 ?? null).toBeNull()
  })

  it('voraussichtliche Fehlerquote −1 %: Gesamtfehlerquote offen, obwohl die Probewerte denselben Mindestumfang ergeben', () => {
    const inputs = { ...mus.sample.inputs, C17: -0.01 }
    const evaluation = evaluateSheet(mus, inputs, context)
    expect(evaluation.implausible.get('C17')).toEqual({ rule: 'negative' })
    expect(evaluation.cells.C50 ?? null).toBeNull()
    expect(evaluation.cells.C52 ?? null).toBeNull()
    expect(buildSummary(mus, inputs, evaluation.cells, context, t).invalidNote).toContain('darf nicht negativ sein')
  })

  it('Konfidenzniveau außerhalb der Liste: benannte Meldung', () => {
    const inputs = { ...mus.sample.inputs, C10: 0.75 }
    const evaluation = evaluateSheet(mus, inputs, context)
    expect(evaluation.implausible.get('C10')).toEqual({ rule: 'notInList' })
    expect(evaluation.cells.C21 ?? null).toBeNull()
    expect(buildSummary(mus, inputs, evaluation.cells, context, t).invalidNote).toContain('steht nicht in der Auswahlliste der Vorlage')
  })

  it('Umfang der Zufallsstichprobe über der Anzahl der Einheiten (Blatt 13)', () => {
    const sheet = sheetOf('13_NS_GW')
    const population = sheet.compute(sheet.sample.inputs, context).C8 as number
    const evaluation = evaluateSheet(sheet, { ...sheet.sample.inputs, C13: population + 1 }, context)
    expect(evaluation.implausible.get('C13')).toEqual({ rule: 'abovePopulation', against: 'C8' })
  })

  it('Blatt 18 rechnet ein offenes Methodenblatt nicht als 0', () => {
    const work = state('03_MUS_1Z', { '03_MUS_1Z': { C7: -5 } })
    const all = computeWorkspace(work)
    const annex = sheetOf('18_GFQ_AnhIII')
    const evaluation = evaluateSheet(annex, work.sheets['18_GFQ_AnhIII'] as CellMap, contextFor(annex.id, work, all))
    expect(evaluation.cells.C26 ?? null).toBeNull()
    expect(evaluation.cells.C30 ?? null).toBeNull()
  })
})

describe('Würdigung gegen höchstens 2 %', () => {
  it('Schwelle 5 %: gewürdigt gegen 2 % mit Zusatz, Skala bei 2 %', () => {
    const inputs = { ...mus.sample.inputs, C14: 0.05 }
    const evaluation = evaluateSheet(mus, inputs, context)
    expect(evaluation.cells.C52).toBe(`${assessment(evaluation.cells.C50, evaluation.cells.C51, 0.02)}${CAPPED_MATERIALITY}`)
    expect(assessment(0.03, 0.04, 0.05)).toBe(`✖ Gesamtfehlerquote über der Signifikanzschwelle${CAPPED_MATERIALITY}`)
    const summary = buildSummary(mus, inputs, evaluation.cells, context, t)
    expect(nbsp(summary.gauge?.thresholdLabel ?? '')).toContain('2,000 %')
  })

  it('Blatt 20: Satz zur Würdigung gegen 2 %, wenn in Blatt 18 eine Schwelle über 2 % steht', () => {
    const work = state('03_MUS_1Z', { '18_GFQ_AnhIII': { C29: 0.05 } })
    const all = computeWorkspace(work)
    const rate = all['18_GFQ_AnhIII']?.C26 as number
    expect(all['20_Druck_KOM']?.A37).toBe(rate > 0.02 ? CAPPED_STATEMENT.above : CAPPED_STATEMENT.below)
  })

  it('ohne obere Fehlergrenze kein „über der Schwelle“', () => {
    expect(assessment(0.01, null, 0.02)).toBe(UPPER_LIMIT_UNDETERMINED)
    expect(assessment(0.01, '', 0.02)).toBe(UPPER_LIMIT_UNDETERMINED)
    expect(assessment(0.03, null, 0.02)).toBe('✖ Gesamtfehlerquote über der Signifikanzschwelle')
  })
})

describe('Konfidenzniveau bei mittlerer Zuverlässigkeit', () => {
  it('90 % und 95 % ✔, 70 % zwischen den Eckwerten, 60 % ⚠', () => {
    expect(checkConfidence('mittel', 0.9)).toBe(AVERAGE_AT_LEAST_90)
    expect(checkConfidence('mittel', 0.95)).toBe(AVERAGE_AT_LEAST_90)
    expect(checkConfidence('mittel', 0.7)).toBe('✔ mittel: Wert zwischen den Eckwerten')
    expect(checkConfidence('mittel', 0.6)).toBe(AVERAGE_AT_MOST_60)
    expect(AVERAGE_AT_MOST_60).toContain('unter dem Niveau für mittlere Zuverlässigkeit')
  })
})

describe('Bezeichnungen', () => {
  // Erläuterung plus Kurzzeichen („… (positive Einheiten) (BV)“) ist gewollt; zwei Quotienten-Kurzzeichen hintereinander nicht.
  it('kein doppeltes Kurzzeichen wie „(BV3/n3) (BV/n)“, deutsch und englisch', () => {
    const doubled: string[] = []
    for (const sheet of availableSheets()) {
      for (const localized of [sheet, localizeSheet(sheet, 'en')]) {
        for (const field of fieldsOf(localized.definition)) if (/\([^()\s]*\/[^()\s]*\) \([^()\s]*\/[^()\s]*\)/.test(field.label ?? '')) doubled.push(`${sheet.id} ${field.cell}: ${field.label}`)
      }
    }
    expect(doubled).toEqual([])
  })
})
