// Auswahl vor dem Speichern der Kalenderdatei: Notizen kommen nur auf ausdrücklichen Wunsch hinein.
import { parseCalendarDay } from '@auditcore/common'
import { calendarFile } from '../calendar'
import { formatDeadline } from '../dates'
import { createText, type BookmarkTextOptions } from '../messages'
import type { BookmarkEntry } from '../model'
import { saveTextFile } from './download'
import { button, domId, el, openDialog } from './element'

/** Kennung der Anwendung, Sprache und eigene Texte der Kalenderdatei. */
export interface CalendarTextOptions extends BookmarkTextOptions {
  /** Kennung der Anwendung wie in `createBookmarks`; hält die Termine verschiedener Anwendungen auseinander. */
  app: string
  /** Zeitpunkt der Erstellung, z. B. für Tests; Standard ist jetzt. */
  now?: () => Date
}

/** Fristen als Text einer `.ics`-Datei; Notizen nur mit `notes: true`. */
export function calendarText(entries: readonly BookmarkEntry[], notes: boolean, options: CalendarTextOptions): string {
  const t = createText(options)
  const locale = options.locale ?? 'de'
  return calendarFile(entries, {
    app: options.app,
    now: options.now?.() ?? new Date(),
    notes,
    summary: (entry) => t('deadline', { date: entry.title }),
    description: (entry) => [
      ...(entry.source ? [t('source', { source: entry.source })] : []),
      // Der Termin ist ganztägig; eine Uhrzeit steht deshalb in der Beschreibung.
      ...(entry.deadline && !parseCalendarDay(entry.deadline) ? [t('deadline', { date: formatDeadline(entry.deadline, locale) })] : []),
    ],
  })
}

export function openCalendarDialog(entries: readonly BookmarkEntry[], options: CalendarTextOptions): { close(): void } {
  const t = createText(options)
  const id = domId('notes')
  const notes = el('input', { type: 'checkbox', id, class: 'fa-bookmark-check' })
  const save = button(
    t('calendarSave'),
    () => {
      saveTextFile(`${options.app}-fristen.ics`, calendarText(entries, notes.checked, options), 'text/calendar')
      dialog.close()
    },
    { tone: 'primary', icon: 'calendar' },
  )
  const body = [
    el('p', { class: 'fa-bookmark-text' }, t('calendarIntro', { count: entries.length })),
    el('label', { for: id, class: 'fa-bookmark-choice' }, notes, t('calendarNotes')),
    el('div', { class: 'fa-bookmark-actions' }, save),
  ]
  const dialog = openDialog(t('calendarTitle'), body, { closeLabel: t('close'), onClose: () => undefined })
  return dialog
}
