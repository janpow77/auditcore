// Fristen als Kalenderdatei nach RFC 5545, je Frist ein ganztägiger Termin.
import { parseCalendarDay, toIsoDate } from '@auditcore/common'
import type { BookmarkEntry } from './model'

/** Texte und Umfang der Kalenderdatei. */
export interface CalendarOptions {
  app: string
  now: Date
  /** Notizen aufnehmen; sie verlassen damit den Browser. */
  notes: boolean
  /** Texte in der Sprache der Oberfläche. */
  summary(entry: BookmarkEntry): string
  /** Zeilen der Beschreibung ohne Notiz. */
  description(entry: BookmarkEntry): string[]
}

const encoder = new TextEncoder()

/** Maskiert Text nach RFC 5545, 3.3.11; Steuerzeichen außer Zeilenumbruch und Tabulator sind dort nicht erlaubt. */
function escapeText(text: string): string {
  const lines = text.replace(/\r\n?/g, '\n')
  const allowed = Array.from(lines).filter((char) => char === '\n' || char === '\t' || (char >= ' ' && char !== '\u007F'))
  return allowed
    .join('')
    .replace(/[\\;,]/g, '\\$&')
    .replace(/\n/g, '\\n')
}

/** Faltet nach höchstens 75 Bytes, ohne ein Zeichen zu zerteilen (RFC 5545, 3.1). */
function fold(line: string): string {
  const lines: string[] = []
  let current = ''
  let size = 0
  for (const char of line) {
    const bytes = encoder.encode(char).length
    if (size + bytes > 75) {
      lines.push(current)
      current = ' '
      size = 1
    }
    current += char
    size += bytes
  }
  return [...lines, current].join('\r\n')
}

/** Kennung, die für denselben Eintrag bei jedem Export gleich ist, auch wenn sich die Frist ändert. */
function uid(app: string, id: string): string {
  return `${app}-${encodeURIComponent(new TextDecoder().decode(encoder.encode(id)))}@auditcore-bookmarks`
}

const utcStamp = (value: Date): string => `${value.toISOString().slice(0, 19).replace(/[-:]/g, '')}Z`

function dayAfter(day: string): string {
  const next = new Date(`${day}T00:00:00Z`)
  next.setUTCDate(next.getUTCDate() + 1)
  return next.toISOString().slice(0, 10)
}

function event(entry: BookmarkEntry, options: CalendarOptions): string[] {
  const deadline = entry.deadline ?? ''
  const day = parseCalendarDay(deadline) ? deadline : toIsoDate(deadline)
  // Jenseits von 9999 gibt es kein gültiges Enddatum mehr.
  if (!day || day >= '9999-12-31') return []
  const description = [...options.description(entry), ...(options.notes && entry.note ? [entry.note] : [])].join('\n')
  return [
    'BEGIN:VEVENT',
    `UID:${uid(options.app, entry.id)}`,
    `DTSTAMP:${utcStamp(options.now)}`,
    `DTSTART;VALUE=DATE:${day.replaceAll('-', '')}`,
    `DTEND;VALUE=DATE:${dayAfter(day).replaceAll('-', '')}`,
    `SUMMARY:${escapeText(options.summary(entry))}`,
    ...(description ? [`DESCRIPTION:${escapeText(description)}`] : []),
    `URL:${entry.url}`,
    'TRANSP:TRANSPARENT',
    'END:VEVENT',
  ]
}

/** Kalenderdatei mit allen Einträgen, die eine Frist haben. */
export function calendarFile(entries: readonly BookmarkEntry[], options: CalendarOptions): string {
  const events = entries.flatMap((entry) => event(entry, options))
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//auditcore//bookmarks//DE', 'CALSCALE:GREGORIAN', ...events, 'END:VCALENDAR']
  return `${lines.map(fold).join('\r\n')}\r\n`
}
