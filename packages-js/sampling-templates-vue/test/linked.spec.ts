/** Felder mit nicht lesbarer Eingabe: kein stiller Rückfall auf die Vorbelegung (BV und N aus Blatt 02) und nicht auf „leer = 0“. */
import { mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { SamplingCalculator } from '../src/index'
import { FOUNDATION_SHEETS } from './sheets'

const nbsp = (text: string): string => text.replaceAll(String.fromCharCode(160), ' ')
const mounted: VueWrapper[] = []

function mountCalculator(): VueWrapper {
  const wrapper = mount(SamplingCalculator, { attachTo: document.body, props: { sheets: FOUNDATION_SHEETS, localDraft: false } })
  mounted.push(wrapper)
  return wrapper
}

async function menu(wrapper: VueWrapper, action: string): Promise<void> {
  // „Beispiel laden“ steht sichtbar im Kopf, alle anderen Einträge im Menü „Arbeitsstand“.
  if (action !== 'sample') await wrapper.get('.fa-st__menu-wrap > button').trigger('click')
  await wrapper.get(`[data-action="${action}"]`).trigger('click')
}

const cell = (wrapper: VueWrapper, address: string) => wrapper.get(`[data-cell="${address}"]`)
const input = (wrapper: VueWrapper, address: string) => cell(wrapper, address).get<HTMLInputElement>('input, select')
const value = (wrapper: VueWrapper, address: string): string => nbsp(cell(wrapper, address).get('.fa-st__value').text())

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount()
  document.body.innerHTML = ''
})

