/**
 * Plausibilität der Eingaben: Werte, die als Zahl lesbar sind, aber fachlich
 * nicht sein können (negativer Buchwert, Fehler über dem Buchwert, Umfang über
 * der Grundgesamtheit, Konfidenzniveau außerhalb der Liste). Die Vorlage rechnet
 * mit ihnen weiter und zeigt Ergebnisse ohne Aussage (etwa eine
 * Gesamtfehlerquote von 505 637 % bei einem Buchwert von −5 €). Die Webfassung
 * behandelt sie wie eine nicht lesbare Eingabe (`evaluate.ts`): Jede abhängige
 * Zelle bleibt offen, die Anzeige nennt Eingabe und Regel.
 *
 * Grundlagen der Regeln:
 * - Buchwerte, Beträge, Anzahlen, Standardabweichungen und Fehler sind nicht
 *   negativ. Fehler sind regelwidrige Ausgaben (Art. 2 Nr. 31 VO (EU) 2021/1060)
 *   und damit nicht negativ; negative Einheiten gehören in eine eigene
 *   Grundgesamtheit (KOM-Leitfaden EGESIF_16-0014-01 (Leitfaden 2014–2020, für
 *   2021–2027 entsprechend angewandt), Nr. 4.6). Ausnahmen in Blatt 02: die
 *   Summe der negativen Datensätze (C27) – ein negativer Wert ist dort gerade
 *   der Inhalt – und die Beträge der Zahlungsanträge (C15, C16), die nach
 *   Berichtigungen negativ sein können.
 * - Der Buchwert der Grundgesamtheit ist größer als 0 (Divisor der
 *   Gesamtfehlerquote). Eine Signifikanzschwelle von 0 ist dagegen streng,
 *   aber zulässig.
 * - Quoten (voraussichtliche Fehlerquote, Signifikanzschwelle) liegen höchstens
 *   bei 100 %.
 * - Anzahlen sind ganze Zahlen.
 * - Ein Fehler übersteigt nicht den Buchwert, in dem er gefunden wurde; die
 *   Summe der Fehlerquoten (Σ E_i/BV_i) daher nicht die Zahl der Einheiten der
 *   Zufallsschicht. Ist diese Zahl 0 oder negativ (mehr hochwertige Einheiten als
 *   Stichprobenumfang), liegt der Fehler nicht in der Summe; dafür gilt der
 *   Hinweis `negativeRandomStratum`.
 * - Stichprobe und Teilschichten übersteigen nicht die Grundgesamtheit. Eine
 *   aus den Schichten summierte Anzahl N ist nur Vergleichsgröße, wenn jede
 *   Schicht mit Buchwert auch ihre Anzahl trägt; sonst fehlt eine Angabe, und
 *   die Teilsumme sagt über den Umfang nichts.
 * - Auswahlwerte stehen in der Liste der Vorlage (Blatt 01, z-Tabelle).
 */
import { gt, isBlank, isNumber, lt, sameText } from '../excel/index'
import { cellsOf, fieldsOf, inputFields, type FieldDefinition } from './definition'
import type { AvailableSheet } from './sheet'
import type { CellAddress, CellMap, CellValue, SheetContext } from './types'

/** Verletzte Regel; Texte in `i18n/messages.ts` (`implausible…`). */
export type PlausibilityRule = 'negative' | 'notPositive' | 'notInteger' | 'aboveHundredPercent' | 'aboveBookValue' | 'aboveUnits' | 'abovePopulation' | 'notInList'

/** Unplausible Eingabe: Regel und – bei Vergleichen – die Zelle, mit der verglichen wurde. */
export interface Implausibility {
  rule: PlausibilityRule
  /** Vergleichszelle (Buchwert, Anzahl), sofern die Regel zwei Größen vergleicht. */
  against?: CellAddress
}

/** Eingaben, die negativ sein dürfen: Blatt → Bezeichner. */
const NEGATIVE_ALLOWED: Readonly<Record<string, readonly string[]>> = {
  '02_Grundgesamtheit': ['negativeRecordSum', 'paymentClaimOwnRecords', 'paymentClaimSfc'],
}

/** Größen, die größer als 0 sein müssen (Divisor). */
const POSITIVE = /^bookValue(Period1)?$/

/** Quoten, die höchstens 100 % betragen. */
const RATES = /^(anticipatedErrorRate|finalAnticipatedErrorRate|updatedAnticipatedErrorRate|materiality)$/

