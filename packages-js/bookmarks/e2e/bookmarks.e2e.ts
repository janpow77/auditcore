import { readFile } from 'node:fs/promises'
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

const FLAT = 'Drei Zimmer mit Balkon, Musterstadt'
const JOB = 'Sachbearbeitung Statistik (w/m/d)'
const shots = process.env.BOOKMARKS_SHOTS
let problems: string[] = []

/** Sammelt CSP-Verstöße und Skriptfehler; am Ende jedes Tests muss die Liste leer sein. */
async function open(page: Page): Promise<void> {
  page.on('console', (message) => {
    if (message.type() === 'error' && !message.text().includes('404')) problems.push(message.text())
  })
  page.on('pageerror', (error) => problems.push(error.message))
  await page.goto('/')
}

const save = (page: Page, title: string): Promise<void> => page.getByRole('button', { name: `Merken: ${title}` }).click()
const note = (page: Page, title: string) => page.getByRole('region', { name: 'Merkliste' }).getByLabel(`Notiz zu ${title}`)
const shot = async (page: Page, name: string): Promise<void> => {
  if (shots) await page.screenshot({ path: `${shots}/${name}.png`, fullPage: true })
}

async function expectAccessible(page: Page): Promise<void> {
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice']).analyze()
  expect(violations.map(({ id, nodes }) => `${id}: ${nodes.map(({ html }) => html).join(' | ')}`)).toEqual([])
}

test.beforeEach(() => {
  problems = []
})
test.afterEach(() => {
  expect(problems).toEqual([])
})

test('merkt, speichert die Notiz beim sofortigen Verlassen und zeigt sie nach dem Neuladen', async ({ page }) => {
  await open(page)
  await save(page, FLAT)
  await note(page, FLAT).pressSequentially('Besichtigung anfragen')
  await page.reload()
  await expect(note(page, FLAT)).toHaveValue('Besichtigung anfragen')
  await expect(page.getByRole('button', { name: /^Gemerkt: interessant\. Drei Zimmer/ })).toBeVisible()
})

test('ist vollständig mit der Tastatur bedienbar', async ({ page }) => {
  await open(page)
  await page.getByRole('button', { name: `Merken: ${FLAT}` }).focus()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Gemerkter Eintrag' })
  await expect(dialog).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(dialog.getByRole('button', { name: 'Schließen' })).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(dialog.getByLabel(/^Stand von/)).toBeFocused()
  await page.keyboard.press('ArrowDown')
  await page.keyboard.press('Tab')
  await page.keyboard.type('per Tastatur')
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(page.getByRole('button', { name: /^Gemerkt: in Arbeit/ })).toBeFocused()
  await expect(note(page, FLAT)).toHaveValue('per Tastatur')
  await page.getByRole('button', { name: `Entfernen: ${FLAT}` }).focus()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Enter')
  await expect(page.getByRole('link', { name: FLAT })).toBeFocused()
  await expect(note(page, FLAT)).toHaveValue('per Tastatur')
})

test('zwei offene Tabs überschreiben einander nicht', async ({ context }) => {
  const [left, right] = [await context.newPage(), await context.newPage()]
  await open(left)
  await open(right)
  await save(left, FLAT)
  await save(right, JOB)
  await expect(note(left, JOB)).toBeVisible()
  await expect(note(right, FLAT)).toBeVisible()
  // Beide tippen gleichzeitig in dieselbe Notiz; der spätere Schreibzugriff meldet den Konflikt.
  await Promise.all([note(left, FLAT).pressSequentially('links'), note(right, FLAT).pressSequentially('rechts')])
  await expect
    .poll(async () => (await left.getByText('an anderer Stelle geändert').count()) + (await right.getByText('an anderer Stelle geändert').count()))
    .toBeGreaterThan(0)
  const loser = (await left.getByRole('button', { name: 'Meine Fassung behalten' }).count()) ? left : right
  const winner = loser === left ? right : left
  await expectAccessible(loser)
  await shot(loser, '05-konflikt')
  await loser.getByRole('button', { name: 'Meine Fassung behalten' }).click()
  await expect(note(winner, FLAT)).toHaveValue(loser === left ? 'links' : 'rechts')
})

