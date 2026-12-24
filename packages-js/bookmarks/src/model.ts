// Datenmodell eines gemerkten Eintrags und die eine Prüfung, durch die alle Daten von
// außen laufen: Browserspeicher, Import, Übernahme alter Listen und Aufrufe der Anwendung.
import { parseCalendarDay } from '@auditcore/common'

/** Fassung des Datenmodells in Speicher und Exportdatei. */
export const SCHEMA_VERSION = 1

/** Höchstlängen in Zeichen; gelten für Speicher, Import und Oberfläche. */
export const LIMITS = { id: 300, title: 500, url: 2048, source: 200, status: 100, note: 10_000 } as const

/** Grenzen der Eckdaten: Anzahl der Paare und Zeichen je Bezeichnung und Wert. */
export const DETAIL_LIMITS = { count: 12, label: 100, value: 500 } as const

/** Ein Paar der Eckdaten, z. B. „Zimmer“ und „3“; nur Text. */
export interface BookmarkDetail {
  label: string
  value: string
}

/** Was die Anwendung über einen merkbaren Gegenstand weiß. */
export interface BookmarkTarget {
  /** Stabile Kennung aus der Anwendung; sie darf sich zwischen Abrufen nicht ändern. */
  id: string
  title: string
  /** Vollständige Adresse, nur http oder https. */
  url: string
  /** Herkunft, z. B. Name des Portals. */
  source: string
  /** Frist als `JJJJ-MM-TT` oder als Zeitpunkt mit Zeitzone (ISO 8601). */
  deadline?: string
  /**
   * Eckdaten in Anzeigereihenfolge, höchstens 12 Paare mit eindeutiger Bezeichnung. Sie halten
   * den Eintrag verständlich, wenn die Ursprungsseite verschwindet.
   */
  details?: readonly BookmarkDetail[]
}

/** Gemerkter Eintrag. */
export interface BookmarkEntry extends BookmarkTarget {
  /** Kennung des Stands; unbekannte Kennungen bleiben erhalten. */
  status: string
  note: string
  /** Tag (`JJJJ-MM-TT`), seit dem die Anwendung die Quelle als nicht mehr verfügbar kennzeichnet. */
  unavailableSince?: string
  /** Zeitpunkte in ISO 8601 (UTC). */
  createdAt: string
  updatedAt: string
  /** Fassung des Eintrags; vergibt der Speicher, sie steigt mit jedem Schreiben. */
  version: number
}

/** Eintrag vor der Prüfung; fehlende Angaben werden ergänzt. */
export type BookmarkCandidate = BookmarkTarget & Partial<Omit<BookmarkEntry, keyof BookmarkTarget>>

/** Feld, an dem die Prüfung gescheitert ist. */
export type BookmarkField = keyof BookmarkEntry | 'entry'

/** Ergebnis der Prüfung: Eintrag oder das erste fehlerhafte Feld. */
export type ParseResult = { ok: true; entry: BookmarkEntry } | { ok: false; field: BookmarkField }

/** Ergänzungen für fehlende Angaben. */
export interface ParseDefaults {
  status: string
  now: string
}

class FieldError extends Error {
  constructor(readonly field: BookmarkField) {
    super(field)
  }
}

function text(record: Record<string, unknown>, field: keyof typeof LIMITS, required: boolean, fallback?: string): string {
  const value = record[field] ?? fallback
  if (typeof value !== 'string' || value.length > LIMITS[field]) throw new FieldError(field)
  if (required && value.trim() === '') throw new FieldError(field)
  return value
}

/** Normalisierte Adresse oder `null`, wenn sie nicht vollständig oder nicht http/https ist. */
export function safeUrl(value: string): string | null {
  if (!/^https?:\/\//i.test(value.trim())) return null
  try {
    const url = new URL(value.trim())
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : null
  } catch {
    return null
  }
}

function timestamp(record: Record<string, unknown>, field: 'createdAt' | 'updatedAt', fallback?: string): string {
  const value = record[field] ?? fallback
  if (typeof value !== 'string' || !ISO_INSTANT.test(value) || Number.isNaN(Date.parse(value))) throw new FieldError(field)
  return new Date(value).toISOString()
}

const ISO_INSTANT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,9})?)?(Z|[+-]\d{2}:\d{2})$/

