// Fristen: Reine Kalendertage gelten bis zum Ende des Tages in der Zeitzone des Geräts.
import { formatDate, formatDateTime, parseCalendarDay } from '@auditcore/common'

export type BookmarkLocale = 'de' | 'en'

/** Zeitpunkt (ms), zu dem die Frist endet. */
export function deadlineTime(deadline: string): number {
  const day = parseCalendarDay(deadline)
  return day ? new Date(day.year, day.month - 1, day.day, 23, 59, 59, 999).getTime() : Date.parse(deadline)
}

/** Anzeige einer Frist; Kalendertage werden nicht in eine andere Zeitzone verschoben. */
export function formatDeadline(deadline: string, locale: BookmarkLocale): string {
  return parseCalendarDay(deadline) ? formatDate(deadline, { locale }) : formatDateTime(deadline, { locale })
}

/** Anzeige eines Zeitpunkts mit Uhrzeit. */
export function formatInstant(value: string, locale: BookmarkLocale): string {
  return formatDateTime(value, { locale })
}