/** Zeitraumzusatz eines Bezeichners (`…Period2`). */
const PERIOD = /(Period\d)$/

/**
 * Fehler und der Buchwert, in dem sie gefunden wurden (Stamm ohne Zeitraum;
 * Schichtzeilen vergleichen spaltenweise).
 */
const ERROR_BOOK_VALUE: readonly (readonly [error: string, bookValue: string])[] = [
  ['highValueErrors', 'highValueBookValue'],
  ['stratumHighValueErrors', 'stratumHighValueBookValue'],
  ['ppsHighValueErrors', 'ppsHighValueBookValue'],
  ['exhaustiveErrors', 'exhaustiveBookValue'],
  ['errorSum', 'sampleBookValueSum'],
  ['sampleErrorSum', 'sampleBookValueSum'],
  ['stratumErrorSum', 'stratumSampleBookValueSum'],
  ['stratumSampleErrorSum', 'stratumSampleBookValueSum'],
  ['subsampleErrors', 'subsampleBookValue'],
  ['sampleError', 'sampleExpenditure'],
  ['sampleError', 'sampleBookValue'],
  ['stratumSampleError', 'stratumSampleExpenditure'],
  ...[1, 2, 3, 4, 5, 6, 7, 8].map((number) => [`case${number}Error`, `case${number}BookValue`] as const),
]

/** Summe der Fehlerquoten und die Einheiten der Zufallsschicht (berechnet), unter denen sie liegt. */
const RATE_SUM_UNITS: readonly (readonly [rateSum: string, units: readonly string[]])[] = [
  ['errorRateSum', ['randomStratumUnits', 'finalRandomUnits']],
  ['stratumErrorRateSum', ['stratumRandomUnits', 'stratumFinalRandomUnits']],
  ['ppsErrorRateSum', ['ppsSubsampleSize']],
]

/** Anzahlen, die die Grundgesamtheit (bzw. Einheitenzahl) nicht übersteigen. */
const SIZE_POPULATION: readonly (readonly [size: string, population: string])[] = [
  ['sampleSize', 'populationSize'],
  ['randomSampleSize', 'populationSize'],
  ['highValueUnits', 'populationSize'],
  ['exhaustiveUnits', 'populationSize'],
  ['subsampleSize', 'subUnitCount'],
]

/** Schichtzeilen, aus denen eine berechnete Anzahl N summiert wird: Anzahl und Buchwert je Schicht. */
const STRATUM_UNITS = 'stratumUnits'
const STRATUM_BOOK_VALUE = 'stratumBookValue'

const NUMERIC = new Set(['amount', 'integer', 'percent', 'decimal'])

/** Feld zum Stamm `stem` mit demselben Zeitraumzusatz wie `alias`. */
function counterpart(fields: readonly FieldDefinition[], alias: string, stem: string, other: string): FieldDefinition | undefined {
  if (alias.replace(PERIOD, '') !== stem) return undefined
  const period = PERIOD.exec(alias)?.[1] ?? ''
  return fields.find((field) => field.alias === `${other}${period}`)
}

/** Zelle des Gegenstücks in derselben Schichtspalte (oder die einzige Zelle). */
function sameColumn(field: FieldDefinition, other: FieldDefinition, cell: CellAddress): CellAddress | undefined {
  if (!other.columns) return other.cell
  const column = cell.replace(/\d+$/, '')
  return cellsOf(other).find((entry) => entry.replace(/\d+$/, '') === column) ?? (field.columns ? undefined : other.cell)
}

/** Zulässige Werte eines Auswahlfelds. */
function choicesOf(field: FieldDefinition, context: SheetContext): readonly CellValue[] | undefined {
  if (field.options) return field.options
  if (field.list === 'confidence') return context.parameters.zTable.map((row) => row.confidence)
  return field.list ? context.parameters.lists[field.list] : undefined
}

function inList(value: CellValue, choices: readonly CellValue[]): boolean {
  if (typeof value === 'number') return choices.some((choice) => typeof choice === 'number' && Math.abs(choice - value) < 1e-12)
  return choices.some((choice) => (typeof choice === 'string' ? sameText(value, choice) : String(choice) === String(value)))
}

/** Auswahlfeld: Wert aus der Liste? */
function choiceRule(field: FieldDefinition, value: CellValue, context: SheetContext): PlausibilityRule | undefined {
  const choices = choicesOf(field, context)
  return choices && !inList(value, choices) ? 'notInList' : undefined
}

