// Vertrag zwischen Kern und Speicher. Browserspeicher, Arbeitsspeicher und ein späterer
// Serverdienst erfüllen ihn gleich; test/storeContract.ts prüft jede Umsetzung.
import type { BookmarkEntry } from './model'

/**
 * Grund, aus dem ein Speicher nicht lesen oder schreiben konnte.
 * `newer`: Der Inhalt stammt aus einer neueren Fassung dieses Bausteins und bleibt unberührt.
 */
export type StoreFailure = 'full' | 'blocked' | 'newer' | 'corrupt' | 'unavailable'

/** Beiseitegelegter, nicht lesbarer Inhalt im Original. */
export interface SetAsideItem {
  key: string
  raw: string
}

/** Hinweis beim Laden; `count` = betroffene Einträge. */
export interface StoreIssue {
  code: StoreFailure
  count: number
}

/** Ergebnis des Ladens. Lesbare Einträge kommen auch dann, wenn andere beschädigt sind. */
export interface LoadResult {
  entries: BookmarkEntry[]
  issues: StoreIssue[]
  /** Alle bisher beiseitegelegten Inhalte. */
  setAside: SetAsideItem[]
}

/** Ergebnis eines Schreibzugriffs. Bei `conflict` steht in `current` der gespeicherte Eintrag. */
export type WriteResult =
  | { ok: true; entry: BookmarkEntry | null }
  | { ok: false; code: 'conflict'; current: BookmarkEntry | null }
  | { ok: false; code: StoreFailure }

/** Änderung von außen: ein Eintrag (gelöscht = `null`) oder „alles neu laden“. */
export type StoreChange = { type: 'entry'; id: string; entry: BookmarkEntry | null } | { type: 'reload' }

/**
 * Austauschbarer Speicher; alle Zugriffe sind asynchron.
 *
 * - `save` schreibt nur, wenn die gespeicherte Fassung `expectedVersion` ist (`null`: Eintrag
 *   darf nicht vorhanden sein). Andernfalls `conflict`, ohne etwas zu ändern.
 * - Der Speicher vergibt die neue Fassung. Sie ist größer als `expectedVersion` und als
 *   `entry.version`; damit wird auch ein wiederhergestellter Eintrag nicht mit einem alten verwechselt.
 * - `remove` prüft die Fassung ebenso. Ein bereits fehlender Eintrag gilt als gelöscht.
 * - `observe` meldet Änderungen anderer Fenster oder Geräte, nicht die eigenen, und immer den
 *   derzeit gespeicherten Stand, nie einen inzwischen überholten.
 * - Fehler kommen als Ergebnis; ein geworfener Fehler zählt als `unavailable`.
 */
export interface BookmarkStore {
  /** `true`, wenn `save` schon vor der Rückgabe des Versprechens geschrieben hat (sicher beim Verlassen der Seite). */
  readonly writesImmediately?: boolean
  load(): Promise<LoadResult>
  save(entry: BookmarkEntry, expectedVersion: number | null): Promise<WriteResult>
  remove(id: string, expectedVersion: number): Promise<WriteResult>
  observe(listener: (change: StoreChange) => void): () => void
}

/** Gemeinsame Fassungsprüfung für Schreibzugriffe; `null` = Schreiben erlaubt. */
export function versionConflict(current: BookmarkEntry | null, expectedVersion: number | null): WriteResult | null {
  return (current?.version ?? null) === expectedVersion ? null : { ok: false, code: 'conflict', current }
}

/** Nächste Fassung nach dem Vertrag. */
export function nextVersion(entry: BookmarkEntry, expectedVersion: number | null): number {
  return Math.max(entry.version, expectedVersion ?? 0) + 1
}
