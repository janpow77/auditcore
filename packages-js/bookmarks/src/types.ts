// Öffentlicher Vertrag der Merkliste; die Umsetzung steht in bookmarks.ts.
import type { EntrySaveState } from './entrySync'
import type { LegacyConverter, LegacyOptions } from './legacy'
import type { BookmarkEntry, BookmarkTarget } from './model'
import type { BookmarkStatus } from './statuses'
import type { BookmarkStore, SetAsideItem, StoreFailure, StoreIssue } from './store'
import type { AddResult, BookmarkRefresh } from './target'
import type { ImportCheck, ImportPreview } from './transfer'

/** Einstellungen der Merkliste. */
export interface BookmarksOptions {
  /** Kennung der Anwendung; steht in der Exportdatei und wird beim Import verglichen. */
  app: string
  store: BookmarkStore
  /** Stände der Anwendung; der erste gilt für neue Einträge. */
  statuses?: readonly BookmarkStatus[]
  /** Tipppause bis zum Speichern der Notiz in ms (Standard 600). */
  noteDelayMs?: number
  /** Uhr für Tests. */
  now?: () => Date
}

/** Gesamter Speicherstand; `code` nennt den Grund bei `failed`. */
export interface SaveSummary {
  state: 'idle' | EntrySaveState
  code: StoreFailure | null
}

/** Unveränderlicher Stand der Merkliste; gleiche Referenz bis zur nächsten Änderung. */
export interface BookmarksState {
  /** `false`, bis der Speicher einmal gelesen wurde. */
  ready: boolean
  entries: readonly BookmarkEntry[]
  save: SaveSummary
  /** Hinweise des letzten Ladens. */
  issues: readonly StoreIssue[]
  setAside: readonly SetAsideItem[]
  /** Gelöschte Einträge, die sich wiederherstellen lassen; der letzte steht am Ende. */
  removed: readonly BookmarkEntry[]
  /** Eintrag, der nicht gelöscht wurde, weil er anderswo geändert worden ist. */
  refusedRemoval: BookmarkEntry | null
}

/** Speicherstand und mögliche fremde Fassung eines Eintrags. */
export interface EntryStatus {
  state: EntrySaveState
  code: StoreFailure | null
  /** Nur bei `conflict`: gespeicherte Fassung, `null` = dort gelöscht. */
  theirs: BookmarkEntry | null
  /** Liegt irgendeine Fassung im Speicher? `false`, solange das erste Schreiben aussteht. */
  stored: boolean
}

/** `new` übernimmt nur neue Einträge, `replace` ersetzt zusätzlich abweichende. */
export type ImportMode = 'new' | 'replace'

/** Ergebnis der Übernahme; `failed` wurde nicht übernommen und ist unverändert. */
export interface ImportResult {
  added: number
  replaced: number
  failed: number
  code: StoreFailure | 'changed' | null
}

/** Merkliste einer Seite; je Seite genügt eine. */
export interface Bookmarks {
  readonly app: string
  readonly statuses: readonly BookmarkStatus[]
  getState(): BookmarksState
  subscribe(listener: () => void): () => void
  /** Lädt und beobachtet den Speicher; Rückgabe beendet das. Mehrfach aufrufbar. */
  start(): () => void
  get(id: string): BookmarkEntry | undefined
  status(id: string): EntryStatus
  /**
   * Merkt einen Gegenstand; ein eben gelöschter Eintrag kommt mit seiner Notiz zurück. Wirft nicht:
   * Unpassende Nebenangaben fehlen und stehen in `omitted`.
   */
  add(target: BookmarkTarget): AddResult
  setStatus(id: string, status: string): void
  /** Übernimmt die Notiz sofort in die Anzeige und speichert sie nach einer Tipppause. */
  setNote(id: string, note: string): void
  /**
   * Frischt Titel, Adresse, Quelle, Art, Frist und Eckdaten eines gemerkten Eintrags auf. Fehlendes,
   * Leeres und Unpassendes ersetzt nie Vorhandenes; nur `removeDeadline` löscht eine Frist, zu der
   * keine neue vorliegt. `false`: nicht gemerkt oder mindestens eine Angabe war unpassend.
   */
  refreshTarget(target: BookmarkRefresh, options?: { removeDeadline?: boolean }): boolean
  /**
   * Kennzeichnet die Quelle als nicht mehr verfügbar, seit `since` (`JJJJ-MM-TT`) oder heute. Ohne
   * `since` bleibt ein schon vermerkter Tag stehen. Der Eintrag wird dadurch nie gelöscht.
   */
  markUnavailable(id: string, since?: string): void
  /** Hebt die Kennzeichnung wieder auf. */
  markAvailable(id: string): void
  remove(id: string): void
  /** Stellt den zuletzt gelöschten Eintrag oder den mit dieser Kennung wieder her. */
  undoRemove(id?: string): BookmarkEntry | null
  /** Verzichtet auf das Wiederherstellen und schließt den Hinweis. */
  dismissRemoved(): void
  /** Schließt den Hinweis auf beiseitegelegte Einträge; ihr Inhalt bleibt gespeichert. */
  dismissSetAside(): Promise<void>
  resolveConflict(id: string, choice: 'mine' | 'theirs'): void
  /** Schreibt Ausstehendes und Fehlgeschlagenes sofort; `true`, wenn danach alles gespeichert ist. */
  flush(): Promise<boolean>
  /** Gleicht mit dem Speicher ab. */
  refresh(): Promise<void>
  exportJson(): string
  previewImport(text: string): ImportCheck
  previewLegacy<T>(items: readonly T[], convert: LegacyConverter<T>, options?: LegacyOptions): ImportPreview
  applyImport(preview: ImportPreview, mode: ImportMode): Promise<ImportResult>
}
