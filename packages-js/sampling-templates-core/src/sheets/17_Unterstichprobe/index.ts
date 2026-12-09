/** Blatt 17_Unterstichprobe: Fehler einer Stichprobeneinheit aus einer Unterstichprobe; in der Webfassung eine Liste von Einheiten. */
import { ge, isNumber, sameText } from '../../excel/index'
import type { SubsampleRole } from '../../model/definition'
import { defineSheet, type SubsampleGroup, type SubsampleNeeds, type SubsampleTotals } from '../../model/sheet'
import type { CellMap, SheetContext } from '../../model/types'
import { compute } from './compute'
import { definition } from './definition'
import { deviations } from './deviations'
import { en } from './texts.en'

/**
 * Erfundene Beispieleinheiten; sie stammen aus keiner Prüfung. Sie sind auf das
 * Beispiel des Methodenblatts 03 abgestimmt: Die Fehler der beiden hochwertigen
 * Einheiten ergeben ΣE_e = 18.400 € (Blatt 03 C37), die Fehlerquoten der sechs
 * Einheiten der Zufallsschicht ergeben Σ E_i/BV_i = 0,62 (C38). Der Bericht
 * (Blatt 20) führt dieselben acht Einheiten als Fehlerfälle.
 */
const unit = (name: string, bookValue: number, units: number, bookValues: number, errors: number, stratum: string): CellMap => ({
  C5: name,
  C6: bookValue,
  C7: units,
  C10: 30,
  C11: bookValues,
  C12: errors,
  W5: stratum,
  W6: 'Variante 1',
})
const HV = 'hochwertige Einheit'
const RS = 'Zufallsschicht'
const rows: readonly CellMap[] = [
  unit('Beispiel-Vorhaben 01', 2150000, 150, 430000, 2580, HV),
  unit('Beispiel-Vorhaben 02', 1380000, 150, 276000, 1100, HV),
  unit('Beispiel-Vorhaben 11', 312000, 120, 78000, 15600, RS),
  unit('Beispiel-Vorhaben 12', 268000, 120, 67000, 10050, RS),
  unit('Beispiel-Vorhaben 13', 195000, 110, 52000, 5200, RS),
  unit('Beispiel-Vorhaben 14', 150000, 100, 45000, 3600, RS),
  unit('Beispiel-Vorhaben 15', 124000, 100, 40000, 2000, RS),
  unit('Beispiel-Vorhaben 16', 96000, 90, 35000, 1400, RS),
]

const ROLES: readonly SubsampleRole[] = ['highValueErrors', 'errorRateSum', 'errorSum', 'bookValueSum']
type Sums = Record<SubsampleRole, number | null>
const emptySums = (): Sums => ({ highValueErrors: null, errorRateSum: null, errorSum: null, bookValueSum: null })
const add = (total: number | null, value: number): number => (total ?? 0) + value

/** Beitrag einer Einheit: Fehler der hochwertigen Einheit oder Fehlerquote, Fehler und Buchwert der Zufallsschicht. */
function contribution(cells: CellMap): Partial<Record<SubsampleRole, number>> | null {
  const { W7: error, W8: rate, C6: bookValue } = cells
  if (!isNumber(error) || !isNumber(rate) || !isNumber(bookValue)) return null
  return sameText(cells.W5, 'hochwertige Einheit') ? { highValueErrors: error } : { errorRateSum: rate, errorSum: error, bookValueSum: bookValue }
}

function addTo(sums: Sums, part: Partial<Record<SubsampleRole, number>>): void {
  for (const role of ROLES) {
    const value = part[role]
    if (value !== undefined) sums[role] = add(sums[role], value)
  }
}

/** Schicht- bzw. Zeitraumnummer der Einheit: ganze Zahl ab 1, sonst `undefined` (nicht zugeordnet). */
const numberOf = (value: unknown): number | undefined => (isNumber(value) && Number.isInteger(value) && ge(value, 1) ? value : undefined)

/** Beitrag der Einheit in die Gruppe ihrer Schicht und ihres Zeitraums; `false`: Die nötige Angabe fehlt. */
function assign(groups: Map<string, SubsampleGroup>, cells: CellMap, needs: SubsampleNeeds, part: Partial<Record<SubsampleRole, number>>): boolean {
  const stratum = needs.stratum ? numberOf(cells.W9) : null
  const period = needs.period ? numberOf(cells.W10) : null
  if (stratum === undefined || period === undefined) return false
  const key = `${stratum}|${period}`
  const group = groups.get(key) ?? { ...emptySums(), stratum, period }
  addTo(group as Sums, part)
  groups.set(key, group)
  return true
}

/**
 * Summen über alle Einheiten: Fehler der hochwertigen Einheiten (ΣE_e) sowie
 * Fehlerquoten, Fehler und Buchwerte der Einheiten der Zufallsschicht.
 * Einheiten ohne bestimmbaren Fehler zählen als unvollständig und gehen nicht ein.
 * `needs`: Unterscheidet das Methodenblatt nach Schicht bzw. Zeitraum, entstehen
 * zusätzlich Summen je Gruppe (W9 Schicht, W10 Zeitraum); Einheiten ohne die
 * nötige Angabe zählen als nicht zugeordnet.
 */
function totals(rows: readonly CellMap[], context: SheetContext, needs: SubsampleNeeds = { stratum: false, period: false }): SubsampleTotals {
  const sums = emptySums()
  const groups = new Map<string, SubsampleGroup>()
  let incomplete = 0
  let unassigned = 0
  for (const row of rows) {
    const cells = compute(row, context)
    const part = contribution(cells)
    if (!part) {
      incomplete += 1
      continue
    }
    addTo(sums, part)
    if (!assign(groups, cells, needs, part)) unassigned += 1
  }
  const grouped = needs.stratum || needs.period
  return { ...sums, units: rows.length, incomplete, ...(grouped ? { groups: [...groups.values()], unassigned } : {}) }
}

export const sheet = defineSheet({ id: '17_Unterstichprobe', definition, compute, sample: { inputs: rows[0]!, rows }, deviations, totals, translations: { en } })
