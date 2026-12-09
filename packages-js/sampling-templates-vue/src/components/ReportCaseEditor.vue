<script setup lang="ts">
import type { CellAddress, CellValue, ReportBlock, ReportRow, Translate } from '@auditcore/sampling-templates-core'
import { FaButton } from '@auditcore/ui'
import { computed, ref } from 'vue'
import CellControl from './CellControl.vue'

/**
 * Eingabe der Fehlerfälle des Berichts: je Fall eine Zeile mit den Eingabefeldern
 * (Vorhaben, Förderprogramm, Buchwert, Fehler, Art und Stand des Fehlers) und der
 * berechneten Quote. Gezeigt werden nur belegte Fälle; „Fehlerfall hinzufügen“
 * öffnet die nächste freie Zeile der Vorlage. Auf schmalen Bildschirmen stehen
 * die Fälle als gestapelte Karten.
 */
const props = defineProps<{ id: string; block: Extract<ReportBlock, { kind: 'table' }>; t: Translate }>()
const emit = defineEmits<{ update: [cell: CellAddress, value: CellValue] }>()

/** Zusätzlich geöffnete, noch leere Zeilen. */
const added = ref(0)
const filled = (row: ReportRow): boolean => row.cells.some((cell) => cell.input && cell.input.value !== null)
/** Bis zum letzten belegten Fall, mindestens eine Zeile, dazu die hinzugefügten. */
const visible = computed(() => {
  const last = props.block.rows.reduce((found, row, index) => (filled(row) ? index : found), -1)
  return Math.min(props.block.rows.length, Math.max(last + 1, 1) + added.value)
})
const rows = computed(() => props.block.rows.slice(0, visible.value))
</script>

<template>
  <div class="fa-st__strata-scroll fa-st__report-cases fa-st__cards" role="region" tabindex="0" :aria-label="t('reportCases')" data-report-cases>
    <table class="fa-st__units-table fa-st__report-cases-table">
      <thead>
        <tr>
          <th scope="col">#</th>
          <th v-for="(column, index) in block.columns" :key="index" scope="col" :class="{ 'fa-st__report-num': column.numeric }">{{ column.label }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, number) in rows" :key="row.key" :data-case="number + 1">
          <th scope="row">{{ t('reportCaseRow', { number: number + 1 }) }}</th>
          <td v-for="(cell, index) in row.cells" :key="index" :class="{ 'fa-st__report-num': cell.numeric }" :data-cell="cell.cell ?? undefined" :data-label="block.columns[index]?.label || undefined">
            <CellControl
              v-if="cell.input && cell.cell"
              :id="`${id}-${cell.cell}`"
              :row="cell.input"
              :cell="cell.input"
              :t="t"
              :label="`${t('reportCaseRow', { number: number + 1 })}: ${block.columns[index]?.label ?? cell.input.label}`"
              @update="(address, value) => emit('update', address, value)"
            />
            <span v-else>{{ cell.text }}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <div class="fa-st__report-case-actions">
    <FaButton icon="plus" :label="t('addCase')" :disabled="visible >= block.rows.length" data-action="case-add" @click="added += 1" />
  </div>
</template>
