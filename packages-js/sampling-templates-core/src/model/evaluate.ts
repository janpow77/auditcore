/**
 * Auswertung eines Blatts unter der Richtlinie für fehlende Angaben
 * (`policy.ts`): Rechenkern, danach je Fallart „Angabe fehlt“ oder „mit 0
 * berechnet“. Arbeitsstand, Anzeige, Export und Abgleich rechnen hierüber.
 */
import { isBlank } from '../excel/index'
import { inputFields, rowNumber, strataColumnsOf } from './definition'
import { dependentCells, silentInputs } from './dependence'
import { implausibleInputs, type Implausibility } from './plausibility'
import { policyOf } from './policy'
import { UNREADABLE_INPUT, isEmptyReference, type AvailableSheet, type ZeroAssumption } from './sheet'
import type { CellAddress, CellMap, CellValue, Cells, Deviation, MissingPolicy, SheetContext, SheetId } from './types'

/** Ergebnis der Auswertung eines Blatts. */
export interface SheetEvaluation {
  /** Zellwerte, wie die Webfassung sie zeigt. */
  cells: CellMap
  /** Fehlende Eingaben, mit denen als 0 gerechnet wurde, samt der betroffenen Zellen. */
  assumed: readonly ZeroAssumption[]
  /** Offene Zelle → fehlende Eingaben („Angabe fehlt“). */
  lacking: ReadonlyMap<CellAddress, readonly string[]>
  /**
   * Zellen, die bei vollständigen Pflichteingaben den Wert der Vorlage zeigen,
   * obwohl ihm die Grundlage fehlt (z. B. „✔ ≥ 3“ ohne Umfang bei „TE ≤ AE“).
   * Die Anzeige kennzeichnet sie; unterdrückt wird nichts.
   */
  withoutBasis: readonly CellAddress[]
  /**
   * Stille Lücken: leere, nicht freiwillige Eingaben, von denen ein gezeigtes
   * Ergebnis abhängt, ohne dass die Vorlage es zeigt (`model/dependence.ts`).
   * Nur mit `notes` ermittelt.
   */
  silent: readonly CellAddress[]
  /** Alle Pflichteingaben des Blatts und der Blätter, aus denen es Werte bezieht, sind vorhanden. */
  complete: boolean
  /**
   * Unplausible Eingaben mit der verletzten Regel (`model/plausibility.ts`).
   * Ihre Folgegrößen sind offen und nennen sie in `lacking`; die Anzeige meldet
   * sie wie eine ungültige Eingabe, mit der Regel.
   */
  implausible: ReadonlyMap<CellAddress, Implausibility>
}

/** Rechnet das Blatt noch einmal; die genannten leeren Eingaben zählen dabei wie in der Vorlage als 0. */
export function computeWithZeros(sheet: AvailableSheet, inputs: CellMap, references: readonly string[], context: SheetContext): CellMap {
  const own: Cells = { ...inputs }
  const sheets: Record<SheetId, CellMap> = { ...context.sheets }
  for (const reference of references) {
    if (!reference.includes('!')) own[reference] = 0
    else {
      const [name, cell] = reference.split('!') as [string, string]
      sheets[name] = { ...sheets[name], [cell]: 0 }
    }
  }
  return sheet.compute(own, { ...context, sheets })
}

/** Abweichungen des Blatts je Zelle (nur Pflichteingaben; Prüfhinweise ohne Grundlage regelt der Rechenkern). */
const byCell = new WeakMap<AvailableSheet, Map<CellAddress, Deviation[]>>()

function requiredEntries(sheet: AvailableSheet): Map<CellAddress, Deviation[]> {
  let cells = byCell.get(sheet)
  if (!cells) {
    cells = new Map()
    for (const entry of sheet.deviations) {
      if ((entry.kind ?? 'requiredInput') !== 'requiredInput') continue
      const list = cells.get(entry.cell)
      if (list) list.push(entry)
      else cells.set(entry.cell, [entry])
    }
    byCell.set(sheet, cells)
  }
  return cells
}

