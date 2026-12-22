/**
 * Kleine Helfer zu `styles/motion.css`: nur, was CSS allein nicht kann.
 * Dauern folgen `--fa-motion-speed`; bei 0 oder reduzierter Bewegung gilt sofort der Endzustand.
 */
const EASE_OUT = 'cubic-bezier(0.2, 0.8, 0.2, 1)'

/** Skalierung aller Dauern, 0 = ohne Bewegung. */
export function motionSpeed(): number {
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return 0
  const raw = getComputedStyle(document.documentElement).getPropertyValue('--fa-motion-speed').trim()
  const speed = raw === '' ? 1 : Number(raw)
  return Number.isFinite(speed) && speed >= 0 ? speed : 1
}

function play(element: HTMLElement, frames: Keyframe[], milliseconds: number): void {
  const duration = milliseconds * motionSpeed()
  if (duration > 0 && typeof element.animate === 'function') element.animate(frames, { duration, easing: EASE_OUT })
}

/** Führt `change` aus und lässt das Element sichtbar an seinen neuen Platz rutschen. */
export function animateMove(element: HTMLElement, change: () => void): void {
  const before = element.getBoundingClientRect()
  change()
  const after = element.getBoundingClientRect()
  const x = before.left - after.left
  const y = before.top - after.top
  if (x !== 0 || y !== 0) play(element, [{ transform: `translate(${x}px, ${y}px)` }, { transform: 'none' }], 280)
}

/** Kurzes Kopfschütteln bei ungültiger Eingabe; die Meldung in Worten bleibt Pflicht. */
export function shake(element: HTMLElement): void {
  const frames = [0, -5, 5, -4, 4, 0].map((x) => ({ transform: `translateX(${x}px)` }))
  play(element, frames, 300)
}

/** Lässt eine Fundstelle oder neue Zelle einmal aufleuchten. */
export function spotlight(element: HTMLElement): void {
  const color = 'var(--fa-color-accent, #4f46e5)'
  play(element, [{ boxShadow: `0 0 0 3px ${color}` }, { boxShadow: `0 0 0 3px ${color}`, offset: 0.4 }, { boxShadow: '0 0 0 10px transparent' }], 1100)
}

export interface Glide {
  /** Nach einem Wechsel des aktiven Eintrags aufrufen. */
  update(): void
  destroy(): void
}

/** Hält `.fa-glide__pill` unter dem aktiven Eintrag, auch bei Größenänderung. */
export function bindGlide(container: HTMLElement, activeSelector = '[aria-pressed="true"], [aria-selected="true"], [aria-current="page"]'): Glide {
  const pill = container.querySelector<HTMLElement>('.fa-glide__pill')
  const update = (): void => {
    const active = container.querySelector<HTMLElement>(activeSelector)
    if (!pill) return
    pill.hidden = !active
    if (!active) return
    // Relativ zum Container messen: Einträge dürfen verschachtelt sein (ul > li > button).
    const box = container.getBoundingClientRect()
    const target = active.getBoundingClientRect()
    // Ein Dialog, der gerade aufgeht, ist skaliert: auf Layoutmaße zurückrechnen.
    const scaleX = box.width / container.offsetWidth || 1
    const scaleY = box.height / container.offsetHeight || 1
    const x = (target.left - box.left) / scaleX - container.clientLeft + container.scrollLeft
    const y = (target.top - box.top) / scaleY - container.clientTop + container.scrollTop
    pill.style.width = `${target.width / scaleX}px`
    pill.style.height = `${target.height / scaleY}px`
    pill.style.transform = `translate(${x}px, ${y}px)`
  }
  update()
  // Erst nach der ersten Lage animieren, sonst gleitet die Markierung beim Laden herein.
  const frame = requestAnimationFrame(() => container.setAttribute('data-ready', ''))
  const observer = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(update)
  observer?.observe(container)
  for (const child of container.children) if (child !== pill) observer?.observe(child)
  return {
    update,
    destroy: () => {
      cancelAnimationFrame(frame)
      observer?.disconnect()
    },
  }
}

export interface HoldOptions {
  onConfirm: () => void
  /** Klick ohne Halten, etwa durch Vorleseprogramme: dort eine Rückfrage öffnen. */
  onClick: () => void
  milliseconds?: number
}

function listen(target: HTMLElement, listeners: [string, EventListener][]): () => void {
  for (const [name, listener] of listeners) target.addEventListener(name, listener)
  return () => {
    for (const [name, listener] of listeners) target.removeEventListener(name, listener)
  }
}

/** Gesperrte und entfernte Knöpfe dürfen nie auslösen; `disabled` unterdrückt nur `click`, nicht `pointerdown`. */
const isLocked = (button: HTMLElement): boolean => !button.isConnected || button.matches(':disabled, [aria-disabled="true"]')
const isKey = (event: KeyboardEvent): boolean => event.key === ' ' || event.key === 'Enter'

/** Bestätigt erst nach Halten (Zeiger, Leertaste oder Eingabetaste). Gibt die Abmeldung zurück. */
export function holdToConfirm(button: HTMLElement, options: HoldOptions): () => void {
  const milliseconds = options.milliseconds ?? 900
  let timer: ReturnType<typeof setTimeout> | undefined
  let confirmed = false
  const stop = (): void => {
    clearTimeout(timer)
    timer = undefined
    button.removeAttribute('data-holding')
  }
  const start = (): void => {
    if (timer !== undefined || isLocked(button)) return
    confirmed = false
    button.style.setProperty('--fa-hold-duration', `${milliseconds}ms`)
    button.setAttribute('data-holding', '')
    timer = setTimeout(() => {
      stop()
      if (isLocked(button)) return
      confirmed = true
      options.onConfirm()
    }, milliseconds)
  }
  const pointerDown = (event: PointerEvent): void => {
    if (event.button === 0) start()
  }
  const keyDown = (event: KeyboardEvent): void => {
    if (!isKey(event)) return
    event.preventDefault()
    if (!event.repeat) start()
  }
  const keyUp = (event: KeyboardEvent): void => {
    if (!isKey(event)) return
    event.preventDefault()
    const short = timer !== undefined
    stop()
    if (short && !isLocked(button)) options.onClick()
  }
  // Nach dem Halten folgt ein Zeigerklick (detail > 0), er zählt nicht noch einmal.
  // Vorleseprogramme klicken ohne Zeiger (detail 0) und bekommen immer die Rückfrage.
  const click = (event: MouseEvent): void => {
    if (!(confirmed && event.detail > 0) && !isLocked(button)) options.onClick()
    confirmed = false
  }
  const unlisten = listen(button, [
    ['pointerdown', pointerDown as EventListener],
    ['pointerup', stop],
    ['pointerleave', stop],
    ['pointercancel', stop],
    ['blur', stop],
    ['keydown', keyDown as EventListener],
    ['keyup', keyUp as EventListener],
    ['click', click as EventListener],
  ])
  return () => {
    stop()
    unlisten()
  }
}
