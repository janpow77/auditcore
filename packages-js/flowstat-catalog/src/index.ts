/**
 * Die Daten stehen genau einmal im Repository, im Python-Paket
 * `auditcore_flowstat_catalog`. Vite liest sie beim Bau und legt sie in
 * `dist/` ab; dieses Paket enthält keine Kopie im Quelltext.
 */
import data from '../../../packages/auditcore_flowstat_catalog/src/auditcore_flowstat_catalog/data/catalog.json'
import type { Block, Catalog, KindRef } from './types'

export type * from './types'

type Params = Readonly<Record<string, unknown>>

const CUSTOM_PREFIX = 'custom:'
const CUSTOM_KIND = 'custom:*'

const shared = data as unknown as Catalog

const byKind = new Map<string, { id: string; ref: KindRef }[]>()
const labels = new Map<string, Map<string, string | undefined>>()

for (const { id, kinds, fields } of shared.blocks) {
  for (const ref of kinds) {
    const entries = byKind.get(ref.kind) ?? []
    entries.push({ id, ref })
    byKind.set(ref.kind, entries)
  }
  for (const field of fields) {
    const names = labels.get(field.name) ?? new Map<string, string | undefined>()
    for (const kind of ['', ...field.kinds]) {
      const conflict = names.has(kind) && names.get(kind) !== field.label
      names.set(kind, conflict ? undefined : field.label)
    }
    labels.set(field.name, names)
  }
}

/** Eindeutige Feldbezeichnung für eine Art oder über den gesamten Katalog. */
export function fieldLabel(name: string, kind = ''): string | undefined {
  return labels.get(name)?.get(kind)
}

/** Vollständiger Katalog; jeder Aufruf liefert eine unabhängige Kopie. */
export function loadCatalog(): Catalog {
  return structuredClone(shared)
}

/** Baustein mit dieser Kennung oder `undefined`. */
export function findBlock(id: string): Block | undefined {
  return structuredClone(shared.blocks.find((block) => block.id === id))
}

/**
 * Kennungen der Bausteine, die einen gespeicherten Knoten beschreiben.
 *
 * Eine Kennung: eindeutig. Mehrere: Die Art wird geteilt und die Parameter
 * entscheiden nicht. Keine: Die Art ist unbekannt.
 */
export function blockIdsForNode(kind: string, params?: Params | null): string[] {
  const values = params ?? {}
  const wanted = kind.startsWith(CUSTOM_PREFIX) ? CUSTOM_KIND : kind
  const refs = byKind.get(wanted) ?? []
  const variant = selectedVariant(wanted, values)
  const byParam = refs.filter(({ ref }) => ref.whenParam !== undefined && isSet(values[ref.whenParam]))
  const byVariant = refs.filter(({ ref }) => variant !== undefined && ref.variants?.includes(variant))
  const standard = refs.filter(({ ref }) => isDefault(ref))
  const match = [byParam, byVariant, standard].find((entries) => entries.length > 0) ?? refs
  return match.map(({ id }) => id)
}

function isDefault(ref: KindRef): boolean {
  return ref.variants === undefined && ref.whenParam === undefined
}

/** Wie in Python: leere Listen und Objekte gelten als nicht gesetzt. */
function isSet(value: unknown): boolean {
  if (typeof value === 'object' && value !== null) return Object.keys(value).length > 0
  return Boolean(value)
}

/** Eigener Eintrag; geerbte Namen wie `constructor` zählen nicht. */
function own<T>(table: Record<string, T>, key: string): T | undefined {
  return Object.hasOwn(table, key) ? table[key] : undefined
}

/**
 * Gewählte Variante oder `undefined`, wenn die Parameter nicht genau eine nennen.
 *
 * Ein Listenparameter wie `tests` ersetzt die einzelnen Auswahlparameter. Sonst
 * zählt der erste nichtleere Text, in der Reihenfolge der Dienste.
 */
function selectedVariant(kind: string, params: Params): string | undefined {
  const listName = own(shared.listSelectors, kind)
  const listed = listName === undefined ? undefined : params[listName]
  if (isSet(listed)) {
    const only: unknown = Array.isArray(listed) && listed.length === 1 ? listed[0] : undefined
    return typeof only === 'string' ? only.toLowerCase() : undefined
  }
  const values = (own(shared.selectors, kind) ?? []).map((name) => params[name])
  return values.find((value): value is string => typeof value === 'string' && value !== '')?.toLowerCase()
}