test('exportiert und importiert mit Vorschau', async ({ page }) => {
  await open(page)
  await save(page, FLAT)
  await save(page, JOB)
  await note(page, FLAT).fill('aus der Datei')
  const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Exportieren' }).click()])
  const text = await readFile(await download.path(), 'utf8')
  await note(page, FLAT).fill('neuer Text')
  await page.getByRole('button', { name: `Entfernen: ${JOB}` }).click()
  const [chooser] = await Promise.all([page.waitForEvent('filechooser'), page.getByRole('button', { name: 'Importieren' }).click()])
  await chooser.setFiles({ name: 'liste.json', mimeType: 'application/json', buffer: Buffer.from(text) })
  const dialog = page.getByRole('dialog', { name: 'Import prüfen' })
  await dialog.getByText('Abweichend: 1').click()
  await expect(dialog.getByText('Notiz: hier „neuer Text“, in der Datei „aus der Datei“')).toBeVisible()
  await expectAccessible(page)
  await shot(page, '04-import')
  await dialog.getByRole('button', { name: /abweichende ersetzen/ }).click()
  await expect(page.getByText('Übernommen: 1 neu, 1 ersetzt.')).toBeVisible()
  await expect(note(page, FLAT)).toHaveValue('aus der Datei')
})

test('meldet vollen Speicher, behält die Eingabe und speichert später', async ({ page }) => {
  await open(page)
  await page.evaluate(() => {
    let count = 0
    for (let size = 4_000_000; size > 0; ) {
      try {
        localStorage.setItem(`fuellung${count}`, 'x'.repeat(size))
        count += 1
      } catch {
        size = Math.floor(size / 2)
      }
    }
  })
  await save(page, FLAT)
  await expect(page.getByRole('region', { name: 'Merkliste' }).getByText('Nicht gespeichert: Der Speicher ist voll.').first()).toBeVisible()
  await expect(page.getByRole('link', { name: FLAT })).toBeVisible()
  await page.evaluate(() => Object.keys(localStorage).filter((key) => key.startsWith('fuellung')).forEach((key) => localStorage.removeItem(key)))
  await page.getByRole('button', { name: 'Erneut speichern' }).click()
  await page.reload()
  await expect(page.getByRole('link', { name: FLAT })).toBeVisible()
})

test('legt Beschädigtes beiseite und übernimmt die ältere Liste', async ({ page }) => {
  await open(page)
  await page.evaluate(() => localStorage.setItem('auditcore-bookmarks:beispiel:entry:x', '{kaputt'))
  await page.reload()
  await expect(page.getByText('Nicht lesbare Einträge: 1. Der Inhalt wurde nicht überschrieben.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Als Datei sichern' })).toBeVisible()
  await page.getByRole('button', { name: 'Ältere Liste übernehmen' }).click()
  await expect(page.getByRole('link', { name: /^Alter Merkzettel/ })).toBeVisible()
  await expectAccessible(page)
})

test('filtert nach Art und speichert die angezeigten Fristen als Kalenderdatei', async ({ page }) => {
  await open(page)
  await save(page, FLAT)
  await expect(page.getByLabel('Art anzeigen')).toBeHidden()
  await save(page, JOB)
  await note(page, JOB).fill('nur für mich')
  await page.getByLabel('Art anzeigen').selectOption({ label: 'Stelle (1)' })
  await expect(page.getByRole('link', { name: FLAT })).toBeHidden()
  await page.getByRole('button', { name: 'Fristen für den Kalender' }).click()
  const dialog = page.getByRole('dialog', { name: 'Fristen als Kalenderdatei' })
  await expect(dialog.getByRole('checkbox')).not.toBeChecked()
  await expectAccessible(page)
  await shot(page, '06-kalender')
  const [download] = await Promise.all([page.waitForEvent('download'), dialog.getByRole('button', { name: 'Datei speichern' }).click()])
  expect(download.suggestedFilename()).toBe('beispiel-fristen.ics')
  const text = await readFile(await download.path(), 'utf8')
  expect(text).toContain('DTSTART;VALUE=DATE:20270131\r\n')
  expect(text).not.toContain('nur für mich')
  expect(text.match(/BEGIN:VEVENT/g)).toHaveLength(1)
})

