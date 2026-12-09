/**
 * Anzeigemodell der mitlaufenden Ergebnisspalte: Hauptgröße, Kennzahlen,
 * Skala gegen die Signifikanzschwelle und alle Prüfhinweise.
 */
import { formatPercent } from '@auditcore/common'
import { isBlank, isNumber, toneOf } from '../excel/index'
import { PERCENT_DIGITS, formatFieldValue } from '../format/numbers'
import type { Translate } from '../i18n/messages'
import { cellsOf, fieldsOf, findField, inputFields, type FieldDefinition, type SummaryDefinition } from '../model/definition'
import { evaluateSheet } from '../model/evaluate'
import type { Implausibility } from '../model/plausibility'
import type { AvailableSheet, SheetModule } from '../model/sheet'
import { SHEETS } from '../sheets/registry'
import { SIZE_NOT_APPLICABLE } from '../sheets/shared/periods'
import { assessedMateriality } from '../sheets/shared/statistical'
import { translateValue } from '../model/texts'
import type { CellAddress, CellMap, CellValue, SheetContext, Tone } from '../model/types'
import { carriedLimitations, isQualified, limitationsOf, type Limitation } from './limits'
import { implausibleHints, invalidInputName } from './plausibilityView'

export interface HintView {
  id: string
  text: string
  tone: Tone
  /** `template`: Prüfhinweis der Vorlage, wortgleich; `web`: Hinweis der Webfassung. */
  source: 'template' | 'web'
}

export interface GaugeView {
  /** Positionen von 0 bis 1 auf der Skala. */
  threshold: number
  rate: number
  upper: number | null
  thresholdLabel: string
  maxLabel: string
  /** Bezeichnung der Quote in der Legende. */
  rateLabel: string
  /** Bezeichnung der oberen Grenze; `null`, wenn das Blatt keine hat. */
  upperLabel: string | null
  /** Beschreibung für Screenreader. */
  description: string
}

export interface SummaryView {
  primaryLabel: string
  /** Formatierte Hauptgröße oder leer, wenn sie fehlt. */
  primaryValue: string
  primaryUnit: string
  /** Erklärung, wenn die Hauptgröße nicht bestimmbar ist. */
  primaryNote: string
  rows: readonly { label: string; value: string; strong: boolean }[]
  /**
   * Größen der Übersicht (Kennzahlen, Skala), die wegen einer ungültigen
   * Eingabe offen sind: „Eingabe ungültig. Ungültige Eingabe: …“ mit Nennung
   * der Eingaben; leer, wenn keine betroffen ist.
   */
  invalidNote: string
  gauge: GaugeView | null
  hints: readonly HintView[]
}

const GAUGE_MIN = 0.03

// Dieselben Nachkommastellen wie Kennzahlen und Zellen (`formatFieldValue`): eine Größe, ein Wert auf der Seite.
const percent = (value: number): string => formatPercent(value, { digits: PERCENT_DIGITS })

/** Bezeichnungen der Skala: Begriffe des Blatts, sonst die der Oberfläche; ohne obere Fehlergrenze im Blatt keine. */
function gaugeLabels(gauge: NonNullable<SummaryDefinition['gauge']>, t: Translate): { rateLabel: string; upperLabel: string | null } {
  return { rateLabel: gauge.rateLabel ?? t('gaugeRate'), upperLabel: gauge.upper ? (gauge.upperLabel ?? t('gaugeUpper')) : null }
}

/** Skala nur mit Quote und Schwelle; ist die obere Fehlergrenze offen (fehlende oder ungültige Angabe), keine Ampel aus der Quote allein – sie wäre grün ohne Grundlage. */
function gaugeShown(threshold: CellValue | undefined, rate: CellValue | undefined, hasUpper: boolean, upper: CellValue | undefined): boolean {
  return isNumber(threshold) && isNumber(rate) && !(hasUpper && isBlank(upper))
}

/** Schwelle der Skala: Eine eingegebene Signifikanzschwelle über 2 % ist unzulässig, die Skala zeigt wie die Würdigung 2 %. */
function gaugeThreshold(sheet: AvailableSheet, cell: CellAddress, results: CellMap): CellValue | undefined {
  const entered = results[cell]
  return isNumber(entered) && findField(sheet.definition, cell)?.alias === 'materiality' ? assessedMateriality(entered) : entered
}

