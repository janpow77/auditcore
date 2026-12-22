// Auswahl der betroffenen npm-Pakete: Abhängige, Lockfile, „im Zweifel alle“ und
// der Abgleich mit den Verweisen, die tatsächlich aus einem Paket herausführen.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync, statSync } from 'node:fs'
import { join, posix } from 'node:path'
import { describe, it } from 'node:test'
import { EXTERNAL_INPUTS, lockChanges, readPackages, selectPackages } from '../affected-packages.mjs'

const ROOT = join(import.meta.dirname, '..', '..', '..')
const packages = readPackages(ROOT)
const all = [...packages.keys()]
/** Importe nennen die Endung meist nicht. */
const RESOLVED = ['', '.ts', '.tsx', '.mjs', '.vue', '/index.ts']

describe('Betroffene npm-Pakete', () => {
  it('ein Blattpaket betrifft nur sich und seine Abhängigen', () => {
    assert.deepEqual(selectPackages(packages, ['packages-js/sampling-templates-core/src/index.ts']), ['sampling-templates-core', 'sampling-templates-vue'])
    assert.deepEqual(selectPackages(packages, ['packages-js/ui-react/src/index.ts']), ['ui-react'])
  })

  it('gelesene Quelltexte eines anderen Pakets zählen auch ohne Abhängigkeit', () => {
    assert.deepEqual(selectPackages(packages, ['packages-js/sampling-templates-vue/src/index.ts']), ['sampling-templates-core', 'sampling-templates-vue'])
  })

  it('der gemeinsame Kern betrifft auch mittelbar Abhängige, nicht aber die Stichprobenvorlagen', () => {
    const selected = selectPackages(packages, ['packages-js/ui-core/src/index.ts'])
    for (const directory of ['ui-core', 'ui', 'ui-react', 'bpmn-vue', 'bpmn-react', 'layout', 'sampling-templates-vue']) assert.ok(selected.includes(directory), directory)
    assert.ok(!selected.includes('sampling-templates-core'))
  })

  it('gemeinsame oder unbekannte Pfade wählen alle Pakete', () => {
    for (const file of ['package.json', 'package-lock.json', 'tsconfig.base.json', 'eslint.config.mjs', 'scripts/js/react18-test.mjs', '.github/workflows/js-packages.yml', 'neu/datei.txt', 'packages-js/entfernt/src/index.ts', 'packages-js/README.md'])
      assert.deepEqual(selectPackages(packages, ['docs/ui/runner.md', file]), all, file)
  })

  it('Doku, Beispiele und Python-Quellen ohne Bezug wählen kein Paket, gelesene Fremddateien schon', () => {
    assert.deepEqual(selectPackages(packages, ['docs/ui/runner.md', 'examples/README.md', 'packages/auditcore_risk/src/x.py']), [])
    assert.ok(selectPackages(packages, ['packages/auditcore_kanban/tests/fixtures/parity/group.json']).includes('kanban-core'))
  })

  it('Lockfile: nur Versionsstände eigener Pakete werden zugeordnet, alles andere betrifft alle', () => {
    const lock = { lockfileVersion: 3, packages: { '': {}, 'packages-js/ui': { version: '1.0.0' }, 'node_modules/vue': { version: '3.5.0' } } }
    const change = (key, value) => ({ ...lock, packages: { ...lock.packages, [key]: value } })
    assert.deepEqual(lockChanges(lock, change('packages-js/ui', { version: '1.0.1' })), ['ui'])
    assert.equal(lockChanges(lock, change('node_modules/vue', { version: '3.5.1' })), null)
    assert.equal(lockChanges(lock, change('packages-js/ui/node_modules/x', { version: '1.0.0' })), null)
    assert.equal(lockChanges(lock, { ...lock, lockfileVersion: 4 }), null)
    assert.deepEqual(selectPackages(packages, ['package-lock.json'], ['ui-react']), ['ui-react'])
    assert.deepEqual(selectPackages(packages, ['package-lock.json'], null), all)
  })

  it('jeder relative Verweis aus einem Paket heraus ist zugeordnet (sonst bliebe eine Änderung dort ungeprüft)', () => {
    const files = execFileSync('git', ['ls-files', '-z', 'packages-js'], { cwd: ROOT, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 }).split('\0')
    const missing = new Set()
    let checked = 0
    for (const file of files.filter((name) => /\.(?:[cm]?[jt]sx?|vue|css|py)$|(?:package|tsconfig[^/]*)\.json$/.test(name))) {
      const own = file.split('/')[1]
      const path = join(ROOT, file)
      if (!packages.has(own) || !existsSync(path)) continue
      const text = readFileSync(path, 'utf8')
      // Auch zusammengesetzte Pfade: join(ROOT, '..', 'anderes-paket').
      const joined = [...text.matchAll(/['"]\.\.['"],\s*['"]([\w-]+)['"]/g)].filter(([, name]) => packages.has(name)).map(([, name]) => `../${name}/package.json`)
      for (const reference of [...[...text.matchAll(/(?:\.\.\/)+[\w@.][\w@./-]*/g)].map(([match]) => match), ...joined]) {
        // Relativ zur Datei (Import), sonst zum Paketverzeichnis (process.cwd()).
        const target = [posix.dirname(file), `packages-js/${own}`].map((base) => posix.normalize(posix.join(base, reference))).find((path) => !path.startsWith('..') && RESOLVED.some((ending) => existsSync(join(ROOT, path + ending))))
        if (!target || target === '.' || `${target}/`.startsWith(`packages-js/${own}/`)) continue
        const directory = existsSync(join(ROOT, target)) && statSync(join(ROOT, target)).isDirectory()
        const changed = directory ? `${target.replace(/\/$/, '')}/x` : target
        checked += 1
        if (!selectPackages(packages, [changed]).includes(own)) missing.add(`${file} → ${target}`)
      }
    }
    assert.ok(checked > 100, `nur ${checked} Verweise gefunden`)
    assert.deepEqual([...missing], [])
  })

  it('gelesene Fremdpfade lösen den Workflow auch aus (PR-Filter und Push auf main)', () => {
    const workflow = (name) => readFileSync(join(ROOT, '.github', 'workflows', name), 'utf8').replace(/^\s*#.*$/gm, '')
    const gate = workflow('code-quality-gate.yml').split('affected js-packages')[1].split(/\n\s+affected /)[0]
    const push = workflow('js-packages.yml').split('workflow_call:')[0].split('\n    paths:\n')[1] ?? ''
    // Eine reine Änderung am Filter muss diesen Test ebenfalls ausführen.
    const own = '.github/workflows/code-quality-gate.yml'
    assert.ok(gate.includes(`':(top,glob)${own}'`) && push.includes(`- '${own}'`), own)
    for (const [prefix] of EXTERNAL_INPUTS) {
      assert.ok(gate.includes(`':(top,glob)${prefix}**'`), `code-quality-gate.yml: ${prefix}`)
      assert.ok(push.includes(`- '${prefix}**'`), `js-packages.yml: ${prefix}`)
    }
  })
})
