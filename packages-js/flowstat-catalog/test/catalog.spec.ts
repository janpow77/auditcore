import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { blockIdsForNode, fieldLabel, findBlock, loadCatalog } from '../src'

const python = resolve(import.meta.dirname, '../../../packages/auditcore_flowstat_catalog')
const read = (path: string): unknown => JSON.parse(readFileSync(resolve(python, path), 'utf8'))

interface ResolutionCase {
  kind: string
  params: Record<string, unknown> | null
  blocks: string[]
}

const cases = read('tests/fixtures/resolution.json') as ResolutionCase[]

describe('Bausteinkatalog', () => {
  it('liefert dieselben Daten wie das Python-Paket', () => {
    expect(loadCatalog()).toEqual(read('src/auditcore_flowstat_catalog/data/catalog.json'))
  })

  it('trägt dieselbe Fassung wie die Paketdatei', () => {
    const manifest = JSON.parse(readFileSync(resolve(import.meta.dirname, '../package.json'), 'utf8')) as {
      version: string
    }
    expect(loadCatalog().version).toBe(manifest.version)
  })

  it.each(cases)('löst $kind $params auf', ({ kind, params, blocks }) => {
    expect(blockIdsForNode(kind, params)).toEqual(blocks)
  })

  it('findet Bausteine nach Kennung', () => {
    expect(findBlock('mus')?.family).toBe('analysis')
    expect(findBlock('gibt_es_nicht')).toBeUndefined()
  })

  it('gibt unabhängige Kopien zurück', () => {
    loadCatalog().blocks.length = 0
    expect(loadCatalog().blocks).toHaveLength(91)
  })
})

it('liefert nur eindeutige Feldnamen und behandelt geerbte Eigenschaften als unbekannt', () => {
  expect(fieldLabel('input_dataframe_id', 'upload')).toBe('DataFrame-Storage-ID')
  expect(fieldLabel('constructor')).toBeUndefined()
  expect(fieldLabel('input_dataframe_id', 'unbekannt')).toBeUndefined()
  const labels = new Map<string, Set<string>>()
  for (const { fields } of loadCatalog().blocks) {
    for (const { name, label } of fields) {
      const values = labels.get(name) ?? new Set<string>()
      labels.set(name, values.add(label))
    }
  }
  for (const [name, values] of labels) {
    expect(fieldLabel(name)).toBe(values.size === 1 ? [...values][0] : undefined)
  }
})
