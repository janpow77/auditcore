<script setup lang="ts">
import type { CellAddress, CellValue, ReportBlock, ReportPage, ReportRow, Translate } from '@auditcore/sampling-templates-core'
import { FaBadge, FaButton, useId } from '@auditcore/ui'
import { computed } from 'vue'
import ReportCaseEditor from './ReportCaseEditor.vue'
import ReportPageView from './ReportPageView.vue'
import SheetField from './SheetField.vue'

/**
 * Bericht (Blatt 20, Druckfassung für die Kommission): links die Berichtsseite
 * als reine Leseansicht in A4-Proportion – so, wie sie gedruckt wird, ohne
 * Eingabefelder –, rechts die Steuerfelder und darunter die Angaben zum Bericht
 * (Freitexte und Fehlerfälle). `report` ist das Ergebnis von `buildReport`.
 * Gedruckt wird über das Ereignis `print`; die einbindende Komponente ruft `window.print()`.
 */
const props = withDefaults(defineProps<{ report: ReportPage; t: Translate; /** Prüfsumme der Eingaben des Arbeitsstands (wie in Datei und Export). */ checksum?: string }>(), { checksum: '' })
const emit = defineEmits<{ update: [cell: CellAddress, value: CellValue]; print: [] }>()

const id = useId('fa-st-report')
const screenHints = computed(() => props.report.hints.filter((hint) => !hint.printed))

type TextBlock = Extract<ReportBlock, { kind: 'text' }>
type TableBlock = Extract<ReportBlock, { kind: 'table' }>

/** Freitexte mit der Überschrift ihres Abschnitts. */
const texts = computed(() => props.report.sections.flatMap((section) => section.blocks.filter((block): block is TextBlock => block.kind === 'text').map((block) => ({ block, title: section.title }))))
/** Tabelle der Fehlerfälle: die Tabelle mit Eingabezellen. */
const cases = computed(() => props.report.sections.flatMap((section) => section.blocks.filter((block): block is TableBlock => block.kind === 'table')).find((block) => block.rows.some((row: ReportRow) => row.cells.some((cell) => cell.input))) ?? null)

/** Freitext: leer heißt keine Eingabe; sonst der Text, wie er eingegeben ist. */
function onText(cell: CellAddress, event: Event): void {
  const text = (event.target as HTMLTextAreaElement).value
  emit('update', cell, text.trim() === '' ? null : text)
}
</script>

<template>
  <section class="fa-st__report" :aria-labelledby="`${id}-title`">
    <div class="fa-st__report-tools">
      <FaButton variant="primary" :label="report.labels.print" data-action="print" @click="emit('print')" />
    </div>
    <div class="fa-st__report-layout">
      <ReportPageView :id="id" :report="report" :t="t" :checksum="checksum" />

      <aside class="fa-st__card fa-st__report-controls" :aria-labelledby="`${id}-controls`" data-report-controls>
        <h3 :id="`${id}-controls`" class="fa-st__section-title">{{ report.controls.title }}</h3>
        <SheetField v-for="field in report.controls.fields" :key="field.cell" :row="field" :t="t" hide-web @update="(address, value) => emit('update', address, value)" />
        <p class="fa-st__muted">{{ report.controls.note }}</p>
        <div v-if="screenHints.length" class="fa-st__web-hints" data-report-screen-hints>
          <FaBadge class="fa-st__tag" :label="t('webHints')" />
          <ul class="fa-st__report-hints">
            <li v-for="hint in screenHints" :key="hint.id">{{ hint.text }}</li>
          </ul>
        </div>
      </aside>
    </div>

    <section class="fa-st__card fa-st__report-edit" :aria-labelledby="`${id}-edit`" data-report-edit>
      <h3 :id="`${id}-edit`" class="fa-st__section-title">{{ t('reportEdit') }}</h3>
      <p class="fa-st__muted">{{ t('reportEditNote') }}</p>
      <h4 class="fa-st__report-edit-heading">{{ t('reportTexts') }}</h4>
      <div v-for="{ block, title } in texts" :key="block.key" class="fa-st__report-free" :data-cell="block.field.cell">
        <label class="fa-st__label-text" :for="`${id}-${block.field.cell}`">{{ title }}</label>
        <textarea
          :id="`${id}-${block.field.cell}`"
          class="fa-st__input fa-st__report-textarea"
          rows="3"
          spellcheck="true"
          :value="block.text"
          :placeholder="block.placeholder"
          @input="onText(block.field.cell, $event)"
        ></textarea>
      </div>
      <template v-if="cases">
        <h4 class="fa-st__report-edit-heading">{{ t('reportCases') }}</h4>
        <ReportCaseEditor :id="`${id}-cases`" :block="cases" :t="t" @update="(address, value) => emit('update', address, value)" />
      </template>
    </section>
  </section>
</template>
