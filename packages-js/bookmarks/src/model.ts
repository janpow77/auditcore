// Datenmodell eines gemerkten Eintrags und die eine Prüfung, durch die alle Daten von
// außen laufen: Browserspeicher, Import, Übernahme alter Listen und Aufrufe der Anwendung.
import { parseCalendarDay } from '@auditcore/common'

/** Fassung des Datenmodells in Speicher und Exportdatei. */
export const SCHEMA_VERSION = 1

/** Höchstlängen in Zeichen; gelten für Speicher, Import und Oberfläche. */
export const LIMITS = { id: 300, title: 500, url: 2048, source: 200, status: 100, note: 10_000 } as const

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
}

/** Gemerkter Eintrag. */
export interface BookmarkEntry extends BookmarkTarget {
  /** Kennung des Stands; unbekannte Kennungen bleiben erhalten. */
  status: string
  note: string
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

function version(record: Record<string, unknown>): number {
  const value = record.version ?? 0
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) throw new FieldError('version')
  return value
}

function readEntry(record: Record<string, unknown>, defaults?: ParseDefaults): BookmarkEntry {
  const url = safeUrl(text(record, 'url', true))
  if (url === null || url.length > LIMITS.url) throw new FieldError('url')
  const createdAt = timestamp(record, 'createdAt', defaults?.now)
  const due = deadline(record)
  return {
    id: text(record, 'id', true),
    title: text(record, 'title', true),
    url,
    source: text(record, 'source', false, defaults ? '' : undefined),
    ...(due === undefined ? {} : { deadline: due }),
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

/** Nimmt nur die Angaben zum Gegenstand und kürzt Titel und Quelle auf die Höchstlänge. */
export function clipTarget(target: BookmarkTarget): BookmarkTarget {
  const { id, title, url, source, deadline: due } = target
  return { id, title: clip(title, LIMITS.title), url, source: clip(source, LIMITS.source), ...(due ? { deadline: due } : {}) }
}

const CONTENT_FIELDS = ['id', 'title', 'url', 'source', 'deadline', 'status', 'note'] as const

/** Gleicher Stand und gleiche Notiz, also gleiche Eingaben der Person? */
export function sameInput(left: BookmarkEntry, right: BookmarkEntry): boolean {
  return left.status === right.status && left.note === right.note
}

/** Gleicher Inhalt? Zeitpunkte und Fassung zählen nicht. */
export function sameContent(left: BookmarkEntry, right: BookmarkEntry): boolean {
  return CONTENT_FIELDS.every((field) => left[field] === right[field])
}
