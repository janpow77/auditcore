// Dünne React-Hülle: Sie hängt dieselbe Oberfläche ein und hält keinen eigenen Zustand.
import { useEffect, useRef, useSyncExternalStore, type ReactElement } from 'react'
import type { Bookmarks, BookmarksState } from './bookmarks'
import { mountBookmarkButton, type BookmarkButtonOptions, type MountedButton } from './dom/button'
import { mountBookmarkList, type BookmarkListOptions } from './dom/list'

/** Knopf „Merken“; Texte und Sprache gelten ab dem Einhängen. */
export function BookmarkButton(props: BookmarkButtonOptions): ReactElement {
  const host = useRef<HTMLSpanElement>(null)
  const mounted = useRef<MountedButton | null>(null)
  const latest = useRef(props)
  latest.current = props
  const { bookmarks, locale, target } = props
  useEffect(() => {
    if (!host.current) return undefined
    const button = mountBookmarkButton(host.current, latest.current)
    mounted.current = button
    return () => {
      mounted.current = null
      button.destroy()
    }
  }, [bookmarks, locale])
  useEffect(() => mounted.current?.update(target), [target])
  return <span ref={host} />
}

/** Merkliste; Texte, Sprache und Anfangssortierung gelten ab dem Einhängen. */
export function BookmarkList(props: BookmarkListOptions): ReactElement {
  const host = useRef<HTMLDivElement>(null)
  const latest = useRef(props)
  latest.current = props
  const { bookmarks, locale } = props
  useEffect(() => {
    if (!host.current) return undefined
    const list = mountBookmarkList(host.current, latest.current)
    return () => list.destroy()
  }, [bookmarks, locale])
  return <div ref={host} />
}

/** Aktueller Stand der Merkliste, z. B. für einen Zähler. */
export function useBookmarks(bookmarks: Bookmarks): BookmarksState {
  useEffect(() => bookmarks.start(), [bookmarks])
  const read = (): BookmarksState => bookmarks.getState()
  return useSyncExternalStore((listener) => bookmarks.subscribe(listener), read, read)
}
