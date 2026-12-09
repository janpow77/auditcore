<script setup lang="ts">
import type { MessageKey, SummaryView, Tone, Translate } from '@auditcore/sampling-templates-core'
import { useId } from '@auditcore/ui'
import { computed } from 'vue'
import ErrorGauge from './ErrorGauge.vue'

/**
 * Kennzahlenspalte: Hauptgröße als große Karte, die hervorgehobenen Kennzahlen
 * (Gesamtfehlerquote, obere Fehlergrenze) als eigene Karten, die übrigen als
 * kompaktes Raster; darunter die Skala mit Ampel gegen die Signifikanzschwelle
 * und alle Prüfhinweise mit sichtbarer Einstufung als Wort („erfüllt“, „Anforderung
 * nicht erfüllt“) – die Farbe der Randleiste wiederholt sie nur (WCAG 1.4.1).
 */
const props = defineProps<{ summary: SummaryView; t: Translate }>()

const id = useId('fa-st-result')
const TONE_KEYS: Readonly<Record<Tone, MessageKey>> = { success: 'toneSuccess', warning: 'toneWarning', danger: 'toneDanger', neutral: 'toneNeutral' }
const strong = computed(() => props.summary.rows.filter((row) => row.strong))
/** Rangfolge der Ampel: Der schwerste Befund bestimmt die Gesamtfarbe des Blocks. */
const RANK: Readonly<Record<Tone, number>> = { danger: 3, warning: 2, success: 1, neutral: 0 }
const overall = computed<Tone>(() => props.summary.hints.reduce<Tone>((worst, hint) => (RANK[hint.tone] > RANK[worst] ? hint.tone : worst), 'neutral'))
/** Die Vorlage beginnt ihre Prüfhinweise mit ✔ bzw. ✖; die sichtbare Einstufung trägt den Befund, das Zeichen entfällt. */
const plain = (text: string): string => text.replace(/^[✔✓✖✗⚠]\uFE0F?\s*/u, '')
const other = computed(() => props.summary.rows.filter((row) => !row.strong))
</script>

<template>
  <section class="fa-st__card fa-st__summary" :aria-labelledby="`${id}-summary`">
    <h3 :id="`${id}-summary`" class="fa-st__caption">{{ summary.primaryLabel }}</h3>
    <p class="fa-st__big" data-result="primary">
      <template v-if="summary.primaryValue">{{ summary.primaryValue }} <small>{{ summary.primaryUnit }}</small></template>
      <small v-else>{{ summary.primaryNote || t('noValue') }}</small>
    </p>
    <dl v-if="strong.length" class="fa-st__kv fa-st__kpis" data-kpis>
      <div v-for="row in strong" :key="row.label" class="fa-st__kpi">
        <dt>{{ row.label }}</dt>
        <dd class="fa-st__strong">{{ row.value }}</dd>
      </div>
    </dl>
    <p v-if="summary.invalidNote" class="fa-st__invalid-note" role="note" data-invalid-note>{{ summary.invalidNote }}</p>
    <ErrorGauge v-if="summary.gauge" :gauge="summary.gauge" :t="t" />
    <dl v-if="other.length" class="fa-st__kv fa-st__kv--more" :aria-label="t('kpiMore')">
      <template v-for="row in other" :key="row.label">
        <dt>{{ row.label }}</dt>
        <dd>{{ row.value }}</dd>
      </template>
    </dl>
  </section>
  <section class="fa-st__card fa-st__hints" :class="`fa-st__hints--${overall}`" :aria-labelledby="`${id}-hints`" data-hints>
    <h3 :id="`${id}-hints`" class="fa-st__caption">{{ t('hints') }}</h3>
    <p v-if="summary.hints.length" class="fa-st__hints-overall" data-hints-overall>{{ t(TONE_KEYS[overall]) }}</p>
    <ul v-if="summary.hints.length" class="fa-st__hint-list">
      <li v-for="hint in summary.hints" :key="hint.id" class="fa-st__hint-item" :class="`fa-st__hint-item--${hint.tone}`" :data-hint="hint.source" :data-tone="hint.tone">
        <span class="fa-st__hint-tone" data-hint-tone>{{ t(TONE_KEYS[hint.tone]) }}<span class="fa-sr-only">: </span></span>
        <span v-if="hint.source === 'web'" class="fa-st__web">{{ t('webHint') }}<span class="fa-sr-only">: </span></span>
        <span class="fa-st__hint-text">{{ plain(hint.text) }}</span>
      </li>
    </ul>
    <p v-else class="fa-st__muted">{{ t('noHints') }}</p>
  </section>
</template>
