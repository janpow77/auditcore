<script setup lang="ts">
import type { CellAddress, CellValue, RowView, SectionView, Translate } from '@auditcore/sampling-templates-core'
import { FaBadge, useId } from '@auditcore/ui'
import { computed } from 'vue'
import SheetField from './SheetField.vue'
import StrataTable from './StrataTable.vue'

/** Rechenblatt: Abschnitte und Zeilen in der Reihenfolge der Vorlage; Schichtzeilen als Schichttabelle. */
const props = withDefaults(defineProps<{ sections: readonly SectionView[]; t: Translate; strata?: number }>(), { strata: 0 })
defineEmits<{ update: [cell: CellAddress, value: CellValue]; addStratum: []; removeStratum: [] }>()

const id = useId('fa-st-form')

type Block = { key: string; rows: RowView[]; strata: boolean }

/** Erste Schichtzeile des Blatts: Nur ihre Tabelle trägt die Schaltflächen zum Hinzufügen und Entfernen. */
const firstStrataRow = computed(() => props.sections.flatMap((section) => [...section.rows]).find((row) => row.strata !== null)?.cell)

/**
 * Prüfhinweise der Vorlage (Zeilen mit Ampel) stehen nur im Block „Prüfhinweise“
 * der Ergebnisspalte, nicht ein zweites Mal im Formular.
 */
const visibleRows = (section: SectionView): RowView[] => section.rows.filter((row) => row.control !== 'check')
const sections = computed(() => props.sections.map((section) => ({ section, rows: visibleRows(section) })).filter((entry) => entry.rows.length > 0))

/** Abschnitt nur aus Hinweisen der Webfassung: Das Kennzeichen steht einmal am Abschnitt. */
const webOnly = (rows: readonly RowView[]): boolean => rows.every((row) => row.web)

/** Hinweis auf Pflichtangaben nur, wenn das Blatt überhaupt freiwillige Angaben kennt. */
const hasOptional = computed(() => props.sections.some((section) => section.rows.some((row) => row.optional)))

/** Aufeinanderfolgende Schichtzeilen bilden eine Tabelle, alle anderen Zeilen stehen einzeln. */
function blocksOf(rows: readonly RowView[]): Block[] {
  const blocks: Block[] = []
  for (const row of rows) {
    const last = blocks.at(-1)
    if (row.strata && last?.strata) last.rows.push(row)
    else blocks.push({ key: row.cell, rows: [row], strata: row.strata !== null })
  }
  return blocks
}
</script>

<template>
  <div class="fa-st__card fa-st__form">
    <p v-if="hasOptional" class="fa-st__required-note" data-required-note>{{ t('requiredNote') }}</p>
    <section v-for="{ section, rows } in sections" :key="section.id" class="fa-st__section" :aria-labelledby="`${id}-${section.id}`" :data-section="section.id">
      <div class="fa-st__section-head">
        <h3 :id="`${id}-${section.id}`" class="fa-st__section-title">{{ section.title }}</h3>
        <FaBadge v-if="webOnly(rows)" class="fa-st__tag" :label="t('webHint')" />
        <span v-else-if="section.reference" class="fa-st__muted">{{ section.reference }}</span>
      </div>
      <template v-for="block in blocksOf(rows)" :key="block.key">
        <StrataTable v-if="block.strata" :rows="block.rows" :count="strata" :controls="block.key === firstStrataRow" :t="t" @update="(cell, value) => $emit('update', cell, value)" @add="$emit('addStratum')" @remove="$emit('removeStratum')" />
        <SheetField v-else :row="block.rows[0]!" :t="t" :hide-web="webOnly(rows)" @update="(cell, value) => $emit('update', cell, value)" />
      </template>
    </section>
  </div>
</template>
