import type { DownloadFile } from '@auditcore/common'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, nextTick } from 'vue'
import { createTranslate } from '@auditcore/sampling-templates-core'
import { CellControl, SamplingCalculator } from '../src/index'
import { useInvalidMark } from '../src/composables/invalidInputs'
import { FOUNDATION_SHEETS, pickVariant } from './sheets'

const delivered: DownloadFile[] = []

const mounted: VueWrapper[] = []

function mountCalculator(props: Record<string, unknown> = {}): VueWrapper {
  const wrapper = mount(SamplingCalculator, {
    attachTo: document.body,
    props: { sheets: FOUNDATION_SHEETS, localDraft: false, saveFile: (file: DownloadFile) => void delivered.push(file), ...props },
  })
  mounted.push(wrapper)
  return wrapper
}

/** Wartet auf Rechnen, Prüfsumme und den nachgeladenen Excel-Austausch. */
async function settle(): Promise<void> {
  for (let round = 0; round < 4; round += 1) {
    await flushPromises()
    await vi.dynamicImportSettled()
    if (!vi.isFakeTimers()) await new Promise((resolve) => setTimeout(resolve, 0))
  }
  await nextTick()
}


async function withSample(): Promise<VueWrapper> {
  const wrapper = mountCalculator()
  await pickVariant(wrapper, '03_MUS_1Z')
  await wrapper.get('[data-action="sample"]').trigger('click')
  await settle()
  return wrapper
}

const field = (wrapper: VueWrapper, cell: string) => wrapper.get(`[data-cell="${cell}"]`)
const inputOf = (wrapper: VueWrapper, cell: string) => field(wrapper, cell).get<HTMLInputElement>('input')

beforeEach(() => {
  delivered.length = 0
  localStorage.clear()
  sessionStorage.clear()
})
afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount()
  document.body.innerHTML = ''
})

