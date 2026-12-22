// Einlesen einfacher Tabellendateien (CSV/TSV/Text) ohne Bibliothek.
// Trennzeichen werden erkannt (Semikolon, Tabulator, Komma); Zahlen im
// deutschen (1.234,56) und im englischen Format (1,234.56) werden gelesen.
// Nicht lesbare Zellen werden gezählt, nie still zu 0.

export type Delimiter = ';' | '\t' | ','

export interface ParsedTable {
  delimiter: Delimiter
  header: readonly string[]
  rows: readonly (readonly string[])[]
  /** Datenzeilen der Datei ohne Kopf- und Leerzeilen, auch wenn `rows` gekürzt ist (`parseTable` setzt den Wert immer). */
  totalRows?: number
  /** `true`, wenn `rows` wegen `maxRows` weniger Zeilen enthält als die Datei (`parseTable` setzt den Wert immer). */
  truncated?: boolean
}

/** Optionen für `parseTable`. */
export interface ParseTableOptions {
  /**
   * Höchstzahl der in Zellen zerlegten Datenzeilen (ohne Kopfzeile), Bruchzahlen
   * abgerundet. Weitere Zeilen werden nur gezählt (`totalRows`), nicht in
   * Zellen zerlegt; `truncated` meldet die Kürzung. `0` zerlegt keine Zeile und
   * zählt nur. Ohne Angabe, bei `NaN` und negativen Werten werden alle Zeilen
   * zerlegt.
   *
   * Gespart wird nur das Zerlegen in Zellen: Der Text wird weiterhin
   * vollständig gelesen und in Zeilen geteilt, sonst ließe sich `totalRows`
   * nicht angeben. Die Spaltenbreite ergibt sich aus Kopfzeile und
   * übernommenen Zeilen (ohne Kopfzeile mindestens aus der ersten Datenzeile);
   * breitere Zeilen jenseits von `maxRows` gehen nicht ein.
   */
  maxRows?: number
}

const CANDIDATES: readonly Delimiter[] = [';', '\t', ',']

/** Häufigstes Trennzeichen der ersten Zeile; eine Spalte ohne Trenner ergibt ';'. */
export function detectDelimiter(firstLine: string): Delimiter {
  let best: Delimiter = ';'
  let bestCount = 0
  for (const candidate of CANDIDATES) {
    const count = firstLine.split(candidate).length - 1
    if (count > bestCount) {
      best = candidate
      bestCount = count
    }
  }
  return best
}

/** Eine Zeile mit Anführungszeichen nach RFC 4180 (doppelte "" als Maskierung). */
export function splitLine(line: string, delimiter: Delimiter): string[] {
  const cells: string[] = []
  let current = ''
  let quoted = false
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index]
    if (quoted && char === '"' && line[index + 1] === '"') {
      current += '"'
      index += 1
    } else if (char === '"') {
      quoted = !quoted
    } else if (char === delimiter && !quoted) {
      cells.push(current.trim())
      current = ''
    } else {
      current += char
    }
  }
  cells.push(current.trim())
  return cells
}

/** Zeilenlimit aus den Optionen; fehlend, `NaN` oder negativ bedeutet „alle Zeilen“, `0` „nur zählen“. */
function rowLimit(maxRows: number | undefined, total: number): number {
  if (maxRows === undefined || Number.isNaN(maxRows) || maxRows < 0) return total
  return Math.min(total, Math.floor(maxRows))
}

/**
 * Text → Tabelle. `hasHeader` legt fest, ob die erste Zeile Spaltennamen
 * enthält; sonst heißen die Spalten „Spalte 1“, „Spalte 2“ …
 *
 * Mit `options.maxRows` werden nur so viele Datenzeilen in Zellen zerlegt
 * (der Text wird trotzdem vollständig in Zeilen geteilt); die Breite ergibt
 * sich aus Kopfzeile und übernommenen Zeilen, ohne Kopfzeile mindestens aus der
 * ersten Datenzeile. Breitere Zeilen jenseits von `maxRows` gehen nicht in die
 * Breite ein. Die Breite wird in einer
 * Schleife bestimmt (kein `Math.max(...zeilen)`), damit auch Dateien mit
 * Hunderttausenden Zeilen keinen `RangeError` auslösen.
 */
