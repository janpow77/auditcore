// Kleiner Aufbauhelfer: Inhalte gelangen nur als Text oder geprüftes Attribut in die Seite,
// nie als HTML und nie als style-Attribut (strenge Content-Security-Policy, Trusted Types).
import { ICONS, type IconName } from '@auditcore/ui-core'

const SVG = 'http://www.w3.org/2000/svg'
const BOOKMARK = ['M7 4h10v16l-5-4-5 4z'] as const

type Attributes = Record<string, string | boolean | undefined>
type Child = Node | string

/** Element mit Attributen und Kindern; Zeichenketten werden Textknoten. */
export function el<K extends keyof HTMLElementTagNameMap>(tag: K, attributes: Attributes = {}, ...children: Child[]): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag)
  for (const [name, value] of Object.entries(attributes)) {
    if (value !== undefined && value !== false) node.setAttribute(name, value === true ? '' : value)
  }
  node.append(...children)
  return node
}

/** Setzt Text nur bei Änderung, damit Vorleseprogramme nichts doppelt ansagen. */
export function setText(node: Element, text: string): void {
  if (node.textContent !== text) node.textContent = text
}

/** Schmucksymbol aus ui-core, für Vorleseprogramme verborgen. */
export function icon(name: IconName | 'bookmark'): SVGSVGElement {
  const svg = document.createElementNS(SVG, 'svg')
  svg.setAttribute('viewBox', '0 0 24 24')
  svg.setAttribute('aria-hidden', 'true')
  svg.setAttribute('class', 'fa-bookmark-icon')
  for (const d of name === 'bookmark' ? BOOKMARK : ICONS[name]) {
    const path = document.createElementNS(SVG, 'path')
    path.setAttribute('d', d)
    svg.append(path)
  }
  return svg
}

export type ButtonTone = 'primary' | 'plain' | 'danger'

/** Schaltfläche mit sichtbarem Text und optionalem Symbol. */
export function button(label: string, onClick: () => void, options: { tone?: ButtonTone; icon?: IconName | 'bookmark' } = {}): HTMLButtonElement {
  const text = el('span', {}, label)
  const node = el('button', { type: 'button', class: `fa-bookmark-btn fa-bookmark-btn--${options.tone ?? 'plain'}` }, ...(options.icon ? [icon(options.icon)] : []), text)
  node.addEventListener('click', onClick)
  return node
}

let counter = 0

/** Eindeutige DOM-Kennung innerhalb der Seite. */
export function domId(part: string): string {
  counter += 1
  return `fa-bookmark-${part}-${counter}`
}

/** Unsichtbarer Bereich für Ansagen. */
export function liveRegion(): { node: HTMLElement; say(text: string): void } {
  const node = el('div', { class: 'fa-bookmark-hidden', role: 'status' })
  return {
    node,
    say(text) {
      // Gleicher Text zweimal hintereinander wird nur nach einer Änderung erneut vorgelesen.
      node.textContent = node.textContent === text ? `${text}\u00a0` : text
    },
  }
}

/** Modaler Dialog des Browsers: Fokusfalle, Escape und Rückgabe des Fokus sind eingebaut. */
export function openDialog(title: string, body: readonly Child[], options: { closeLabel: string; onClose(): void }): { node: HTMLDialogElement; close(): void } {
  const id = domId('dialog')
  const close = button(options.closeLabel, () => node.close(), { icon: 'close' })
  const heading = el('h2', { id, class: 'fa-bookmark-dialog__title', tabindex: '-1' }, title)
  const node = el('dialog', { class: 'fa-bookmark-dialog fa-bookmark-scope', 'aria-labelledby': id }, el('div', { class: 'fa-bookmark-dialog__head' }, heading, close), ...body)
  const before = document.activeElement
  node.addEventListener('close', () => {
    node.remove()
    if (before instanceof HTMLElement && before.isConnected) before.focus()
    options.onClose()
  })
  document.body.append(node)
  node.showModal()
  heading.focus()
  return { node, close: () => node.close() }
}