/** Offene Zellen mit ihren leeren Pflichteingaben und dem Wert, den die Vorlage dort zeigt. */
function openCells(sheet: AvailableSheet, inputs: CellMap, base: CellMap, context: SheetContext): { cell: CellAddress; inputs: string[]; shown: CellValue }[] {
  const runs = new Map<string, CellMap>()
  const open: { cell: CellAddress; inputs: string[]; shown: CellValue }[] = []
  for (const [cell, entries] of requiredEntries(sheet)) {
    if (!isBlank(base[cell])) continue
    const empty = [...new Set(entries.flatMap((entry) => entry.whenEmpty.filter((reference) => isEmptyReference(reference, base, context.sheets))))]
    if (empty.length === 0) continue
    const key = empty.join('|')
    const run = runs.get(key) ?? computeWithZeros(sheet, inputs, empty, context)
    runs.set(key, run)
    const shown = run[cell] ?? null
    // Zeigt auch die Vorlage nichts, fehlt hier keine Angabe.
    if (!isBlank(shown)) open.push({ cell, inputs: empty, shown })
  }
  return open
}

function merge(assumed: ZeroAssumption[], input: CellAddress, cell: CellAddress): void {
  const existing = assumed.find((entry) => entry.input === input && entry.kind === 'requiredInput')
  if (existing) (existing.cells as CellAddress[]).push(cell)
  else assumed.push({ input, cells: [cell], kind: 'requiredInput' })
}

/** Schichtspalten eines Blatts und die Spalte jeder schon gefragten Zelle; hängt nur an der unveränderlichen Definition. */
interface StrataIndex {
  columns: readonly string[]
  columnOf: (reference: string) => string | undefined
}

const strataIndexes = new WeakMap<AvailableSheet, StrataIndex>()

function strataIndex(sheet: AvailableSheet): StrataIndex {
  let index = strataIndexes.get(sheet)
  if (!index) {
    const columns = strataColumnsOf(sheet.definition)
    const known = new Set(columns)
    const found = new Map<string, string | undefined>()
    const columnOf = (reference: string): string | undefined => {
      if (known.size === 0 || reference.includes('!')) return undefined
      if (!found.has(reference)) {
        const column = reference.replace(/\d+$/, '')
        found.set(reference, known.has(column) ? column : undefined)
      }
      return found.get(reference)
    }
    index = { columns, columnOf }
    strataIndexes.set(sheet, index)
  }
  return index
}

/**
 * Fehlende Eingaben für die Anzeige: Bei Schichtzeilen nennt `whenEmpty` die
 * Zellen aller Schichtspalten. Genannt werden nur die belegter Schichten
 * (Spalten, in denen irgendeine Eingabe steht); ist keine Schicht belegt, die
 * der ersten. Die Rechnung mit 0 verwendet weiterhin alle. Die belegten
 * Schichten werden je Auswertung (`base`) höchstens einmal bestimmt.
 */
function isNamedInput(sheet: AvailableSheet, base: CellMap): (reference: string) => boolean {
  const { columns, columnOf } = strataIndex(sheet)
  let shown: ReadonlySet<string> | undefined
  const shownStrata = (): ReadonlySet<string> => {
    const rows = strataInputRows(sheet)
    const used = new Set(columns.filter((entry) => rows.some((row) => !isBlank(base[`${entry}${row}`]))))
    // Ist keine Schicht belegt, nennt die Anzeige die erste; für die Frage „fehlt eine Pflichteingabe?“ zählt sie ebenso.
    return used.size > 0 ? used : new Set(columns.slice(0, 1))
  }
  return (reference) => {
    const own = columnOf(reference)
    if (own === undefined) return true
    shown ??= shownStrata()
    return shown.has(own)
  }
}

/** Zeilen der Schichteingaben eines Blatts. */
const inputRows = new WeakMap<AvailableSheet, string[]>()

