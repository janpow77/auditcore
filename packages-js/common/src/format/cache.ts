/**
 * Zwischenspeicher für `Intl`-Formatierer. Ein `Intl.NumberFormat` anzulegen
 * kostet ein Vielfaches des Formatierens selbst (gemessen rund 30 µs gegenüber
 * unter 1 µs); Listen und Hochrechnungen mit Tausenden Zellen formatieren mit
 * wenigen, immer gleichen Einstellungen. Schlüssel sind Sprach-Tag und Optionen.
 * Formatierer sind unveränderlich, das Teilen zwischen Aufrufen ändert keine
 * Ausgabe.
 */

/** Obergrenze je Speicher; danach wird geleert (Schutz bei frei gewählten Optionen). */
const LIMIT = 256

function cached<T>(store: Map<string, T>, locale: string, options: object | undefined, create: () => T): T {
  const key = `${locale}|${options === undefined ? '' : JSON.stringify(options)}`
  const found = store.get(key)
  if (found !== undefined) return found
  const created = create()
  if (store.size >= LIMIT) store.clear()
  store.set(key, created)
  return created
}

const numberFormats = new Map<string, Intl.NumberFormat>()
const dateTimeFormats = new Map<string, Intl.DateTimeFormat>()
const relativeTimeFormats = new Map<string, Intl.RelativeTimeFormat>()

/** Gemeinsamer `Intl.NumberFormat` für Sprach-Tag und Optionen. */
export function numberFormat(locale: string, options?: Intl.NumberFormatOptions): Intl.NumberFormat {
  return cached(numberFormats, locale, options, () => new Intl.NumberFormat(locale, options))
}

/**
 * Gemeinsamer `Intl.DateTimeFormat`; nur mit ausdrücklicher Zeitzone verwenden,
 * sonst hinge der gespeicherte Formatierer an der Zeitzone beim ersten Aufruf.
 */
export function dateTimeFormat(locale: string, options: Intl.DateTimeFormatOptions & { timeZone: string }): Intl.DateTimeFormat {
  return cached(dateTimeFormats, locale, options, () => new Intl.DateTimeFormat(locale, options))
}

/** Gemeinsamer `Intl.RelativeTimeFormat` für Sprach-Tag und Optionen. */
export function relativeTimeFormat(locale: string, options?: Intl.RelativeTimeFormatOptions): Intl.RelativeTimeFormat {
  return cached(relativeTimeFormats, locale, options, () => new Intl.RelativeTimeFormat(locale, options))
}