/** Zahlenregeln in Prüfreihenfolge (die erste verletzte zählt). */
const NUMBER_RULES: readonly (readonly [PlausibilityRule, (sheet: AvailableSheet, field: FieldDefinition, value: number) => boolean])[] = [
  ['negative', (sheet, field, value) => lt(value, 0) && !NEGATIVE_ALLOWED[sheet.id]?.includes(field.alias)],
  ['notPositive', (_sheet, field, value) => POSITIVE.test(field.alias) && !gt(value, 0)],
  ['aboveHundredPercent', (_sheet, field, value) => RATES.test(field.alias) && gt(value, 1)],
  ['notInteger', (_sheet, field, value) => field.type === 'integer' && !Number.isInteger(value)],
]

/** Prüfung eines einzelnen Werts ohne Vergleichsgröße. */
function ownRule(sheet: AvailableSheet, field: FieldDefinition, value: CellValue, context: SheetContext): PlausibilityRule | undefined {
  if (field.type === 'choice' || field.list || field.options) return choiceRule(field, value, context)
  if (!NUMERIC.has(field.type) || !isNumber(value)) return undefined
  return NUMBER_RULES.find(([, broken]) => broken(sheet, field, value))?.[0]
}

/** Trägt jede Schicht mit Buchwert ihre Anzahl (und mindestens eine Schicht eine Anzahl)? */
function completeStrata(all: readonly FieldDefinition[], values: CellMap): boolean {
  const units = all.find((entry) => entry.alias === STRATUM_UNITS)
  const bookValues = all.find((entry) => entry.alias === STRATUM_BOOK_VALUE)
  if (!units?.columns || !bookValues?.columns) return true
  const given = cellsOf(units).map((entry) => isNumber(values[entry]))
  return given.some(Boolean) && cellsOf(bookValues).every((entry, index) => given[index] || !isNumber(values[entry]))
}

/** Taugt die Vergleichsgröße? Eine aus unvollständigen Schichten summierte Anzahl nicht (siehe Kopf). */
function usableLimit(all: readonly FieldDefinition[], against: FieldDefinition, values: CellMap): boolean {
  return against.kind !== 'formula' || against.alias !== 'populationSize' || completeStrata(all, values)
}

/** Vergleich mit einer zweiten Größe (Fehler ≤ Buchwert, Σ r ≤ n_s, n ≤ N). */
function comparedRule(all: readonly FieldDefinition[], field: FieldDefinition, cell: CellAddress, value: number, values: CellMap): Implausibility | undefined {
  const check = (rule: PlausibilityRule, stem: string, others: readonly string[]): Implausibility | undefined => {
    for (const other of others) {
      const found = counterpart(all, field.alias, stem, other)
      const against = found && usableLimit(all, found, values) ? sameColumn(field, found, cell) : undefined
      const limit = against ? values[against] : undefined
      // Σ r ≤ n_s nur bei positiver Zufallsschicht (siehe Kopf).
      if (against && isNumber(limit) && (rule !== 'aboveUnits' || gt(limit, 0)) && gt(value, limit)) return { rule, against }
    }
    return undefined
  }
  for (const [error, bookValue] of ERROR_BOOK_VALUE) {
    const found = check('aboveBookValue', error, [bookValue])
    if (found) return found
  }
  for (const [rateSum, units] of RATE_SUM_UNITS) {
    const found = check('aboveUnits', rateSum, units)
    if (found) return found
  }
  for (const [size, population] of SIZE_POPULATION) {
    const found = check('abovePopulation', size, [population])
    if (found) return found
  }
  return undefined
}

/**
 * Unplausible Eingaben des Blatts mit der verletzten Regel. `values` sind die
 * gerechneten Zellen (aufgelöste Eingaben und Verknüpfungen eingeschlossen);
 * leere Felder sind nie unplausibel – für sie gilt die Richtlinie für fehlende
 * Angaben.
 */
export function implausibleInputs(sheet: AvailableSheet, values: CellMap, context: SheetContext): Map<CellAddress, Implausibility> {
  const found = new Map<CellAddress, Implausibility>()
  const fields = inputFields(sheet.definition)
  const all = fieldsOf(sheet.definition)
  for (const field of fields) {
    for (const cell of cellsOf(field)) {
      const value = values[cell]
      if (isBlank(value)) continue
      const own = ownRule(sheet, field, value ?? null, context)
      if (own) found.set(cell, { rule: own })
      else if (isNumber(value)) {
        const compared = comparedRule(all, field, cell, value, values)
        if (compared) found.set(cell, compared)
      }
    }
  }
  return found
}