/** Ist der Text eine gültige Frist (`JJJJ-MM-TT` oder Zeitpunkt mit Zeitzone)? */
export function isDeadline(value: string): boolean {
  const day = parseCalendarDay(value.slice(0, 10))
  if (!day) return false
  return value.length === 10 || (ISO_INSTANT.test(value) && !Number.isNaN(Date.parse(value)))
}

function deadline(record: Record<string, unknown>): string | undefined {
  const value = record.deadline
  if (value === undefined || value === null || value === '') return undefined
  if (typeof value !== 'string' || !isDeadline(value)) throw new FieldError('deadline')
  return value
}

function isDetailText(value: unknown, max: number): value is string {
  return typeof value === 'string' && value.trim() !== '' && value.length <= max
}

function details(record: Record<string, unknown>): BookmarkDetail[] | undefined {
  const value = record.details
  if (value === undefined || value === null) return undefined
  if (!Array.isArray(value) || value.length > DETAIL_LIMITS.count) throw new FieldError('details')
  const pairs = value.map((pair: Partial<Record<keyof BookmarkDetail, unknown>> | null) => {
    if (!isDetailText(pair?.label, DETAIL_LIMITS.label) || !isDetailText(pair.value, DETAIL_LIMITS.value)) throw new FieldError('details')
    return { label: pair.label, value: pair.value }
  })
  if (new Set(pairs.map(({ label }) => label)).size !== pairs.length) throw new FieldError('details')
  return pairs.length > 0 ? pairs : undefined
}

function unavailableSince(record: Record<string, unknown>): string | undefined {
  const value = record.unavailableSince
  if (value === undefined || value === null) return undefined
  if (typeof value !== 'string' || value.length !== 10 || !parseCalendarDay(value)) throw new FieldError('unavailableSince')
  return value
}

function version(record: Record<string, unknown>): number {
  const value = record.version ?? 0
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) throw new FieldError('version')
  return value
}

/** Fehlende Angaben sollen als Schlüssel gar nicht erst entstehen. */
function withoutUndefined<T extends object>(value: T): Partial<T> {
  return Object.fromEntries(Object.entries(value).filter(([, item]) => item !== undefined)) as Partial<T>
}

function readEntry(record: Record<string, unknown>, defaults?: ParseDefaults): BookmarkEntry {
  const url = safeUrl(text(record, 'url', true))
  if (url === null || url.length > LIMITS.url) throw new FieldError('url')
  const createdAt = timestamp(record, 'createdAt', defaults?.now)
  const optional = { deadline: deadline(record), details: details(record), unavailableSince: unavailableSince(record) }
  return {
    id: text(record, 'id', true),
    title: text(record, 'title', true),
    url,
    source: text(record, 'source', false, defaults ? '' : undefined),
    ...withoutUndefined(optional),
    status: text(record, 'status', true, defaults?.status),
    note: text(record, 'note', false, defaults ? '' : undefined),
    createdAt,
    updatedAt: timestamp(record, 'updatedAt', defaults ? createdAt : undefined),
    version: version(record),
  }
}

/**
 * Prüft einen unbekannten Wert und baut den Eintrag nur aus den bekannten Feldern neu auf.
 * Ohne `defaults` müssen alle Pflichtfelder vorhanden sein (Speicher und Import).
 */
export function parseEntry(value: unknown, defaults?: ParseDefaults): ParseResult {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) return { ok: false, field: 'entry' }
  try {
    return { ok: true, entry: readEntry(value as Record<string, unknown>, defaults) }
  } catch (error) {
    if (error instanceof FieldError) return { ok: false, field: error.field }
    throw error
  }
}

/** Kürzt nach UTF-16-Einheiten (wie `length`), ohne ein Zeichen zu zerteilen. */
function clip(value: string, max: number): string {
  return value.length > max ? `${value.slice(0, max - 1).replace(/[\uD800-\uDBFF]$/, '')}…` : value
}

function clipDetails(pairs: readonly BookmarkDetail[] | null | undefined): BookmarkDetail[] {
  return (pairs ?? [])
    .filter(({ label, value }) => label?.trim() && value?.trim())
    .map(({ label, value }) => ({ label: clip(label, DETAIL_LIMITS.label), value: clip(value, DETAIL_LIMITS.value) }))
}