describe('Ungültige Eingaben', () => {
  it('ungültige Eingabe in einem vorbelegten Feld fällt nicht still auf Blatt 02 zurück', async () => {
    const wrapper = mountCalculator()
    await wrapper.get('[data-sheet="03_MUS_1Z"]').trigger('click')
    await menu(wrapper, 'sample')
    expect(value(wrapper, 'C27')).toBe('92')
    await input(wrapper, 'C7').setValue('abc')
    await input(wrapper, 'C7').trigger('blur')
    expect(input(wrapper, 'C7').attributes('aria-invalid')).toBe('true')
    // Ergebnisspalte und Kennzahlenleiste: „Eingabe ungültig“ statt des mit BV aus Blatt 02 gerechneten Umfangs, auch in jeder Folgegröße.
    expect([value(wrapper, 'C16'), value(wrapper, 'C21'), value(wrapper, 'C27')]).toEqual(['Eingabe ungültig', 'Eingabe ungültig', 'Eingabe ungültig'])
    expect(wrapper.get('[data-result="primary"]').text()).toBe('Eingabe ungültig. Bitte prüfen: Buchwert der angepassten zu prüfenden Grundgesamtheit (positive Einheiten) (BV)')
    expect(wrapper.get('[data-kpi-strip]').text()).toContain('Anzuwendender Stichprobenumfang Eingabe ungültig')
    expect(wrapper.get('[data-kpi-strip]').text()).not.toContain('92 Einheiten')
    // Erst das geleerte Feld übernimmt wieder die Vorbelegung.
    await input(wrapper, 'C7').setValue('')
    await input(wrapper, 'C7').trigger('blur')
    await nextTick()
    expect(cell(wrapper, 'C7').get('[data-link]').text()).toBe('vorbelegt aus Schritt „Grundgesamtheit“')
    expect(value(wrapper, 'C27')).toBe('92')
    // N geht in den MUS-Umfang der Vorlage nicht ein: Ungültig ist nur das Feld selbst, der Umfang bleibt.
    await input(wrapper, 'C8').setValue('abc')
    await input(wrapper, 'C8').trigger('blur')
    expect([input(wrapper, 'C8').attributes('aria-invalid'), value(wrapper, 'C27')]).toEqual(['true', '92'])
  })

  it('ungültige Eingabe in einem Feld, das leer mit 0 rechnet (s_r): „Eingabe ungültig“ statt still 0, keine grüne Würdigung; erst leer „mit 0 berechnet“', async () => {
    const wrapper = mountCalculator()
    await wrapper.get('[data-sheet="03_MUS_1Z"]').trigger('click')
    await menu(wrapper, 'sample')
    for (const text of ['abc', '1.5', '0,6752123456789']) {
      await input(wrapper, 'C39').setValue(text)
      await input(wrapper, 'C39').trigger('blur')
      if (input(wrapper, 'C39').attributes('aria-invalid') !== 'true') continue
      expect(value(wrapper, 'C43'), text).toBe('Eingabe ungültig')
      // Die Würdigung (Prüfzeile C52) steht nur in den Prüfhinweisen der Ergebnisspalte.
      expect(wrapper.find('[data-cell="C52"]').exists(), text).toBe(false)
      expect(wrapper.get('[data-hints]').text(), text).not.toContain('GFQ und obere Fehlergrenze unter der Schwelle')
      // Die Würdigung fehlt nicht still: Sie steht als offen und eingeschränkt in den Prüfhinweisen, die Gesamteinstufung ist nicht „erfüllt“.
      const open = wrapper.findAll('.fa-st__hint-list li').find((hint) => hint.text().includes('Würdigung offen'))
      expect(open?.attributes('data-tone'), text).toBe('warning')
      expect(open?.text(), text).toBe('fachlich zu würdigen: Hinweis der Webfassung: Würdigung offen: Sie hängt von einer ungültigen Eingabe ab (siehe „Bitte prüfen“).')
      expect(wrapper.get('[data-hints-overall]').text(), text).toBe('fachlich zu würdigen')
      expect(wrapper.get('[data-kpi-strip]').text(), text).not.toContain('unter der Signifikanzschwelle')
      // Ergebnisspalte, Kennzahlenleiste und Ansage nennen den Grund; die Gesamtfehlerquote bleibt sichtbar.
      expect(wrapper.get('[data-kpis]').text(), text).toContain('Eingabe ungültig')
      expect(wrapper.get('[data-invalid-note]').text(), text).toBe('Bitte prüfen: Standardabweichung der Fehlerquoten in der Stichprobe der Zufallsschicht (s_r)')
      expect(wrapper.get('[data-kpi-strip]').text(), text).toContain('Obere Fehlergrenze Eingabe ungültig')
      expect(wrapper.get('[data-kpi-strip]').text(), text).toContain('(s_r)')
      expect(wrapper.get('[data-kpi-strip]').text(), text).toMatch(/Gesamtfehlerquote \d/)
    }
    await input(wrapper, 'C39').setValue('')
    await input(wrapper, 'C39').trigger('blur')
    expect(value(wrapper, 'C43')).not.toBe('Eingabe ungültig')
    expect(cell(wrapper, 'C43').text()).toContain('Keine Angabe, daher mit 0 berechnet')
    expect(wrapper.find('[data-invalid-note]').exists()).toBe(false)
  })

  it('die Ansage (aria-live) nennt den Grund einer ungültigen Eingabe am Feld, ohne Doppelung in der Sammelansage', async () => {
    vi.useFakeTimers()
    try {
      const wrapper = mountCalculator()
      await wrapper.get('[data-sheet="03_MUS_1Z"]').trigger('click')
      await menu(wrapper, 'sample')
      vi.advanceTimersByTime(1600)
      await nextTick()
      await input(wrapper, 'C39').setValue('abc')
      await input(wrapper, 'C39').trigger('blur')
      vi.advanceTimersByTime(1600)
      await nextTick()
      const live = nbsp(wrapper.get('[data-live]').text())
      expect(live).toContain('Obere Fehlergrenze Eingabe ungültig')
      // Den Grund sagt das Feld selbst an (eigener höflicher Bereich); die Sammelansage wiederholt ihn nicht.
      expect(live).not.toContain('Bitte prüfen')
      const region = input(wrapper, 'C39').element.closest('[data-cell]')!.querySelector('[aria-live="polite"]')!
      expect(region.getAttribute('aria-atomic')).toBe('true')
      expect(region.querySelector('[data-error]')?.textContent).toMatch(/\S/)
      expect(input(wrapper, 'C39').attributes('aria-describedby')).toContain(region.querySelector('[data-error]')!.id)
    } finally {
      vi.useRealTimers()
    }
  })
})