function strataInputRows(sheet: AvailableSheet): string[] {
  let rows = inputRows.get(sheet)
  if (!rows) {
    rows = inputFields(sheet.definition).filter((field) => field.columns).map((field) => rowNumber(field.cell))
    inputRows.set(sheet, rows)
  }
  return rows
}

type Lacking = Map<CellAddress, string[]>

const note = (lacking: Lacking, cell: CellAddress, inputs: readonly string[]): void => void lacking.set(cell, [...(lacking.get(cell) ?? []), ...inputs])

/** Vom Blatt gemeldete, mit 0 gerechnete Eingaben: ausweisen oder – je nach Richtlinie – die abhängigen Zellen offen lassen. */
function applyReported(sheet: AvailableSheet, base: CellMap, cells: Cells, policy: MissingPolicy, lacking: Lacking): ZeroAssumption[] {
  const assumed: ZeroAssumption[] = []
  for (const entry of sheet.zeroAssumed?.(base) ?? []) {
    if (policy[entry.kind ?? 'sampleDeviation'] === 'zero') assumed.push(entry)
    else {
      for (const cell of entry.cells) {
        cells[cell] = null
        note(lacking, cell, [entry.input])
      }
    }
  }
  return assumed
}

/**
 * Blatt rechnen und die Richtlinie für fehlende Angaben anwenden. `notes: false`
 * spart die Gegenrechnungen, wenn nur die Zellwerte gebraucht werden und
 * Pflichteingaben ohnehin offen bleiben (`lacking` ist dann unvollständig).
 */
export function evaluateSheet(sheet: AvailableSheet, inputs: CellMap, context: SheetContext, notes = true): SheetEvaluation {
  // Anzeige, Hinweise und Ergebnisspalte fragen nacheinander mit denselben Objekten; die letzte Auswertung je Blatt bleibt stehen.
  const last = lastEvaluation.get(sheet)
  if (last && last.inputs === inputs && last.context === context && (last.notes || !notes)) return last.evaluation
  const evaluation = evaluate(sheet, inputs, context, notes)
  lastEvaluation.set(sheet, { inputs, context, notes, evaluation })
  return evaluation
}

const lastEvaluation = new WeakMap<AvailableSheet, { inputs: CellMap; context: SheetContext; notes: boolean; evaluation: SheetEvaluation }>()

/** Pflichteingaben eines Blatts: Auslöser aller Abweichungen (Fallart `requiredInput`), jede Zelle einmal. */
const requiredInputs = new WeakMap<AvailableSheet, readonly string[]>()

function requiredInputsOf(sheet: AvailableSheet): readonly string[] {
  let references = requiredInputs.get(sheet)
  if (!references) {
    const entries = [...requiredEntries(sheet).values()].flat().filter((entry) => !entry.local)
    references = [...new Set(entries.flatMap((entry) => entry.whenEmpty))]
    requiredInputs.set(sheet, references)
  }
  return references
}

/**
 * Sind alle Pflichteingaben vorhanden? Pflichteingaben sind die Eingaben, die
 * die Abweichungen des Blatts als Auslöser nennen (Fallart `requiredInput`);
 * bei Schichtzeilen zählen nur belegte Schichten.
 */
function isComplete(sheet: AvailableSheet, base: CellMap, context: SheetContext): boolean {
  if (context.sourceIncomplete) return false
  const named = isNamedInput(sheet, base)
  return !requiredInputsOf(sheet).some((reference) => isEmptyReference(reference, base, context.sheets) && named(reference))
}

/**
 * Verbindliche Regel: Sind alle Pflichteingaben vorhanden, zeigt die Webfassung
 * immer, was die Vorlage zeigt. Werte ohne Grundlage (`withoutBasis`) bleiben
 * nur offen, solange eine Eingabe fehlt; bei vollständigen Eingaben erscheinen
 * sie wie in der Vorlage und werden als solche gemeldet.
 */
