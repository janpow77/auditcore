import { describe, expect, it } from 'vitest'
import { calendarText } from '../src/index'
import type { BookmarkEntry } from '../src/model'
import { entry, NOW } from './helpers'

const build = (entries: BookmarkEntry[], notes = false): string => calendarText(entries, notes, { app: 'test', now: () => NOW })
const unfold = (text: string): string[] => text.replace(/\r\n /g, '').split('\r\n')
const line = (text: string, name: string): string | undefined => unfold(text).find((candidate) => candidate.startsWith(name))

describe('Kalenderdatei', () => {
  it('enthält ganztägige Termine mit dem Folgetag als Ende, nur für Einträge mit Frist', () => {
    const text = build([entry('a', { deadline: '2026-12-31' }), entry('b')])
    expect(unfold(text)).toEqual([
      'BEGIN:VCALENDAR',
      'VERSION:2.0',
      'PRODID:-//auditcore//bookmarks//DE',
      'CALSCALE:GREGORIAN',
      'BEGIN:VEVENT',
      'UID:test-a@auditcore-bookmarks',
      'DTSTAMP:20260504T100000Z',
      'DTSTART;VALUE=DATE:20261231',
      'DTEND;VALUE=DATE:20270101',
      'SUMMARY:Frist: Beispiel a',
      'DESCRIPTION:Quelle: Musterportal',
      'URL:https://example.org/a',
      'TRANSP:TRANSPARENT',
      'END:VEVENT',
      'END:VCALENDAR',
      '',
    ])
  })

  it('maskiert Sonderzeichen; ein Titel kann keine eigenen Zeilen einschleusen', () => {
    const text = build([entry('a', { deadline: '2026-06-01', title: 'A;B,C\\D\r\nEND:VEVENT\u0007', note: 'x\ny' })], true)
    expect(line(text, 'SUMMARY')).toBe('SUMMARY:Frist: A\\;B\\,C\\\\D\\nEND:VEVENT')
    expect(line(text, 'DESCRIPTION')).toBe('DESCRIPTION:Quelle: Musterportal\\nx\\ny')
    expect(unfold(text).filter((candidate) => candidate === 'END:VEVENT')).toHaveLength(1)
  })

  it('faltet nach höchstens 75 Bytes und zerteilt kein Zeichen', () => {
    const title = 'Größe 😀 '.repeat(40)
    const text = build([entry('a', { deadline: '2026-06-01', title })])
    for (const part of text.split('\r\n')) expect(new TextEncoder().encode(part).length).toBeLessThanOrEqual(75)
    expect(text).not.toContain('\uFFFD')
    expect(line(text, 'SUMMARY')).toBe(`SUMMARY:Frist: ${title}`)
  })

  it('behält die Kennung bei geänderter Frist und unterscheidet Einträge', () => {
    const ids = (deadline: string): (string | undefined)[] => ['ä 1', 'ä 2'].map((id) => line(build([entry(id, { deadline })]), 'UID'))
    expect(ids('2026-06-01')).toEqual(ids('2026-07-01'))
    expect(new Set(ids('2026-06-01')).size).toBe(2)
  })

  it('nimmt Notizen nur auf Wunsch auf und nennt eine Uhrzeit in der Beschreibung', () => {
    const item = entry('a', { deadline: '2026-06-01T22:30:00Z', note: 'geheim' })
    expect(build([item])).not.toContain('geheim')
    expect(line(build([item]), 'DTSTART')).toBe('DTSTART;VALUE=DATE:20260602')
    expect(line(build([item]), 'DESCRIPTION')).toContain('00:30')
  })

  it('folgt Sprache und eigenen Texten der Anwendung', () => {
    const item = entry('a', { deadline: '2026-06-01' })
    const english = calendarText([item], false, { app: 'test', locale: 'en', now: () => NOW })
    expect(line(english, 'SUMMARY')).toBe('SUMMARY:Deadline: Beispiel a')
    const own = calendarText([item], false, { app: 'test', messages: { deadline: 'Abgabe {date}' } })
    expect(line(own, 'SUMMARY')).toBe('SUMMARY:Abgabe Beispiel a')
    expect(line(own, 'DESCRIPTION')).toBe('DESCRIPTION:Quelle: Musterportal')
  })
})