function gaugeOf(sheet: AvailableSheet, results: CellMap, t: Translate): GaugeView | null {
  const gauge = sheet.definition.summary.gauge
  if (!gauge) return null
  const threshold = gaugeThreshold(sheet, gauge.threshold, results)
  const rate = results[gauge.rate]
  const upper = gauge.upper ? results[gauge.upper] : null
  if (!gaugeShown(threshold, rate, gauge.upper !== undefined, upper) || !isNumber(threshold) || !isNumber(rate)) return null
  const top = isNumber(upper) ? upper : rate
  const max = Math.max(threshold * 2, top * 1.15, GAUGE_MIN)
  const position = (value: number): number => Math.min(1, Math.max(0, value) / max)
  const labels = gaugeLabels(gauge, t)
  const upperText = labels.upperLabel ? [`${labels.upperLabel} ${isNumber(upper) ? percent(upper) : '–'}`] : []
  return {
    threshold: position(threshold),
    rate: position(rate),
    upper: isNumber(upper) ? position(upper) : null,
    thresholdLabel: t('gaugeThreshold', { threshold: percent(threshold) }),
    maxLabel: percent(max),
    ...labels,
    description: [`${labels.rateLabel} ${percent(rate)}`, ...upperText, t('gaugeThresholdLong', { threshold: percent(threshold) })].join(', '),
  }
}

/** Prüfhinweise einer Schichtzeile: je Schicht mit Befund eine Zeile, sonst eine gemeinsame. */
function strataHints(sheet: AvailableSheet, field: FieldDefinition, results: CellMap, t: Translate): HintView[] {
  const found = cellsOf(field)
    .map((cell, index) => ({ cell, index, value: results[cell] }))
    .filter((entry) => !isBlank(entry.value))
  const text = (value: unknown): string => translateValue(sheet.texts, String(value))
  const problems = found.filter((entry) => toneOf(entry.value) !== 'success')
  if (found.length > 0 && problems.length === 0) return [{ id: field.cell, text: `${field.label}: ${text(found[0]!.value)}`, tone: 'success', source: 'template' }]
  return problems.map((entry) => ({ id: entry.cell, text: `${t('stratum', { number: entry.index + 1 })}: ${text(entry.value)}`, tone: toneOf(entry.value), source: 'template' }))
}

/**
 * Prüfhinweise der Vorlage in Blattreihenfolge, danach die Hinweise der
 * Webfassung: mit 0 gerechnete Eingaben, Werte ohne Grundlage, eigene Hinweise
 * und – in Blatt 18 und im Bericht – die Einschränkungen des gewählten
 * Verfahrens. Schränkt ein Hinweis in Warnfarbe das Ergebnis ein, erscheint ein
 * bestandener Befund der Würdigung nicht uneingeschränkt grün.
 */
export function buildHints(sheet: AvailableSheet, inputs: CellMap, results: CellMap, context: SheetContext, t: Translate, sheets: readonly SheetModule[] = SHEETS): HintView[] {
  const own = limitationsOf(sheet, inputs, results, context, t)
  const carried = carriedLimitations(sheet, context, t, sheets)
  const qualified = isQualified([...own, ...carried])
  const unfounded = new Set(evaluateSheet(sheet, inputs, context).withoutBasis)
  const template = fieldsOf(sheet.definition)
    .filter((field) => field.type === 'check')
    .flatMap((field): HintView[] => {
      if (field.columns) return strataHints(sheet, field, results, t)
      const value = results[field.cell]
      if (isBlank(value)) return []
      const text = translateValue(sheet.texts, String(value))
      // Nicht uneingeschränkt grün: die Würdigung, sobald ein Hinweis in Warnfarbe das Ergebnis einschränkt, und jeder bestandene Prüfhinweis ohne Grundlage.
      const caveat = toneOf(value) === 'success' && ((qualified && field.alias === 'assessment') || unfounded.has(field.cell))
      return [{ id: field.cell, text: caveat ? `${text} – ${t('qualifiedNote')}` : text, tone: caveat ? 'warning' : toneOf(value), source: 'template' }]
    })
  const limiting = (entries: readonly Limitation[]): HintView[] => entries.filter((entry) => entry.kind !== 'warning' && entry.kind !== 'interpretation').map((entry) => ({ id: entry.id, text: entry.text, tone: entry.tone, source: 'web' }))
  const web = (sheet.webHints?.(inputs, results, context) ?? []).map((hint): HintView => ({ ...hint, text: sheet.texts?.webHints?.[hint.id] ?? hint.text, source: 'web' }))
  const implausible = implausibleHints(sheet, evaluateSheet(sheet, inputs, context).implausible, t)
  return [...template, ...implausible, ...limiting(own), ...web, ...carried.map((entry): HintView => ({ id: entry.id, text: entry.text, tone: entry.tone, source: 'web' }))]
}

