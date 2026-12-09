/**
 * Anzeige unplausibler Eingaben (`model/plausibility.ts`): Sie zählen wie nicht
 * lesbare Eingaben als ungültig; Ergebnisspalte, Zellen und Prüfhinweise nennen
 * zusätzlich die verletzte Regel.
 */
import type { MessageKey, Translate } from '../i18n/messages'
import type { Implausibility, PlausibilityRule } from '../model/plausibility'
import type { AvailableSheet } from '../model/sheet'
import type { CellAddress } from '../model/types'
import { inputName } from './limits'

const RULE_TEXT: Readonly<Record<PlausibilityRule, MessageKey>> = {
  negative: 'implausibleNegative',
  notPositive: 'implausibleNotPositive',
  notInteger: 'implausibleNotInteger',
  aboveHundredPercent: 'implausibleAboveHundredPercent',
  aboveBookValue: 'implausibleAboveBookValue',
  aboveUnits: 'implausibleAboveUnits',
  abovePopulation: 'implausibleAbovePopulation',
  notInList: 'implausibleNotInList',
}

/** Verletzte Regel als Text, mit der Vergleichsgröße. */
export function implausibleReason(sheet: AvailableSheet, entry: Implausibility, t: Translate): string {
  return t(RULE_TEXT[entry.rule], { against: entry.against ? inputName(sheet, entry.against) : '' })
}

/** Name einer ungültigen Eingabe für Meldungen; bei einer unplausiblen mit der Regel. */
export function invalidInputName(sheet: AvailableSheet, input: string, implausible: ReadonlyMap<CellAddress, Implausibility>, t: Translate): string {
  const entry = implausible.get(input)
  return entry ? `${inputName(sheet, input)}: ${implausibleReason(sheet, entry, t)}` : inputName(sheet, input)
}

/** Prüfhinweise (Gefahr) zu den unplausiblen Eingaben des Blatts. */
export function implausibleHints(sheet: AvailableSheet, implausible: ReadonlyMap<CellAddress, Implausibility>, t: Translate): { id: string; text: string; tone: 'danger'; source: 'web' }[] {
  return [...implausible].map(([cell, entry]) => ({
    id: `implausible-${cell}`,
    text: t('implausibleHint', { input: inputName(sheet, cell), reason: implausibleReason(sheet, entry, t) }),
    tone: 'danger',
    source: 'web',
  }))
}
