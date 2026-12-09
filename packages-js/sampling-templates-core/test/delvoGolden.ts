/**
 * Zellen, an denen die Webfassung bewusst nach den Vorgaben der KOM rechnet
 * (DelVO (EU) 2023/67 und KOM-Leitfaden EGESIF_16-0014-01; Entscheidung des
 * Inhabers vom 17.10.2026, `docs/abweichungen.md` Nr. 16). Die Sollwerte rechnet
 * `scripts/delvo_soll.py` unabhängig vom Rechenkern aus den Excel-Sollwerten und
 * den LibreOffice-Kontrollwerten von `scripts/kom_lo.py` nach
 * (`test/golden-delvo/*.delvo.json`): `cells` nennt je Fall den Sollwert einer
 * Zelle, `others` (falls vorhanden) verlangt, dass jede weitere abweichende
 * Zelle des Falls leer ist („—“, Folgegröße). `implausible` nennt die
 * unplausiblen Eingaben des Falls (Zelle, bei anderen Blättern `Blatt!Zelle`,
 * und Regel; `scripts/delvo_plausibility.py`): Dann darf jede abweichende Zelle
 * leer sein, eine gezeigte Zahl muss aber stimmen. Unter der Richtlinie „wie
 * die Vorlage“ gilt das nicht – dort rechnet die Webfassung mit ihnen weiter.
 */
import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { officialWording } from '../src/model/terms'
import type { CellValue } from '../src/model/types'

export interface DelvoEntry {
  position: number
  name: string
  cells: Record<string, CellValue>
  others?: null
  /** Unplausible Eingaben des Falls mit der Regel (`model/plausibility.ts`). */
  implausible?: Record<string, string>
  rule: string
}

/** Texte der Vorlage für „kein Wert“ in Blatt 18 und im Bericht; als Folgegröße gleichwertig mit „—“. */
const NO_VALUE: ReadonlySet<string> = new Set(['n. a.', 'nicht berechnet'])

const DIRECTORY = fileURLToPath(new URL('./golden-delvo/', import.meta.url))

/** DelVO-Sollwerte einer Golden-Datei je Position des Falls. */
export function delvoEntries(goldenFile: string): Map<number, DelvoEntry> {
  const path = `${DIRECTORY}${goldenFile.replace(/\.golden\.json$/, '.delvo.json')}`
  if (!existsSync(path)) return new Map()
  return new Map((JSON.parse(readFileSync(path, 'utf8')) as DelvoEntry[]).map((entry) => [entry.position, entry]))
}

/**
 * Urteil zu einer Zelle eines Falls mit DelVO-Sollwerten: `delvo` – die
 * Webfassung zeigt den DelVO-Wert (bzw. als Folgegröße keinen Wert);
 * `wrong` – eine Zelle mit DelVO-Sollwert weicht davon ab; `none` – die Zelle
 * ist nicht betroffen.
 */
function isImplausible(entry: DelvoEntry, template: boolean): boolean {
  return !template && entry.implausible !== undefined
}

export function delvoVerdict(entry: DelvoEntry | undefined, cell: string, actual: CellValue, same: (expected: CellValue, actual: CellValue) => boolean, template = false): 'delvo' | 'wrong' | 'none' {
  if (!entry) return 'none'
  const open = actual === null || NO_VALUE.has(String(actual))
  // Unplausible Eingabe: Abhängige Zellen sind offen (nicht unter der Richtlinie „wie die Vorlage“).
  const implausible = isImplausible(entry, template)
  // Texte aus der Neuberechnung der Vorlage tragen deren Begriff; verglichen wird mit dem amtlichen (Spalte „amtlicher Begriff“).
  if (cell in entry.cells) return same(officialWording(entry.cells[cell] ?? null) as CellValue, actual) || (implausible && open) ? 'delvo' : 'wrong'
  return ('others' in entry || implausible) && open ? 'delvo' : 'none'
}

/**
 * Texte der Vorlage, die die Webfassung nach den Vorgaben der KOM nicht mehr
 * bildet: Bei AE > TE rechnet sie einen Umfang, bei AE = TE zeigt sie
 * „✖ nicht anwendbar (Division durch null)“. Sie stehen in den Excel-Sollwerten,
 * sind aber kein Text des Rechenkerns und brauchen keine Übersetzung.
 */
export const REPLACED_BY_KOM: ReadonlySet<string> = new Set(['TE ≤ AE', '✖ TE ≤ AE: Stichprobenumfang nicht bestimmbar'])
