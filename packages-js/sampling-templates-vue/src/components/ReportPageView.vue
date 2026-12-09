<script setup lang="ts">
import type { ReportBlock, ReportCell, ReportPage, ReportRow, Translate } from '@auditcore/sampling-templates-core'
import { computed } from 'vue'

/**
 * Berichtsseite als Leseansicht: genau das, was gedruckt wird. Leere Fehlerfälle
 * und leere Freitexte entfallen; Platzhalter in eckigen Klammern erscheinen nicht.
 * Fassung und Prüfsumme stehen am Bildschirm in einem zugeklappten „Technischen
 * Nachweis“, im Druck als Kleingedrucktes.
 */
const props = withDefaults(defineProps<{ id: string; report: ReportPage; t: Translate; checksum?: string }>(), { checksum: '' })

const printedHints = computed(() => props.report.hints.filter((hint) => hint.printed))

type TableBlock = Extract<ReportBlock, { kind: 'table' }>

/** Tabellenkörper ohne leere Zeilen und, wenn vorhanden, die Summenzeile als Tabellenfuß. */
function groupsOf(block: TableBlock): { tag: 'tbody' | 'tfoot'; rows: readonly ReportRow[] }[] {
  return [{ tag: 'tbody', rows: block.rows.filter((row) => !row.empty) }, ...(block.foot ? [{ tag: 'tfoot' as const, rows: [block.foot] }] : [])]
}

/** Tabelle der Fehlerfälle ohne einen einzigen Fall: Hinweis statt leerer Zeilen. */
const noCases = (block: TableBlock): boolean => block.columns.length > 0 && block.rows.every((row) => row.empty)

const cellClass = (cell: ReportCell): Record<string, boolean> => ({ 'fa-st__report-num': cell.numeric, 'fa-st__report-missing': cell.missing })
</script>

<template>
  <article class="fa-st__report-page" data-report-page>
    <header class="fa-st__report-head">
      <p class="fa-st__report-eu">
        <span v-for="line in report.cofinanced" :key="line">{{ line }}</span>
      </p>
      <h3 :id="`${id}-title`" class="fa-st__report-title">{{ report.title }}</h3>
      <div class="fa-st__report-sub">
        <p data-report-subtitle><span v-if="report.programmePlaceholder" class="fa-st__report-screen fa-st__report-placeholder" data-report-programme-missing>{{ report.programmePlaceholder }} · </span>{{ report.subtitle }}</p>
        <p v-if="report.asOf" data-report-as-of>{{ report.asOf }}</p>
      </div>
    </header>

    <section v-for="section in report.sections" :key="section.id" class="fa-st__report-section" :aria-labelledby="`${id}-s${section.id}`">
      <h4 :id="`${id}-s${section.id}`" class="fa-st__report-heading">{{ section.title }}</h4>
      <template v-for="block in section.blocks" :key="block.key">
        <template v-if="block.kind === 'text'">
          <p v-if="block.text" class="fa-st__report-text" :data-cell="block.field.cell">{{ block.text }}</p>
        </template>
        <p v-else-if="block.kind === 'statement'" class="fa-st__report-statement" data-report-statement>{{ block.text }}</p>
        <div v-else class="fa-st__report-scroll" role="region" tabindex="0" :aria-label="section.title" data-report-scroll>
          <table class="fa-st__report-table" :class="{ 'fa-st__report-table--figures': block.columns.length === 0, 'fa-st__report-table--cases': block.columns.length > 0 }">
            <caption class="fa-sr-only">{{ section.title }}</caption>
            <thead v-if="block.columns.length">
              <tr>
                <template v-for="(column, index) in block.columns" :key="index">
                  <th v-if="column.label" scope="col" :class="{ 'fa-st__report-num': column.numeric }">{{ column.label }}</th>
                  <td v-else></td>
                </template>
              </tr>
            </thead>
            <tbody v-if="noCases(block)">
              <tr><td :colspan="block.columns.length" class="fa-st__report-none" data-report-no-cases>{{ t('reportCasesNone') }}</td></tr>
            </tbody>
            <component :is="group.tag" v-for="group in groupsOf(block)" :key="group.tag">
              <tr v-for="row in group.rows" :key="row.key">
                <th v-if="row.header" scope="row">{{ row.header }}</th>
                <td v-for="(cell, index) in row.cells" :key="index" :class="cellClass(cell)" :colspan="cell.span > 1 ? cell.span : undefined" :data-cell="cell.cell ?? undefined">{{ cell.text }}</td>
              </tr>
            </component>
          </table>
        </div>
      </template>
    </section>

    <section class="fa-st__report-notes" :aria-labelledby="`${id}-notes`">
      <h4 :id="`${id}-notes`" class="fa-st__report-heading fa-st__report-heading--notes">{{ report.labels.hints }}</h4>
      <ul v-if="printedHints.length" class="fa-st__report-hints" data-report-hints>
        <li v-for="hint in printedHints" :key="hint.id">{{ hint.text }}</li>
      </ul>
      <p v-for="note in report.notes" :key="note">{{ note }}</p>
      <details class="fa-st__proof fa-st__report-screen" data-report-proof>
        <summary>{{ t('techProof') }}</summary>
        <dl>
          <template v-for="entry in report.identity" :key="entry.label">
            <dt>{{ entry.label }}</dt>
            <dd>{{ entry.value }}</dd>
          </template>
          <template v-if="checksum">
            <dt>{{ report.checksumLabel }}</dt>
            <dd data-report-checksum>{{ checksum }}</dd>
          </template>
        </dl>
      </details>
      <p class="fa-st__report-identity fa-st__report-print" data-report-identity>
        <span v-for="entry in report.identity" :key="entry.label">{{ entry.label }}: {{ entry.value }}</span>
        <span v-if="checksum">{{ report.checksumLabel }}: {{ checksum }}</span>
      </p>
    </section>
    <footer class="fa-st__report-footer" data-report-footer>
      <template v-if="report.footer">{{ report.footer }}</template>
      <span v-else class="fa-st__report-screen fa-st__report-placeholder" data-report-authority-missing>{{ report.footerPlaceholder }}</span>
    </footer>
  </article>
</template>