/** Nimmt nur die Angaben zum Gegenstand, kürzt Texte auf die Höchstlänge und lässt leere Eckdaten weg. */
export function clipTarget(target: BookmarkTarget): BookmarkTarget {
  const { id, title, url, source, deadline: due } = target
  const pairs = clipDetails(target.details)
  return {
    id,
    title: clip(title, LIMITS.title),
    url,
    source: clip(source, LIMITS.source),
    ...(due ? { deadline: due } : {}),
    ...(pairs.length > 0 ? { details: pairs } : {}),
  }
}

/** Neue Angaben zu einem gemerkten Gegenstand; was fehlt oder leer ist, bleibt wie gemerkt. */
export type BookmarkRefresh = Pick<BookmarkTarget, 'id'> & Partial<BookmarkTarget>

/** Vorhandene Eckdaten behalten Platz und, ohne neuen Wert, ihren Inhalt; neue kommen ans Ende, solange Platz ist. */
function mergeDetails(old: readonly BookmarkDetail[], fresh: readonly BookmarkDetail[]): BookmarkDetail[] {
  const values = new Map(fresh.map(({ label, value }) => [label, value]))
  const known = new Set(old.map(({ label }) => label))
  const kept = old.map(({ label, value }) => ({ label, value: values.get(label) ?? value }))
  return [...kept, ...fresh.filter(({ label }) => !known.has(label))].slice(0, Math.max(old.length, DETAIL_LIMITS.count))
}

/** Frischt die Angaben der Anwendung auf; Leeres und Fehlendes ersetzt nie Vorhandenes. */
export function refreshEntry(entry: BookmarkEntry, fresh: BookmarkRefresh, removeDeadline: boolean): ParseResult {
  const pick = (next: string | null | undefined, old: string): string => (next?.trim() ? next : old)
  const { deadline: oldDeadline, ...rest } = entry
  const target = clipTarget({
    id: entry.id,
    title: pick(fresh.title, entry.title),
    url: pick(fresh.url, entry.url),
    source: pick(fresh.source, entry.source),
    deadline: fresh.deadline || (removeDeadline ? undefined : oldDeadline),
    details: mergeDetails(entry.details ?? [], clipDetails(fresh.details)),
  })
  return parseEntry({ ...rest, ...target })
}

/** Gleicher Stand und gleiche Notiz, also gleiche Eingaben der Person? */
export function sameInput(left: BookmarkEntry, right: BookmarkEntry): boolean {
  return left.status === right.status && left.note === right.note
}

/** Angaben der Anwendung; im Unterschied zu Stand und Notiz nie Anlass für einen Konflikt. */
const TARGET_FIELDS = ['title', 'url', 'source', 'deadline', 'details', 'unavailableSince'] as const

function sameField(left: BookmarkEntry, right: BookmarkEntry, field: (typeof TARGET_FIELDS)[number]): boolean {
  return left[field] === right[field] || (field === 'details' && JSON.stringify(left.details) === JSON.stringify(right.details))
}

/** Gleicher Inhalt? Zeitpunkte und Fassung zählen nicht. */
export function sameContent(left: BookmarkEntry, right: BookmarkEntry): boolean {
  return left.id === right.id && sameInput(left, right) && TARGET_FIELDS.every((field) => sameField(left, right, field))
}

/**
 * Setzt eigene, noch nicht gespeicherte Änderungen auf eine fremde Fassung auf. Vorausgesetzt ist,
 * dass Stand und Notiz nur auf einer Seite geändert wurden.
 */
export function rebaseEntry(base: BookmarkEntry, mine: BookmarkEntry, theirs: BookmarkEntry): BookmarkEntry {
  const input = sameInput(mine, base) ? theirs : mine
  const merged: BookmarkEntry = { ...theirs, status: input.status, note: input.note, updatedAt: input.updatedAt }
  for (const field of TARGET_FIELDS) {
    if (sameField(mine, base, field)) continue
    if (mine[field] === undefined) delete (merged as Partial<BookmarkEntry>)[field]
    else Object.assign(merged, { [field]: mine[field] })
  }
  return merged
}