/** Warum die Hauptgröße fehlt: TE = AE (Division durch null), ein Text der Vorlage oder die fehlenden Eingaben. */
function primaryNote(sheet: AvailableSheet, inputs: CellMap, context: SheetContext, reason: CellValue, t: Translate, invalid: ReadonlySet<string>): string {
  if (reason === SIZE_NOT_APPLICABLE) return `${t('notDeterminable')} (${t('equalErrors')})`
  if (typeof reason === 'string' && reason) return `${t('notDeterminable')} (${translateValue(sheet.texts, reason)})`
  const named = [...new Set(evaluateSheet(sheet, inputs, context).lacking.get(sheet.definition.summary.primary.cell) ?? [])]
  // Zeigt auch die Vorlage ohne die Eingabe keine Hauptgröße (z. B. Buchwert 0), nennt die Übersicht die ungültigen Eingaben des Blatts.
  const lacking = named.length ? named : [...invalid].filter((cell) => findField(sheet.definition, cell))
  if (lacking.length === 0) return ''
  const implausible = evaluateSheet(sheet, inputs, context).implausible
  const names = (list: readonly string[]): string => [...new Set(list.map((input) => invalidInputName(sheet, input, implausible, t)))].join('; ')
  const unreadable = lacking.filter((input) => invalid.has(input))
  const missing = lacking.filter((input) => !invalid.has(input))
  // Eine nicht lesbare Eingabe ist ungültig, nicht fehlend.
  const lead = t(unreadable.length ? 'invalidInput' : 'missing')
  return [`${lead}.`, unreadable.length ? t('invalidInputs', { inputs: names(unreadable) }) : '', missing.length ? t('missingInputs', { inputs: names(missing) }) : ''].filter(Boolean).join(' ')
}

/**
 * Leeres Formular: Keine Eingabe weicht von den Vorgaben der Vorlage ab und keine
 * Verknüpfung liefert einen Wert. Die Ergebnisspalte zeigt dann „noch keine
 * Angaben“ und keine Prüfhinweise – ein bestandener Hinweis zu einer bloßen
 * Vorgabe sähe wie ein Ergebnis aus.
 */
export function isEmptyForm(sheet: AvailableSheet, results: CellMap, context?: SheetContext): boolean {
  // Blatt 18 übernimmt Werte des gewählten Verfahrens: Mit ihnen ist es nicht leer, auch ohne eigene Eingabe.
  if (context?.method && Object.values(context.method).some((value) => isNumber(value))) return false
  return inputFields(sheet.definition).every((field) => cellsOf(field).every((cell) => isBlank(results[cell]) || results[cell] === (field.default ?? null)))
}

/**
 * Zellen der Übersicht (Kennzahlen, Skala), die offen sind, weil eine
 * ungültige Eingabe sie trägt; je Zelle die ungültigen Eingaben.
 */
function unreadableCells(sheet: AvailableSheet, inputs: CellMap, results: CellMap, context: SheetContext, invalid: ReadonlySet<string>): Map<CellAddress, string[]> {
  const found = new Map<CellAddress, string[]>()
  if (invalid.size === 0) return found
  const { rows, gauge } = sheet.definition.summary
  const cells = [...rows.map((row) => row.cell), ...(gauge ? [gauge.rate, ...(gauge.upper ? [gauge.upper] : [])] : [])]
  const lacking = evaluateSheet(sheet, inputs, context).lacking
  for (const cell of cells) {
    const named = (lacking.get(cell) ?? []).filter((input) => invalid.has(input))
    if (isBlank(results[cell]) && named.length) found.set(cell, named)
  }
  return found
}

