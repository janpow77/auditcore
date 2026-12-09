<script setup lang="ts">
import { checkFieldInput, choiceValue, type CellAddress, type CellValue, type CellView, type RowView, type Translate } from '@auditcore/sampling-templates-core'
import { FaBadge } from '@auditcore/ui'
import { computed, nextTick, ref, watch } from 'vue'
import { useInvalidMark } from '../composables/invalidInputs'

/**
 * Bedienelement einer Zelle: Eingabe, Auswahl, berechneter Wert oder Prüfhinweis.
 * `row` beschreibt das Feld, `cell` die Zelle (bei Schichtzeilen eine je Schicht).
 * Zahlenfelder tragen ihre Einheit (€, %) als Zusatz im Feld und sind so breit
 * wie ihr Inhalt; nach dem Verlassen steht der Wert im deutschen Zahlenformat
 * mit Tausendertrennern. `radio`: Auswahl als Optionsfelder statt Klappliste;
 * bei freiwilligen Feldern mit „keine Angabe“ zum Leeren.
 */
const props = withDefaults(defineProps<{ row: RowView; cell: CellView; id: string; t: Translate; label?: string; describedBy?: string; labelledBy?: string; radio?: boolean }>(), {
  label: undefined,
  describedBy: undefined,
  labelledBy: undefined,
  radio: false,
})
const emit = defineEmits<{ update: [cell: CellAddress, value: CellValue] }>()

const text = ref(props.cell.inputText)
const error = ref('')
/** Fehler erst zeigen, wenn das Feld einmal verlassen wurde – nicht bei jedem Tastendruck. */
const touched = ref(false)
const focused = ref(false)
const markInvalid = useInvalidMark(() => props.cell.cell)
const shownError = computed(() => (touched.value ? error.value : ''))
const described = computed(() => [shownError.value ? `${props.id}-error` : '', props.describedBy ?? ''].filter(Boolean).join(' ') || undefined)
/** Einheit als Zusatz im Feld. */
const unit = computed(() => (props.row.control !== 'number' ? '' : props.row.type === 'percent' ? '%' : props.row.type === 'amount' ? '€' : ''))
/** Feldbreite nach Inhalt: Prozent und Dezimalzahl schmal, Ganzzahl mittel, Beträge breiter, Text voll. */
const width = computed(() => (props.row.control === 'text' ? 'full' : props.row.type === 'percent' || props.row.type === 'decimal' ? 'narrow' : props.row.type === 'integer' ? 'medium' : 'wide'))

watch(
  () => props.cell.inputText,
  (next) => {
    if (!focused.value && !error.value) text.value = next
  },
)

function onInput(event: Event): void {
  text.value = (event.target as HTMLInputElement).value
  const result = checkFieldInput(props.row, text.value, props.t)
  error.value = result.ok ? '' : result.message
  markInvalid(!result.ok)
  emit('update', props.cell.cell, result.ok ? result.value : null)
}

function onBlur(): void {
  focused.value = false
  touched.value = true
  if (!error.value) void nextTick(() => (text.value = props.cell.inputText))
}

function onSelect(event: Event): void {
  emit('update', props.cell.cell, choiceValue(props.row.options, (event.target as HTMLSelectElement | HTMLInputElement).value))
}
</script>

<template>
  <div v-if="row.control === 'select' && radio" :id="id" class="fa-st__radios" role="radiogroup" :aria-labelledby="labelledBy" :aria-label="labelledBy ? undefined : label" :aria-describedby="described" data-radios>
    <label v-for="option in row.options" :key="String(option.value)" class="fa-st__radio">
      <input type="radio" :name="id" :value="String(option.value)" :checked="cell.value !== null && String(cell.value) === String(option.value)" @change="onSelect" />
      <span>{{ option.label }}</span>
    </label>
    <!-- Freiwillige Auswahl lässt sich wieder leeren; gewählte Optionsfelder kann man sonst nicht abwählen. -->
    <label v-if="row.optional" class="fa-st__radio" data-no-choice>
      <input type="radio" :name="id" value="" :checked="cell.value === null" @change="onSelect" />
      <span>{{ t('noChoice') }}</span>
    </label>
  </div>
  <select v-else-if="row.control === 'select'" :id="id" class="fa-st__input fa-st__input--select" :value="cell.value === null ? '' : String(cell.value)" :aria-label="label" :aria-describedby="described" @change="onSelect">
    <option value="">{{ t('choose') }}</option>
    <option v-for="option in row.options" :key="String(option.value)" :value="String(option.value)">{{ option.label }}</option>
  </select>
  <div v-else-if="row.control === 'text' || row.control === 'number'" class="fa-st__field" :class="[`fa-st__field--${width}`, { 'fa-st__field--unit': unit }]" data-field>
    <input
      :id="id"
      class="fa-st__input"
      :class="{ 'fa-st__input--number': row.control === 'number' }"
      type="text"
      :inputmode="row.control === 'number' ? 'decimal' : undefined"
      autocomplete="off"
      spellcheck="false"
      :value="text"
      :aria-label="label"
      :aria-invalid="shownError ? 'true' : undefined"
      :aria-describedby="described"
      :data-input-cell="cell.cell"
      @input="onInput"
      @focus="focused = true"
      @blur="onBlur"
    />
    <span v-if="unit" class="fa-st__unit" aria-hidden="true" data-affix>{{ unit }}</span>
  </div>
  <div v-else-if="row.control === 'check'" class="fa-st__check">
    <FaBadge class="fa-st__pill" :tone="cell.tone" :label="cell.display" />
  </div>
  <p v-else class="fa-st__value" :class="{ 'fa-st__value--missing': cell.missing }">{{ cell.display }}</p>
  <!-- Die Fehlermeldung wird höflich angesagt; der Bereich steht immer, damit die Ansage auch beim ersten Fehler greift. -->
  <div v-if="row.control === 'text' || row.control === 'number'" class="fa-st__error-live" aria-live="polite" aria-atomic="true">
    <p v-if="shownError" :id="`${id}-error`" class="fa-st__error" data-error>{{ shownError }}</p>
  </div>
  <p v-if="cell.missingNote" class="fa-st__note" data-missing-note>{{ cell.missingNote }}</p>
  <p v-if="cell.zeroNote" class="fa-st__note fa-st__note--warning" data-zero-note><strong>{{ t('webHint') }}:</strong> {{ cell.zeroNote }}</p>
  <p v-if="cell.caveatNote" class="fa-st__note fa-st__note--warning" data-caveat-note><strong>{{ t('webHint') }}:</strong> {{ cell.caveatNote }}</p>
</template>
