import { afterEach, describe, expect, it } from 'vitest'

import { createFocusTrap } from '../../src/focus'

function knopf(text: string): HTMLButtonElement {
  const el = document.createElement('button')
  el.textContent = text
  return el
}

function tab(shiftKey = false): boolean {
  const event = new KeyboardEvent('keydown', { key: 'Tab', shiftKey, bubbles: true, cancelable: true })
  return (document.activeElement ?? document.body).dispatchEvent(event)
}

afterEach(() => {
  document.body.replaceChildren()
})

describe('createFocusTrap', () => {
  it('bricht am Rand um', () => {
    const dialog = document.createElement('div')
    const a = knopf('A')
    const b = knopf('B')
    dialog.append(a, b)
    document.body.append(dialog)
    const falle = createFocusTrap(() => dialog)
    falle.activate()
    expect(document.activeElement).toBe(a)
    b.focus()
    expect(tab()).toBe(false)
    expect(document.activeElement).toBe(a)
    falle.deactivate()
  })

  it('greift nicht ein, solange der Container inert ist (höherer Dialog darüber)', () => {
    const unten = document.createElement('div')
    unten.append(knopf('Unten'))
    const oben = document.createElement('div')
    const bleiben = knopf('Bleiben')
    const abmelden = knopf('Abmelden')
    oben.append(bleiben, abmelden)
    document.body.append(unten, oben)
    const falle = createFocusTrap(() => unten)
    falle.activate()

    unten.inert = true
    bleiben.focus()
    // Ohne Eingriff bleibt die Standardaktion erhalten (der obere Dialog führt).
    expect(tab()).toBe(true)
    expect(document.activeElement).toBe(bleiben)

    unten.inert = false
    expect(tab()).toBe(false)
    falle.deactivate()
  })
})