function computeShown(sheet: AvailableSheet, inputs: CellMap, context: SheetContext, policy: MissingPolicy): { base: CellMap; withoutBasis: CellAddress[]; complete: boolean; used: SheetContext; implausible: ReadonlyMap<CellAddress, Implausibility> } {
  const open = sheet.compute(inputs, context)
  const check = (values: CellMap): ReadonlyMap<CellAddress, Implausibility> => (policy.implausibleInput === 'template' ? new Map() : implausibleInputs(sheet, values, context))
  // Eine ungültige oder unplausible Eingabe ist keine vollständige Angabe: Werte ohne Grundlage bleiben dann offen.
  const readable = isComplete(sheet, open, context) && !Object.values(inputs).includes(UNREADABLE_INPUT)
  if (policy.withoutBasis !== 'open') {
    const implausible = check(open)
    return { base: open, withoutBasis: [], complete: readable && implausible.size === 0, used: context, implausible }
  }
  const used = { ...context, policy: { ...policy, withoutBasis: 'template' as const } }
  const shown = sheet.compute(inputs, used)
  // Vergleichsgrößen ohne Grundlage (etwa die Einheiten der Zufallsschicht) zählen wie in der Vorlage, auch solange eine andere Angabe fehlt.
  const implausible = check(shown)
  if (!readable || implausible.size > 0) return { base: open, withoutBasis: [], complete: false, used: context, implausible }
  return { base: shown, withoutBasis: Object.keys(shown).filter((cell) => isBlank(open[cell]) && !isBlank(shown[cell])), complete: true, used, implausible }
}

/**
 * Ungültige Eingaben (`UNREADABLE_INPUT`, Text nicht als Zahl lesbar): Anders
 * als ein leeres Feld fallen sie auf keine Leer-Regel zurück (weder 0 noch
 * Vorbelegung noch Gruppe „keine“). Jede abhängige Zelle bleibt offen und nennt
 * die Eingabe; die Anzeige meldet sie als ungültig.
 */
function applyUnreadable(sheet: AvailableSheet, inputs: CellMap, base: CellMap, context: SheetContext, cells: Cells, lacking: Lacking, implausible: ReadonlyMap<CellAddress, Implausibility>): ReadonlySet<CellAddress> {
  // Unplausible Eingaben (`plausibility.ts`) wie nicht lesbare: Sie sind lesbar, aber ohne Aussage.
  const unreadable = new Set([...Object.keys(inputs).filter((cell) => inputs[cell] === UNREADABLE_INPUT), ...implausible.keys()])
  for (const input of unreadable) {
    for (const cell of dependentCells(sheet, inputs, input, base, context)) {
      cells[cell] = null
      note(lacking, cell, [input])
    }
  }
  return unreadable
}

function evaluate(sheet: AvailableSheet, inputs: CellMap, context: SheetContext, notes: boolean): SheetEvaluation {
  const policy = policyOf(context)
  const { base, withoutBasis, complete, used, implausible } = computeShown(sheet, inputs, context, policy)
  const cells: Cells = { ...base }
  const lacking: Lacking = new Map()
  const assumed = applyReported(sheet, base, cells, policy, lacking)
  const zero = policy.requiredInput === 'zero'
  // Gegenrechnung im selben Kontext wie die gezeigten Werte (`used`): Bei vollständigen Pflichteingaben zählen Werte ohne Grundlage wie in der Vorlage.
  const named = isNamedInput(sheet, base)
  for (const entry of notes || zero ? openCells(sheet, inputs, base, used) : []) {
    if (!zero) note(lacking, entry.cell, entry.inputs.filter(named))
    else {
      cells[entry.cell] = entry.shown
      for (const input of entry.inputs) merge(assumed, input, entry.cell)
    }
  }
  const unreadable = applyUnreadable(sheet, inputs, base, used, cells, lacking, implausible)
  const reported = assumed.filter((entry) => !unreadable.has(entry.input))
  const silent = notes ? silentInputs(sheet, inputs, base, used, new Set([...reported.map((entry) => entry.input), ...unreadable])) : []
  return { cells, assumed: reported, lacking, withoutBasis, silent, complete, implausible }
}
