import { flushPromises } from '@vue/test-utils'
import { nextTick } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { fakeRedactionPort, fakeUrls, syntheticPdf } from '../../ui-core/test/redaction/fake-port'
import { ELEMENTS, defineFlowauditElements } from '../src/elements'

afterEach(() => {
  document.body.innerHTML = ''
})

describe('Web Components', () => {
  it('alle Elemente folgen dem Namensschema flowaudit-<name> und sind eindeutig', () => {
    const tags = ELEMENTS.map((entry) => entry.tag)
    expect(new Set(tags).size).toBe(tags.length)
    for (const tag of tags) expect(tag).toMatch(/^flowaudit-[a-z][a-z0-9-]*$/)
  })

  it('registriert flowaudit-table im Light DOM, nimmt Eigenschaften an und sendet Ereignisse', async () => {
    defineFlowauditElements({ only: ['flowaudit-table'] })
    defineFlowauditElements()
    expect(customElements.get('flowaudit-table')).toBeDefined()
    const element = document.createElement('flowaudit-table') as HTMLElement & Record<string, unknown>
    element.columns = [{ key: 'name', label: 'Name' }]
    element.rows = [{ id: 1, name: 'Vorhaben A' }]
    element.clickable = true
    document.body.append(element)
    await nextTick()
    expect(element.shadowRoot).toBeNull()
    expect(element.querySelector('td')?.textContent).toBe('Vorhaben A')
    const received: unknown[] = []
    element.addEventListener('row-click', (event) => received.push((event as CustomEvent).detail))
    element.querySelector('tbody tr')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    expect(received).toEqual([[{ id: 1, name: 'Vorhaben A' }]])
  })

  it('flowaudit-pdf-redaction nimmt sanitize als Attribut und Eigenschaft (fail-closed)', async () => {
    defineFlowauditElements({ only: ['flowaudit-pdf-redaction'] })
    const haekchen = async (setze: (element: HTMLElement & Record<string, unknown>) => void) => {
      const element = document.createElement('flowaudit-pdf-redaction') as HTMLElement & Record<string, unknown>
      element.port = fakeRedactionPort()
      element.urls = fakeUrls()
      element.file = syntheticPdf()
      element.terms = ['Prüfvermerk']
      setze(element)
      document.body.append(element)
      await flushPromises()
      element.querySelector('[data-testid="redaction-search"]')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      await flushPromises()
      const box = element.querySelector('[data-testid="redaction-sanitize"]') as HTMLInputElement
      const ergebnis = [box.checked, box.disabled]
      element.remove()
      return ergebnis
    }
    expect(await haekchen(() => undefined)).toEqual([true, false])
    expect(await haekchen((element) => element.setAttribute('sanitize', 'false'))).toEqual([false, true])
    expect(await haekchen((element) => element.setAttribute('sanitize', 'true'))).toEqual([true, true])
    expect(await haekchen((element) => element.setAttribute('sanitize', ''))).toEqual([true, true])
    expect(await haekchen((element) => element.setAttribute('sanitize', 'nein'))).toEqual([true, true])
    expect(await haekchen((element) => { element.sanitize = false })).toEqual([false, true])
  })
})
