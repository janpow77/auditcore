// Hinweise über der Liste: Speicherprobleme, beiseitegelegte Inhalte, Rückgängig nach dem Entfernen.
import type { Bookmarks, BookmarksState } from '../types'
import type { BookmarkMessageKey, BookmarkText } from '../messages'
import type { StoreFailure } from '../store'
import { button, el, setText } from './element'

const ISSUES: Partial<Record<StoreFailure, BookmarkMessageKey>> = {
  blocked: 'issueBlocked',
  unavailable: 'issueUnavailable',
  newer: 'issueNewer',
  corrupt: 'issueCorrupt',
}

export interface Notices {
  node: HTMLElement
  update(state: BookmarksState): void
  focusUndo(): void
}

export interface NoticeActions {
  undo(): void
  dismiss(): void
  saveAside(): void
  dismissAside(): void
}

/** Beständige Hinweise des Speichers; neu aufgebaut nur bei geändertem Inhalt. */
function storageNotices(t: BookmarkText, actions: NoticeActions): { node: HTMLElement; update(state: BookmarksState): void } {
  const alerts = el('div', { role: 'alert' })
  const count = el('span')
  const close = button(t('dismiss'), actions.dismissAside)
  let open: string[] = []
  const secured = new Set<string>()
  const save = button(t('setAsideDownload'), () => {
    actions.saveAside()
    open.forEach((key) => secured.add(key))
    offerClose()
  })
  // Schließen erst anbieten, wenn alles Offene gesichert ist; ein neuer Eintrag verlangt erneutes Sichern.
  const offerClose = (): void => {
    const allowed = open.every((key) => secured.has(key))
    if (!allowed && document.activeElement === close) save.focus()
    close.hidden = !allowed
  }
  const aside = el('div', { class: 'fa-bookmark-notice' }, count, el('div', { class: 'fa-bookmark-actions' }, save, close))
  let shown = ''
  return {
    node: el('div', {}, alerts, aside),
    update(state) {
      const texts = state.issues.map(({ code, count: affected }) => t(ISSUES[code] ?? 'issueUnavailable', { count: affected }))
      if (texts.join('\n') !== shown) {
        shown = texts.join('\n')
        alerts.replaceChildren(...texts.map((text) => el('p', { class: 'fa-bookmark-notice fa-bookmark-notice--alert' }, text)))
      }
      open = state.setAside.filter(({ dismissed }) => !dismissed).map(({ key }) => key)
      aside.hidden = open.length === 0
      setText(count, t('setAside', { count: open.length }))
      offerClose()
    },
  }
}

export function createNotices(t: BookmarkText, actions: NoticeActions): Notices {
  const storage = storageNotices(t, actions)
  const text = el('span')
  const undo = button(t('undo'), actions.undo, { tone: 'primary' })
  const bar = el('div', { class: 'fa-bookmark-notice' }, text, el('div', { class: 'fa-bookmark-actions' }, undo, button(t('dismiss'), actions.dismiss)))
  return {
    node: el('div', { class: 'fa-bookmark-notices' }, storage.node, bar),
    focusUndo: () => undo.focus(),
    update(state) {
      storage.update(state)
      const last = state.removed.at(-1)
      bar.hidden = !last && !state.refusedRemoval
      undo.hidden = !last
      if (state.refusedRemoval) setText(text, t('removalRefused', { title: state.refusedRemoval.title }))
      else if (last) setText(text, t('removed', { title: last.title }))
      if (last) undo.setAttribute('aria-label', t('undoOf', { title: last.title }))
    },
  }
}

/** Anzeige des gesamten Speicherstands mit „Erneut speichern“. */
export function createSaveLine(bookmarks: Bookmarks, t: BookmarkText, textOf: (state: BookmarksState) => string): { node: HTMLElement; update(state: BookmarksState): void } {
  const text = el('span', { tabindex: '-1' })
  const retry = button(t('retry'), () => {
    // Die Schaltfläche verschwindet beim Speichern; der Fokus wartet auf dem Speicherstand daneben.
    text.focus()
    void bookmarks.flush().then(() => {
      if (!retry.hidden && document.activeElement === text) retry.focus()
    })
  })
  return {
    node: el('div', { class: 'fa-bookmark-saveline' }, text, retry),
    update(state) {
      setText(text, textOf(state))
      text.classList.toggle('fa-bookmark-error', state.save.state === 'failed' || state.save.state === 'conflict')
      retry.hidden = state.save.state !== 'failed'
    },
  }
}
