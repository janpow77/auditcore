/** Teile eines Bausteins, die fehlen oder unvollständig sind. */
export type OpenPart = 'kinds' | 'fields' | 'help'

/** Farbfamilie eines Bausteins. */
export interface Family {
  id: string
  name: string
  color: string
}

/** Abschnitt der Bausteinauswahl, in Anzeigereihenfolge. */
export interface Group {
  id: string
  name: string
}

/** Kurze Hinweise zur Verwendung. */
export interface Help {
  whenToUse: string
  whenNotToUse: string
}

/** Gespeicherte Art; geteilte Arten sind über Variante oder Parameter eingegrenzt. */
export interface KindRef {
  kind: string
  variants?: string[]
  whenParam?: string
}

/** Wählbarer Wert eines `enum`-Felds. */
export interface FieldOption {
  value: string | number | boolean
  label: string
}

export type FieldType =
  | 'column'
  | 'column_multi'
  | 'enum'
  | 'number'
  | 'string'
  | 'boolean'
  | 'condition'
  | 'aesthetic'
  | 'formula'
  | 'json'

/** Parameter eines Bausteins; `variants` beschränkt ihn auf diese Varianten seiner Arten. */
export interface Field {
  name: string
  label: string
  type: FieldType
  kinds: string[]
  variants?: string[]
  required?: true
  unit?: string
  columnKinds?: ('numeric' | 'text' | 'date' | 'boolean')[]
  options?: FieldOption[]
  open?: 'options'[]
}

/** Ein Baustein. */
export interface Block {
  id: string
  name: string
  family: string
  group: string
  symbol: string
  shape: string
  description: string
  help?: Help
  kinds: KindRef[]
  fields: Field[]
  open: OpenPart[]
}

/** Die vollständige Bausteinbeschreibung. */
export interface Catalog {
  schema: 'auditcore_flowstat_catalog/1'
  version: string
  families: Family[]
  groups: Group[]
  shapes: string[]
  selectors: Record<string, string[]>
  listSelectors: Record<string, string>
  blocks: Block[]
}