/** „Bitte prüfen: …“ für die Übersicht, mit den Eingaben, die eine Kennzahl oder die Skala offen lassen. */
function invalidNoteOf(sheet: AvailableSheet, unreadable: ReadonlyMap<CellAddress, readonly string[]>, t: Translate, implausible: ReadonlyMap<CellAddress, Implausibility>): string {
  const inputs = [...new Set([...unreadable.values()].flat())]
  return inputs.length ? t('invalidInputs', { inputs: [...new Set(inputs.map((input) => invalidInputName(sheet, input, implausible, t)))].join('; ') }) : ''
}

/** Mitlaufende Ergebnisspalte eines Blatts. */
export function buildSummary(sheet: AvailableSheet, inputs: CellMap, results: CellMap, context: SheetContext, t: Translate, unreadableInputs: ReadonlySet<string> = new Set()): SummaryView {
  const { primary, rows } = sheet.definition.summary
  // Unplausible Eingaben (`model/plausibility.ts`) zählen wie nicht lesbare als ungültig.
  const implausible = evaluateSheet(sheet, inputs, context).implausible
  const invalid: ReadonlySet<string> = new Set([...unreadableInputs, ...implausible.keys()])
  const value = results[primary.cell] ?? null
  const field = findField(sheet.definition, primary.cell)
  const reason = primary.reason ? results[primary.reason] : null
  // Eine nicht lesbare Eingabe ist eine Angabe: Die Übersicht meldet sie als ungültig, nicht „noch keine Angaben“.
  const empty = invalid.size === 0 && isEmptyForm(sheet, results, context)
  const note = (): string => (empty ? t('noEntries') : primaryNote(sheet, inputs, context, reason ?? null, t, invalid))
  const unreadable = unreadableCells(sheet, inputs, results, context, invalid)
  return {
    primaryLabel: primary.label,
    primaryValue: isNumber(value) && field ? formatFieldValue(field, value) : '',
    primaryUnit: isNumber(value) ? primary.unit : '',
    primaryNote: isNumber(value) ? '' : note(),
    rows: rows.map((row) => {
      const rowField = findField(sheet.definition, row.cell)
      if (isBlank(results[row.cell]) && unreadable.has(row.cell)) return { label: row.label, value: t('invalidInput'), strong: row.strong ?? false }
      return { label: row.label, value: rowField ? formatFieldValue(rowField, results[row.cell]) : '', strong: row.strong ?? false }
    }),
    invalidNote: invalidNoteOf(sheet, unreadable, t, implausible),
    gauge: gaugeOf(sheet, results, t),
    // Leeres Formular: keine Prüfhinweise der Vorlage. Ist ein Verfahren gewählt (Blatt 18, Bericht), bleiben die Hinweise der Webfassung in Warnfarbe – etwa, dass aus einer Altvorlage nichts übernommen wird.
    hints: [...openAssessments(sheet, inputs, results, context, invalid, t), ...buildHints(sheet, inputs, results, context, t)].filter((hint) => !empty || (context.method !== undefined && hint.source === 'web' && hint.tone !== 'neutral' && hint.tone !== 'success')),
  }
}

/** Würdigung, die wegen einer ungültigen Eingabe nicht berechnet ist: als Einschränkung nennen, statt sie still wegzulassen. */
function openAssessments(sheet: AvailableSheet, inputs: CellMap, results: CellMap, context: SheetContext, invalid: ReadonlySet<string>, t: Translate): HintView[] {
  if (invalid.size === 0) return []
  const lacking = evaluateSheet(sheet, inputs, context).lacking
  return fieldsOf(sheet.definition)
    .filter((field) => field.alias === 'assessment' && !field.columns && isBlank(results[field.cell]) && (lacking.get(field.cell) ?? []).some((input) => invalid.has(input)))
    .map((field) => ({ id: field.cell, text: t('assessmentOpen'), tone: 'warning', source: 'web' }))
}
