// Lebenslauf der Seite: Ausstehendes vor dem Verlassen schreiben, nach der Rückkehr abgleichen.

export interface PageHooks {
  leave(): void
  resume(): void
  unsaved(): boolean
}

/** Bindet die Merkliste an das Fenster; ohne Fenster (Server, Tests in Node) geschieht nichts. */
export function bindPage(hooks: PageHooks): () => void {
  if (typeof window === 'undefined') return () => undefined
  const onVisibility = (): void => (document.visibilityState === 'hidden' ? hooks.leave() : hooks.resume())
  const onShow = (event: PageTransitionEvent): void => {
    if (event.persisted) hooks.resume()
  }
  // Der Browser fragt nur nach, wenn wirklich etwas verloren ginge (Speicher voll, gesperrt, Konflikt).
  const onBeforeUnload = (event: BeforeUnloadEvent): void => {
    const unsaved = hooks.unsaved()
    hooks.leave()
    if (unsaved) event.preventDefault()
  }
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('pagehide', hooks.leave)
  window.addEventListener('pageshow', onShow)
  window.addEventListener('beforeunload', onBeforeUnload)
  return () => {
    document.removeEventListener('visibilitychange', onVisibility)
    window.removeEventListener('pagehide', hooks.leave)
    window.removeEventListener('pageshow', onShow)
    window.removeEventListener('beforeunload', onBeforeUnload)
  }
}
