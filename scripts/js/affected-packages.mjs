#!/usr/bin/env node
// Bestimmt, für welche npm-Pakete ein CI-Lauf Typprüfung und Tests ausführt.
//
//   node scripts/js/affected-packages.mjs                # alle Pakete (main, nightly, Handstart)
//   node scripts/js/affected-packages.mjs --base HEAD^1  # Pull Request: Merge-Commit gegen seinen main-Stand
//
// Mit --base: geänderte Pakete und alle, die (auch mittelbar) von ihnen abhängen.
// Im Zweifel alle: Ein Pfad, der hier nicht ausdrücklich zugeordnet ist, wählt
// jedes Paket (Lockfile, tsconfig.base.json, scripts/js, Workflow, Unbekanntes).
// Bau, Lint, Paritäts-Gate, README-Prüfung und Beispiele laufen immer für alle.
//
// Ausgabe: npm-Argumente (`--workspaces` oder `--workspace=<Name> …`) oder `keine`,
// zusätzlich als `workspaces` in $GITHUB_OUTPUT und lesbar in $GITHUB_STEP_SUMMARY.
import { execFileSync } from 'node:child_process'
import { appendFileSync, existsSync, readFileSync, readdirSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..')

/** Dateien außerhalb von packages-js, die Tests oder Quellen einzelner Pakete lesen (Verzeichnisnamen unter packages-js). */
export const EXTERNAL_INPUTS = [
  ['contracts/common-cases/', ['common', 'ui-core']],
  ['packages/auditcore_bpmn/', ['bpmn-flowaudit', 'bpmn-vue']],
  ['packages/auditcore_kanban/', ['kanban-core', 'ui-core']],
  ['packages/auditcore_documents/', ['ui']],
  ['packages/auditcore_flowstat_catalog/', ['flowstat-catalog']],
]

/** Pakete, deren Tests Dateien eines anderen Pakets lesen, ohne davon abzuhängen: gelesenes Paket → lesende Pakete. */
const READ_BY = { 'sampling-templates-vue': ['sampling-templates-core'] } // test/neutral.spec.ts

/** Pfade, die weder Typprüfung noch Pakettests lesen; ihre eigenen Prüfungen laufen in jedem Fall. */
const WITHOUT_EFFECT = ['docs/', 'examples/', 'packages/', 'quality/', 'scripts/docs/', 'src/', 'tests/', 'CHANGELOG.md', 'README.md']

/** Pakete des Workspaces: Verzeichnisname → npm-Name und interne Abhängigkeiten (Verzeichnisnamen, alle Arten). */
export function readPackages(root = ROOT) {
  const manifests = readdirSync(join(root, 'packages-js'))
    .filter((directory) => existsSync(join(root, 'packages-js', directory, 'package.json')))
    .map((directory) => [directory, JSON.parse(readFileSync(join(root, 'packages-js', directory, 'package.json'), 'utf8'))])
  const directoryOf = new Map(manifests.map(([directory, manifest]) => [manifest.name, directory]))
  return new Map(
    manifests.map(([directory, manifest]) => {
      const names = ['dependencies', 'devDependencies', 'peerDependencies', 'optionalDependencies'].flatMap((kind) => Object.keys(manifest[kind] ?? {}))
      return [directory, { name: manifest.name, requires: new Set(names.map((name) => directoryOf.get(name)).filter(Boolean)) }]
    }),
  )
}

/** Paketverzeichnisse, deren Einträge sich im Lockfile unterscheiden; `null`, sobald sich irgendetwas anderes unterscheidet. */
export function lockChanges(before, after) {
  const { packages: old = {}, ...oldHead } = before
  const { packages: now = {}, ...nowHead } = after
  if (JSON.stringify(oldHead) !== JSON.stringify(nowHead)) return null
  const changed = [...new Set([...Object.keys(old), ...Object.keys(now)])].filter((key) => JSON.stringify(old[key]) !== JSON.stringify(now[key]))
  const directories = changed.map((key) => /^packages-js\/([^/]+)$/.exec(key)?.[1])
  return directories.every(Boolean) ? directories : null
}

/** Paketverzeichnisse, die eine geänderte Datei unmittelbar betrifft; `null` = nicht zuzuordnen, also alle. */
function directHits(packages, file, lock) {
  if (file === 'package-lock.json') return lock
  const own = /^packages-js\/([^/]+)\//.exec(file)?.[1]
  if (own) return packages.has(own) ? [own, ...(READ_BY[own] ?? [])] : null
  const external = EXTERNAL_INPUTS.find(([prefix]) => file.startsWith(prefix))
  if (external) return external[1]
  return WITHOUT_EFFECT.some((prefix) => file.startsWith(prefix)) ? [] : null
}

/** Ergänzt alle Pakete, die mittelbar von den gewählten abhängen. */
function withDependents(packages, selected) {
  for (let size = -1; size !== selected.size; ) {
    size = selected.size
    for (const [directory, { requires }] of packages) if ([...requires].some((name) => selected.has(name))) selected.add(directory)
  }
  return selected
}

/**
 * Betroffene Paketverzeichnisse. `lock`: Ergebnis von `lockChanges`; ohne Angabe
 * zählt eine Änderung an package-lock.json für alle Pakete.
 */
export function selectPackages(packages, files, lock = null) {
  const all = [...packages.keys()]
  const hits = files.map((file) => directHits(packages, file, lock))
  if (hits.some((hit) => hit === null || hit.some((directory) => !packages.has(directory)))) return all
  const selected = withDependents(packages, new Set(hits.flat()))
  return all.filter((directory) => selected.has(directory))
}

const git = (...args) => execFileSync('git', args, { cwd: ROOT, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })

function changedPackages(packages, base) {
  // --no-renames: Bei Verschiebungen zählt auch der alte Ort. -z: Pfade mit Umlauten unverändert.
  const files = git('diff', '--name-only', '--no-renames', '-z', base, 'HEAD').split('\0').filter(Boolean)
  const lock = files.includes('package-lock.json') ? lockChanges(...[base, 'HEAD'].map((ref) => JSON.parse(git('show', `${ref}:package-lock.json`)))) : null
  return selectPackages(packages, files, lock)
}

function main(argv) {
  const base = argv[0] === '--base' ? argv[1] : undefined
  if (argv.length && !(argv.length === 2 && argv[0] === '--base')) throw new Error('Aufruf: affected-packages.mjs [--base <git-ref>]')
  const packages = readPackages()
  const all = [...packages.keys()]
  const selected = base ? changedPackages(packages, base) : all
  const name = (directory) => packages.get(directory).name
  const workspaces = selected.length === all.length ? '--workspaces' : selected.map((directory) => `--workspace=${name(directory)}`).join(' ') || 'keine'
  const skipped = all.filter((directory) => !selected.includes(directory))
  console.log(workspaces)
  if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, `workspaces=${workspaces}\n`)
  if (process.env.GITHUB_STEP_SUMMARY) {
    const list = (directories) => directories.map(name).join(', ') || 'keine'
    appendFileSync(process.env.GITHUB_STEP_SUMMARY, `## Typprüfung und Tests der npm-Pakete\n\n- geprüft: ${list(selected)}\n- nicht betroffen: ${list(skipped)}\n`)
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main(process.argv.slice(2))