describe('Formularführung', () => {
  it('„Beispiel laden“ steht sichtbar im Kopf; jeder Schritt hat einen Einleitungssatz und genau eine Hauptschaltfläche', async () => {
    const wrapper = mountCalculator()
    const sample = wrapper.get('[data-action="sample"]')
    expect(sample.text()).toBe('Beispiel laden')
    expect(sample.element.closest('.fa-st__menu-wrap')).toBeNull()
    await pickVariant(wrapper, '03_MUS_1Z')
    await sample.trigger('click')
    await settle()
    await wrapper.get('[data-step="population"]').trigger('click')
    expect(wrapper.get('[data-step-intro]').text()).toBe('Erfassen Sie die zu prüfende Grundgesamtheit, aus der die Stichprobe gezogen wird.')
    const next = wrapper.get('[data-action="next-method"]')
    expect(next.text()).toBe('Weiter zu „Verfahren“')
    expect(wrapper.findAll('.fa-st__step-actions .fa-button--primary')).toHaveLength(1)
    await next.trigger('click')
    expect(wrapper.get('[data-step="method"]').attributes('aria-current')).toBe('step')
    expect(wrapper.get('[data-step-intro]').text()).toContain('Parameter des gewählten Verfahrens')
  })

  it('Bezeichnung steht über dem Feld, Hilfetext darunter; die Einheit ist ein Zusatz und das Feld so breit wie sein Inhalt', async () => {
    const wrapper = await withSample()
    const amount = field(wrapper, 'C7')
    expect(amount.classes()).toContain('fa-st__row--input')
    const id = inputOf(wrapper, 'C7').attributes('id')!
    expect(amount.find(`label[for="${id}"]`).exists()).toBe(true)
    expect(amount.get('[data-affix]').text()).toBe('€')
    expect(amount.get('[data-affix]').attributes('aria-hidden')).toBe('true')
    expect(amount.get('[data-field]').classes()).toContain('fa-st__field--wide')
    expect(inputOf(wrapper, 'C7').attributes('inputmode')).toBe('decimal')
    const percent = field(wrapper, 'C14')
    expect(percent.get('[data-affix]').text()).toBe('%')
    expect(percent.get('[data-field]').classes()).toContain('fa-st__field--narrow')
    // Vorgabe der Vorlage: als Hilfetext unter dem Feld und als Kennzeichen, solange der Wert unverändert ist.
    const help = percent.get('[data-help]')
    expect(help.text()).toContain('Vorgabe der Vorlage: 2 %')
    expect(help.find('.fa-st__default-tag').exists()).toBe(true)
    expect(inputOf(wrapper, 'C14').attributes('aria-describedby')).toContain(help.attributes('id'))
    await inputOf(wrapper, 'C14').setValue('3')
    expect(field(wrapper, 'C14').find('.fa-st__default-tag').exists()).toBe(false)
  })

  it('Zahlen stehen nach dem Verlassen im deutschen Format mit Tausendertrennern', async () => {
    const wrapper = await withSample()
    const amount = inputOf(wrapper, 'C7')
    await amount.trigger('focus')
    await amount.setValue('1234567,8')
    await amount.trigger('blur')
    await settle()
    expect(amount.element.value).toBe('1.234.567,80')
    const percent = inputOf(wrapper, 'C14')
    await percent.trigger('focus')
    await percent.setValue('2,5')
    await percent.trigger('blur')
    await settle()
    expect(percent.element.value).toBe('2,5')
  })

  it('Fehlermeldungen erscheinen erst nach dem Verlassen, unter dem Feld und über aria-describedby verbunden', async () => {
    const wrapper = await withSample()
    const amount = inputOf(wrapper, 'C7')
    await amount.trigger('focus')
    await amount.setValue('1,234')
    expect(field(wrapper, 'C7').find('[data-error]').exists()).toBe(false)
    await amount.trigger('blur')
    const error = field(wrapper, 'C7').get('[data-error]')
    expect(error.text()).toBe('Bitte das Komma als Dezimaltrennzeichen verwenden, z. B. 1.234,56.')
    expect(amount.attributes('aria-invalid')).toBe('true')
    expect(amount.attributes('aria-describedby')!.split(' ')[0]).toBe(error.attributes('id'))
    expect(amount.element.value).toBe('1,234')
    const percent = inputOf(wrapper, 'C14')
    await percent.trigger('focus')
    await percent.setValue('150')
    await percent.trigger('blur')
    expect(field(wrapper, 'C14').get('[data-error]').text()).toBe('Bitte eine Zahl zwischen 0 und 100 eingeben.')
    await percent.trigger('focus')
    await percent.setValue('2')
    expect(field(wrapper, 'C14').find('[data-error]').exists()).toBe(false)
    expect(percent.attributes('aria-invalid')).toBeUndefined()
  })

  it('wenige Möglichkeiten erscheinen als Optionsfelder in einer benannten Gruppe', async () => {
    const wrapper = await withSample()
    const group = field(wrapper, 'C9').get('[role="radiogroup"]')
    expect(group.attributes('aria-labelledby')).toBe(field(wrapper, 'C9').get('.fa-st__label-text').attributes('id'))
    const radios = group.findAll<HTMLInputElement>('input[type="radio"]')
    expect(radios).toHaveLength(3)
    await radios[0]!.setValue(true)
    await settle()
    expect(group.get<HTMLInputElement>('input:checked').element.value).toBe(radios[0]!.element.value)
  })

  it('„Weiter“ verwirft keine ungültige Eingabe still: Meldung, Fokus im Feld, Schritt bleibt stehen', async () => {
    const wrapper = await withSample()
    const percent = inputOf(wrapper, 'C14')
    await percent.trigger('focus')
    await percent.setValue('200')
    await percent.trigger('blur')
    const next = wrapper.get('[data-action^="next-"]')
    const before = wrapper.get('[data-sheet-view]').attributes('data-sheet-view')
    const intro = wrapper.get('[data-step-intro]').text()
    await next.trigger('click')
    await nextTick()
    const blocked = wrapper.get('[data-step-blocked]')
    expect(blocked.attributes('role')).toBe('alert')
    expect(blocked.text()).toBe('Bitte zuerst die ungültigen Eingaben berichtigen oder leeren (1); sonst gingen sie beim Wechsel des Schritts verloren.')
    expect(document.activeElement).toBe(inputOf(wrapper, 'C14').element)
    expect(wrapper.get('[data-step-intro]').text()).toBe(intro)
    expect(wrapper.get('[data-sheet-view]').attributes('data-sheet-view')).toBe(before)
    expect(inputOf(wrapper, 'C14').element.value).toBe('200')
    // Berichtigt: Die Meldung verschwindet, „Weiter“ wechselt den Schritt.
    await inputOf(wrapper, 'C14').setValue('2')
    await nextTick()
    expect(wrapper.find('[data-step-blocked]').exists()).toBe(false)
    await wrapper.get('[data-action^="next-"]').trigger('click')
    await settle()
    expect(wrapper.get('[data-step-intro]').text()).not.toBe(intro)
  })

  it('„Verfahren ändern“ verwirft keine ungültige Eingabe still: Auswahl bleibt zu, Meldung und Fokus im Feld', async () => {
    const wrapper = await withSample()
    const percent = inputOf(wrapper, 'C14')
    await percent.trigger('focus')
    await percent.setValue('200')
    await percent.trigger('blur')
    const intro = wrapper.get('[data-step-intro]').text()
    await wrapper.get('[data-action="change-method"]').trigger('click')
    await nextTick()
    expect(wrapper.get('[data-step-blocked]').attributes('role')).toBe('alert')
    expect(document.activeElement).toBe(inputOf(wrapper, 'C14').element)
    expect(wrapper.get('[data-step-intro]').text()).toBe(intro)
    expect(inputOf(wrapper, 'C14').element.value).toBe('200')
    // Berichtigt: „Verfahren ändern“ öffnet die Auswahl wieder.
    await inputOf(wrapper, 'C14').setValue('2')
    await wrapper.get('[data-action="change-method"]').trigger('click')
    await settle()
    expect(wrapper.find('[data-sheet-view]').exists()).toBe(false)
    expect(wrapper.find('[data-step-blocked]').exists()).toBe(false)
  })

  it('auf der Berichtsseite steht die Sperrmeldung sichtbar und als Ansage, obwohl dort keine „Weiter“-Schaltfläche ist', async () => {
    // Die Berichtsseite hat heute keine Felder, die ungültig werden können; ein Ersatz für die
    // Berichtsansicht meldet ein ungültiges Feld wie CellControl, damit die Sperre greift.
    const InvalidReport = defineComponent({
      setup() {
        useInvalidMark(() => 'R1')(true)
        return () => h('input', { 'data-input-cell': 'R1', 'data-report-stub': '' })
      },
    })
    const stubbed = mount(SamplingCalculator, {
      attachTo: document.body,
      // Voller Blattbestand: Der Bericht (Blatt 20) gehört nicht zum Fundament der übrigen Tests.
      props: { localDraft: false, saveFile: (file: DownloadFile) => void delivered.push(file) },
      global: { stubs: { ReportView: InvalidReport } },
    })
    mounted.push(stubbed)
    await stubbed.get('[data-sheet="03_MUS_1Z"]').trigger('click')
    await stubbed.get('[data-action="sample"]').trigger('click')
    await settle()
    await stubbed.get('[data-step="report"]').trigger('click')
    await settle()
    expect(stubbed.find('[data-report-stub]').exists()).toBe(true)
    expect(stubbed.find('[data-action^="next-"]').exists()).toBe(false)
    await stubbed.get('[data-step="method"]').trigger('click')
    await nextTick()
    const blocked = stubbed.get('[data-step-blocked]')
    expect(blocked.attributes('role')).toBe('alert')
    expect(blocked.isVisible()).toBe(true)
    expect(blocked.text()).toContain('Bitte zuerst die ungültigen Eingaben')
    expect(document.activeElement).toBe(stubbed.get('[data-report-stub]').element)
    expect(stubbed.find('[data-report-stub]').exists()).toBe(true)
  })

  it('freiwillige Optionsfelder lassen sich mit „keine Angabe“ wieder leeren, Pflichtfelder nicht', async () => {
    const t = createTranslate()
    const base = { cell: 'C9', value: 'b', inputText: 'b', display: 'b', tone: 'neutral', missing: false, missingNote: '', zeroNote: '', caveatNote: '', kind: 'input', type: 'choice', control: 'select', label: 'Auswahl', hint: '', formula: '', options: [{ value: 'a', label: 'A' }, { value: 'b', label: 'B' }] }
    const optional = mount(CellControl, { props: { row: { ...base, optional: true } as never, cell: { ...base } as never, id: 'x', t, radio: true } })
    const empty = optional.get<HTMLInputElement>('[data-no-choice] input')
    expect(optional.get('[data-no-choice]').text()).toBe('keine Angabe')
    expect(empty.element.checked).toBe(false)
    await empty.setValue(true)
    expect(optional.emitted('update')?.at(-1)).toEqual(['C9', null])
    await optional.setProps({ cell: { ...base, value: null } as never })
    expect(optional.get<HTMLInputElement>('[data-no-choice] input').element.checked).toBe(true)
    const required = mount(CellControl, { props: { row: { ...base, optional: false } as never, cell: { ...base } as never, id: 'y', t, radio: true } })
    expect(required.find('[data-no-choice]').exists()).toBe(false)
    expect(required.findAll('input[type="radio"]')).toHaveLength(2)
  })

  it('Pflichtangaben sind die Regel; freiwillige Felder sind gekennzeichnet', async () => {
    const wrapper = await withSample()
    expect(wrapper.get('[data-required-note]').text()).toBe('Alle Angaben sind Pflichtangaben, sofern sie nicht als „freiwillig“ gekennzeichnet sind.')
    expect(field(wrapper, 'C37').get('.fa-st__optional').text()).toBe('(freiwillig)')
    expect(field(wrapper, 'C7').find('.fa-st__optional').exists()).toBe(false)
  })
})
