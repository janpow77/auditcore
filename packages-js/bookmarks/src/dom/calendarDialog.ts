// Auswahl vor dem Speichern der Kalenderdatei: Notizen kommen nur auf ausdrücklichen Wunsch hinein.
import { parseCalendarDay } from '@auditcore/common'
import { calendarFile } from '../calendar'
import { formatDeadline, type BookmarkLocale } from '../dates'
import type { BookmarkText } from '../messages'
import type { BookmarkEntry } from '../model'
import { saveTextFile } from './download'
import { button, domId, el, openDialog } from './element'

export interface CalendarContext {
  app: string
  t: BookmarkText
  locale: BookmarkLocale
  now(): Date
}

/** Kalenderdatei in der Sprache der Oberfläche. */
export function calendarText(entries: readonly BookmarkEntry[], notes: boolean, { app, t, locale, now }: CalendarContext): string {
  return calendarFile(entries, {
    app,
    now: now(),
    notes,
    summary: (entry) => t('deadline', { date: entry.title }),
    description: (entry) => [
      ...(entry.source ? [t('source', { source: entry.source })] : []),
      // Der Termin ist ganztägig; eine Uhrzeit steht deshalb in der Beschreibung.
      ...(entry.deadline && !parseCalendarDay(entry.deadline) ? [t('deadline', { date: formatDeadline(entry.deadline, locale) })] : []),
    ],
  })
}

export function openCalendarDialog(entries: readonly BookmarkEntry[], context: CalendarContext): { close(): void } {
  const { t } = context
  const id = domId('notes')
  const notes = el('input', { type: 'checkbox', id, class: 'fa-bookmark-check' })
  const save = button(
    t('calendarSave'),
    () => {
      saveTextFile(`${context.app}-fristen.ics`, calendarText(entries, notes.checked, context), 'text/calendar')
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
