/** Blatt 20_Druck_KOM: Druckfassung für die Kommission; liest Blatt 02, das aktive Verfahren und Blatt 18. */
import { defineSheet, templateNumber, type Adaptation } from '../../model/sheet'
import type { CellMap, CellValue } from '../../model/types'
import { compute, headLead } from './compute'
import { CASE_ROWS, definition } from './definition'
import { deviations } from './deviations'
import { webHints } from './hints'
import { en } from './texts.en'

/** Beginn des Teils der Kopfzeile, den die Webfassung unverändert aus der Vorlage übernimmt. */
const HEAD_TAIL_START = 'CCI '

/**
 * Fehlerfälle des Beispiels: dieselben acht Einheiten wie im Beispiel von Blatt 17
 * (Buchwert BV_i, extrapolierter Fehler E_i). Fehlerart nach Anhang XX Nr. 9.2
 * Fußnote 4 VO (EU) 2021/1060.
 */
const CASES: readonly [string, string, number, number, string, string][] = [
  ['Beispiel-Vorhaben 01', 'Förderprogramm A', 2150000, 12900, 'Auftragsvergabe', 'endgültig'],
  ['Beispiel-Vorhaben 02', 'Förderprogramm B', 1380000, 5500, 'Förderfähigkeit', 'endgültig'],
  ['Beispiel-Vorhaben 11', 'Förderprogramm A', 312000, 62400, 'Auftragsvergabe', 'endgültig'],
  ['Beispiel-Vorhaben 12', 'Förderprogramm C', 268000, 40200, 'Staatliche Beihilfe', 'vorläufig'],
  ['Beispiel-Vorhaben 13', 'Förderprogramm B', 195000, 19500, 'Förderfähigkeit', 'endgültig'],
  ['Beispiel-Vorhaben 14', 'Förderprogramm A', 150000, 12000, 'Förderfähigkeit', 'endgültig'],
  ['Beispiel-Vorhaben 15', 'Förderprogramm C', 124000, 6200, 'Auftragsvergabe', 'vorläufig'],
  ['Beispiel-Vorhaben 16', 'Förderprogramm B', 96000, 3840, 'Förderfähigkeit', 'endgültig'],
]
const caseCells: CellMap = Object.fromEntries(
  CASES.flatMap(([operation, programme, bookValue, error, type, status], index) => {
    const row = CASE_ROWS[index]!
    return [[`A${row}`, operation], [`B${row}`, programme], [`C${row}`, bookValue], [`D${row}`, error], [`F${row}`, type], [`G${row}`, status]]
  }),
)

/**
 * Erfundene Beispielwerte; sie stammen aus keiner Prüfung, Programm und Prüfbehörde
 * gibt es nicht. Geprüfte Ausgaben (J6): 6,2 Mio. € der vier hochwertigen Einheiten
 * und 12,4 Mio. € der 88 Einheiten der Zufallsschicht. Finanzkorrekturen (J8): die
 * endgültig festgestellten Fehler (162.540 € abzüglich 46.400 € vorläufig).
 */
const sample: CellMap = {
  W4: 'Beispielprogramm EFRE Musterland 2021–2027',
  W5: 'Prüfbehörde Musterland (Beispiel)',
  W6: 'Referat Beispiel',
  W7: 'Musterstadt',
  J4: '13.10.2026',
  J5: 'vorläufig',
  J6: 18600000,
  J7: 0,
  J8: 116140,
  A9: 'Beispiel: 432 Zahlungsanträge im Geschäftsjahr, abgestimmt mit SFC2021. Stichprobeneinheit ist die Ausgabe eines Vorhabens im Zahlungsantrag. MUS-Standardansatz nach Anhang II DelVO, Auswahl am 15.07.2026, Startzahl 4711. Die 12 negativen Werte und Nullwerte sind gesondert geprüft.',
  A18: 'Beispiel: Alle 92 Prüfberichte liegen vor, zwei davon im Entwurf. In acht Stichprobeneinheiten wurden finanzielle Feststellungen getroffen, dazu formelle Feststellungen ohne finanzielle Folgen zur Publizität.',
  A31: 'Beispiel: Hochrechnung nach Anhang II DelVO (MUS-Standardansatz); hochwertige Einheiten mit ihrem Fehler, Zufallsschicht mit der Summe der Fehlerquoten. Die Pauschale der technischen Hilfe ist nach Artikel 8 Absatz 5 DelVO einbezogen.',
  A45: 'Beispiel: Gesamtfehlerquote und obere Fehlergrenze liegen unter der Signifikanzschwelle von 2 %. Systembedingte oder anomale Fehler wurden nicht festgestellt. Die endgültig festgestellten Fehler sind korrigiert; die vorläufigen werden nach Abschluss der Anhörung korrigiert.',
  ...caseCells,
}

/**
 * Kopfzeile A6: Die Vorlage beginnt sie mit einem festen Programmnamen. Die
 * Webfassung setzt die Bezeichnung des Programms ein, die die Prüfbehörde angibt
 * (W4); der Rest der Zeile – ab „CCI“ – ist wie in der Vorlage.
 */
const adapted: readonly Adaptation[] = [
  {
    cell: 'A6',
    reason: 'Die Vorlage nennt in der Kopfzeile fest ein bestimmtes Programm; die Webfassung nennt das Programm der Prüfbehörde, die den Bericht erstellt.',
    fromTemplate: (shown, results) => (typeof shown === 'string' && shown.includes(HEAD_TAIL_START) ? `${headLead(results.W4)}${shown.slice(shown.indexOf(HEAD_TAIL_START))}` : templateNumber(shown)),
  },
  // Fehlerquote eines Falls mit Buchwert 0: Die Formel der Vorlage hat kein WENNFEHLER und zeigt #DIV/0!; die Webfassung zeigt keinen Wert und den Hinweis „case-book-value-zero“.
  ...CASE_ROWS.map((row) => ({
    cell: `E${row}`,
    reason: 'Bei Buchwert 0 zeigt die Vorlage den Fehlerwert #DIV/0! (die Formel fängt ihn nicht ab). Die Webfassung zeigt keinen Wert und weist den Fall als nicht bestimmbar aus.',
    fromTemplate: (shown: CellValue | boolean) => (shown === '#DIV/0!' ? null : templateNumber(shown)),
  })),
]

export const sheet = defineSheet({ id: '20_Druck_KOM', definition, compute, sample: { inputs: sample }, deviations, webHints, adapted, translations: { en } })