export function parseTable(
  text: string,
  hasHeader: boolean,
  columnLabel = 'Spalte',
  options: ParseTableOptions = {},
): ParsedTable {
  const lines = text.replace(/^\ufeff/, '').split(/\r?\n/).filter((line) => line.trim() !== '')
  const delimiter = detectDelimiter(lines[0] ?? '')
  const offset = hasHeader && lines.length > 0 ? 1 : 0
  const totalRows = lines.length - offset
  const kept = rowLimit(options.maxRows, totalRows)
  const firstLine = splitLine(lines[0] ?? '', delimiter)
  const first = offset === 1 ? firstLine : []
  const rows: string[][] = new Array<string[]>(kept)
  // Ohne Kopfzeile bestimmt die erste Datenzeile die Mindestbreite, auch bei maxRows 0.
  let width = lines.length > 0 ? firstLine.length : 0
  for (let index = 0; index < kept; index += 1) {
    const row = splitLine(lines[offset + index] ?? '', delimiter)
    if (row.length > width) width = row.length
    rows[index] = row
  }
  const header = Array.from({ length: width }, (_, index) => first[index] || `${columnLabel} ${index + 1}`)
  return { delimiter, header, rows, totalRows, truncated: kept < totalRows }
}

export type DecimalSeparator = ',' | '.'

/**
 * Zelle → Zahl mit ausdrücklichem Dezimaltrenner; der jeweils andere Trenner
 * gilt als Tausenderpunkt. Leer ergibt `null` (fehlend), Unlesbares
 * `undefined`. Währungszeichen, Leerzeichen und Klammern (negativ) werden
 * berücksichtigt.
 */
export function parseNumber(cell: string, decimal: DecimalSeparator): number | null | undefined {
  let text = cell.replace(/[\s\u00a0€$£]|EUR/g, '')
  if (text === '') return null
  const negative = /^\(.*\)$/.test(text)
  if (negative) text = text.slice(1, -1)
  if (!/^[-+]?[\d.,]*\d[\d.,]*(e[-+]?\d+)?$/i.test(text)) return undefined
  const grouping = decimal === ',' ? '.' : ','
  const plain = text.split(grouping).join('')
  if (plain.split(decimal).length > 2) return undefined
  const value = Number(decimal === ',' ? plain.replace(',', '.') : plain)
  if (!Number.isFinite(value)) return undefined
  return negative ? -value : value
}

/**
 * Dezimaltrenner einer Spalte: stehen beide Zeichen in einer Zelle, ist das
 * letzte der Dezimaltrenner; ein Trenner ohne genau drei Folgeziffern ist
 * ebenfalls eindeutig. Sonst entscheidet das Feldtrennzeichen (Semikolon →
 * Komma), die Oberfläche zeigt die Wahl an und lässt sie ändern.
 */
export function detectDecimal(cells: readonly string[], delimiter: Delimiter): DecimalSeparator {
  for (const cell of cells) {
    const comma = cell.lastIndexOf(',')
    const dot = cell.lastIndexOf('.')
    if (comma >= 0 && dot >= 0) return comma > dot ? ',' : '.'
    if (comma >= 0 && !/,\d{3}$/.test(cell)) return ','
    if (dot >= 0 && !/\.\d{3}$/.test(cell)) return '.'
  }
  return delimiter === ',' ? '.' : ','
}

export interface NumberColumn {
  values: (number | null)[]
  /** Zeilennummern (1-basiert, ohne Kopfzeile) mit unlesbarem Inhalt. */
  rejected: number[]
}

/** Eine Spalte als Zahlen; unlesbare Zellen werden verworfen und gemeldet. */
export function numberColumn(table: ParsedTable, column: number, decimal: DecimalSeparator): NumberColumn {
  const values: (number | null)[] = []
  const rejected: number[] = []
  table.rows.forEach((row, index) => {
    const parsed = parseNumber(row[column] ?? '', decimal)
    if (parsed === undefined) rejected.push(index + 1)
    else values.push(parsed)
  })
  return { values, rejected }
}

/** Zellen einer Spalte. */
export function columnCells(table: ParsedTable, column: number): string[] {
  return table.rows.map((row) => row[column] ?? '')
}

/** Index der ersten Spalte, deren nicht leere Zellen überwiegend (≥ 60 %) Zahlen sind; sonst 0. */
export function guessNumberColumn(table: ParsedTable): number {
  const sample = table.rows.slice(0, 50)
  for (let column = 0; column < table.header.length; column += 1) {
    const filled = sample.map((row) => row[column] ?? '').filter((cell) => cell.trim() !== '')
    const numeric = filled.filter((cell) => typeof parseNumber(cell, ',') === 'number').length
    if (filled.length > 0 && numeric / filled.length >= 0.6) return column
  }
  return 0
}
