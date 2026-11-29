// Bereinigung durch die Anwendung festlegen (`fixSanitize`): Wert gesetzt, Häkchen gesperrt.
import { describe, expect, it } from 'vitest'
import { createRedactionController, redactionMessages, translator } from '../../src'
import { fakeRedactionPort, fakeUrls, syntheticPdf } from './fake-port'

async function toReview() {
  const port = fakeRedactionPort()
  const controller = createRedactionController({ port: () => port, urls: fakeUrls() })
  await controller.load()
  controller.selectFile(syntheticPdf())
  controller.setTerms('Prüfvermerk')
  await controller.plan()
  return { controller, port }
}

const applied = (port: ReturnType<typeof fakeRedactionPort>) => port.calls.filter((call) => call[0] === 'apply').map((call) => (call[2] as { sanitize: boolean }).sanitize)

describe('Schwärzen: Bereinigung festlegen', () => {
  it('sperrt das Häkchen auf dem festgelegten Wert und sendet ihn', async () => {
    const { controller, port } = await toReview()
    controller.fixSanitize(true)
    controller.setOption('sanitize', false)
    expect(controller.store.get()).toMatchObject({ sanitize: true, sanitizeFixed: true })
    await controller.apply()
    controller.editAgain()
    controller.fixSanitize(false)
    controller.setOption('sanitize', true)
    await controller.apply()
    expect(applied(port)).toEqual([true, false])
  })

  it('bleibt bei Zurücksetzen und Dateiwechsel, wird mit null oder undefined freigegeben', async () => {
    const { controller } = await toReview()
    controller.fixSanitize(false)
    controller.reset()
    controller.selectFile(syntheticPdf('andere.pdf'))
    expect(controller.store.get()).toMatchObject({ sanitize: false, sanitizeFixed: true })
    controller.fixSanitize(undefined)
    expect(controller.store.get()).toMatchObject({ sanitize: true, sanitizeFixed: false })
    controller.setOption('sanitize', false)
    controller.fixSanitize(null)
    expect(controller.store.get().sanitize).toBe(false)
  })

  it('deutet Attributwerte fail-closed: nur "false" legt aus fest', async () => {
    const { controller } = await toReview()
    const cases: Array<[string, boolean]> = [['false', false], [' FALSE ', false], ['true', true], ['', true], ['nein', true], ['0', true]]
    for (const [value, expected] of cases) {
      controller.fixSanitize(value)
      expect([value, controller.store.get().sanitize, controller.store.get().sanitizeFixed]).toEqual([value, expected, true])
    }
  })

  it('nennt die Festlegung im Namen des Häkchens', () => {
    const de = translator(redactionMessages, 'de')
    const en = translator(redactionMessages, 'en')
    expect(de('sanitizeFixed', { label: de('sanitize') })).toBe('Metadaten, eingebettete Dateien und Skripte entfernen (von der Anwendung festgelegt)')
    expect(en('sanitizeFixed', { label: en('sanitize') })).toBe('Remove metadata, embedded files and scripts (set by the application)')
  })
})