test('meldet eine unvollständig übernommene und eine abgelehnte Angabe am Knopf', async ({ page }) => {
  await open(page)
  await page.evaluate(() => {
    const { createBookmarks, createMemoryStore, mountBookmarkButton } = (window as unknown as { AuditcoreBookmarks: typeof import('../src/index') }).AuditcoreBookmarks
    const bookmarks = createBookmarks({ app: 'probe', store: createMemoryStore() })
    for (const [id, url] of [['p1', 'https://example.org/p1'], ['p2', '/relativ']] as const) {
      const host = document.createElement('div')
      document.querySelector('main')?.append(host)
      mountBookmarkButton(host, { bookmarks, target: { id, title: `Probe ${id}`, url, source: '', deadline: '15.03.2027' } })
    }
  })
  await save(page, 'Probe p1')
  await expect(page.getByText('Gemerkt, aber ohne unpassende Angaben zu: Frist')).toBeVisible()
  await save(page, 'Probe p2')
  await expect(page.getByText('Kann nicht gemerkt werden. Es fehlt oder ist ungültig: Adresse')).toBeVisible()
  await expectAccessible(page)
})

test('ordnet eine Zeile ab 700 px nebeneinander an und lässt die Notiz mitwachsen', async ({ page }) => {
  await open(page)
  await save(page, FLAT)
  const parts = [page.getByRole('region', { name: 'Merkliste' }).getByLabel(/^Stand von/), note(page, FLAT), page.getByRole('button', { name: `Entfernen: ${FLAT}` })]
  const boxes = async () => Promise.all(parts.map(async (part) => (await part.boundingBox()) ?? { x: 0, y: 0, width: 0, height: 0 }))
  const listWidth = (): Promise<number> => page.locator('.fa-bookmark-list').evaluate((node) => node.clientWidth)
  await page.setViewportSize({ width: 1100, height: 800 })
  const [status, text, remove] = await boxes()
  if (!status || !text || !remove) throw new Error('Zeile unvollständig')
  expect(status.x + status.width).toBeLessThan(text.x)
  expect(text.x + text.width).toBeLessThan(remove.x)
  for (const box of [status, remove]) expect(Math.abs(box.y - text.y)).toBeLessThanOrEqual(2)
  await note(page, FLAT).fill('Zeile\n'.repeat(8))
  expect((await boxes())[1]?.height).toBeGreaterThan(text.height + 60)
  expect(await note(page, FLAT).evaluate((node) => node.scrollHeight - node.clientHeight)).toBeLessThanOrEqual(1)
  // Maßgeblich ist die Breite der Liste: Das Fenster ist hier breiter als 700 px, die Liste nicht.
  await page.setViewportSize({ width: 740, height: 800 })
  expect(await listWidth()).toBeLessThan(700)
  const narrow = await boxes()
  expect(narrow[1]?.y).toBeGreaterThan((narrow[0]?.y ?? 0) + 44)
  expect(narrow[2]?.y).toBeGreaterThan(narrow[1]?.y ?? 0)
})

for (const scheme of ['light', 'dark'] as const) {
  for (const width of [320, 1100]) {
    test(`barrierefrei, ohne Querlauf und mit Flächen ab 44 px (${scheme}, ${width} px)`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' })
      await open(page)
      for (const title of [FLAT, JOB, 'Einfamilienhaus, Aktenzeichen 0 K 303/00']) await save(page, title)
      await note(page, JOB).fill('Unterlagen bis Freitag')
      await page.getByRole('button', { name: 'Verfahren: Quelle verschwunden' }).click()
      await expect(page.getByText(/^Quelle nicht mehr verfügbar, vermerkt am/)).toBeVisible()
      await expect(page.getByRole('definition').filter({ hasText: '78 m²' })).toBeVisible()
      await page.getByRole('button', { name: `Entfernen: ${FLAT}` }).click()
      await expect(page.getByText('Gespeichert').first()).toBeVisible()
      await expectAccessible(page)
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
      await shot(page, `${width === 320 ? '02-schmal' : '01-breit'}-${scheme}`)
      await page.getByRole('button', { name: /^Gemerkt: interessant\. Sach/ }).click()
      await expectAccessible(page)
      const small = await page.locator('.fa-bookmark-scope :is(button, a, input, select, textarea)').evaluateAll((nodes) =>
        nodes.filter((node) => {
          const { width: w, height: h } = node.getBoundingClientRect()
          return w > 0 && (w < 44 || h < 44)
        }).map((node) => node.outerHTML),
      )
      expect(small).toEqual([])
      const duration = await page.locator('.fa-bookmark-btn').first().evaluate((node) => getComputedStyle(node).transitionDuration)
      expect(duration).toBe('0s')
      if (shots) await page.screenshot({ path: `${shots}/03-dialog-${width}-${scheme}.png` })
    })
  }
}
