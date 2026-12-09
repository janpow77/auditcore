<script setup lang="ts">
import { stepName, type CellAddress, type CellValue, type RowView, type Translate } from '@auditcore/sampling-templates-core'
import { FaBadge, useId } from '@auditcore/ui'
import { computed, ref } from 'vue'
import CellControl from './CellControl.vue'

/**
 * Eine Zeile des Rechenblatts. Eingaben stehen gestapelt wie in Behördenformularen
 * üblich: Bezeichnung über dem Feld, darunter in gedämpfter Farbe die Hilfetexte
 * (Vorgabe der Vorlage, Vorbelegung, Übernahme aus den Unterstichproben).
 * Kurzformel und Fundstelle stehen hinter dem Info-Symbol; sie bleiben über
 * `aria-describedby` mit dem Feld verbunden, auch wenn sie zugeklappt sind.
 * Berechnete Werte stehen zweispaltig (Bezeichnung links, Wert rechts).
 * `hideWeb`: Das Kennzeichen „Hinweis der Webfassung“ steht einmal am Abschnitt.
 */
const props = withDefaults(defineProps<{ row: RowView; t: Translate; hideWeb?: boolean }>(), { hideWeb: false })
defineEmits<{ update: [cell: CellAddress, value: CellValue] }>()

const id = useId('fa-st-field')
const open = ref(false)
const isInput = computed(() => props.row.control === 'text' || props.row.control === 'number' || props.row.control === 'select')
/** Auswahl mit wenigen Möglichkeiten: Optionsfelder statt Klappliste. */
const isRadio = computed(() => props.row.control === 'select' && props.row.options.length > 0 && props.row.options.length <= 3)
/** Prozentfelder: „(%)“ nur bei berechneten Werten – Eingaben tragen das Zeichen im Feld. */
const label = computed(() => (!isInput.value && props.row.type === 'percent' && !props.row.label.includes('%') ? `${props.row.label} ${props.t('percentSuffix')}` : props.row.label))
/** „(freiwillig)“ nur, wenn die Bezeichnung es nicht schon sagt (etwa „Ort (Fußzeile, freiwillig)“). */
const showOptional = computed(() => props.row.optional && !props.row.label.toLowerCase().includes(props.t('optionalSuffix').replace(/[()]/g, '').toLowerCase()))
const hasInfo = computed(() => Boolean(props.row.formula || props.row.hint))
const linkText = computed(() => (props.row.link ? (props.row.link.overridden ? props.t('overridden') : props.t('linked', { step: stepName(props.row.link.sheet, props.t) })) : ''))
const hasHelp = computed(() => Boolean(props.row.defaultText || props.row.link || props.row.subsample))
/** Hilfetexte unter dem Feld; ihre Kennungen gehen in `aria-describedby`. */
const helpIds = computed(() => [hasInfo.value ? `${id}-hint` : '', isInput.value && hasHelp.value ? `${id}-help` : ''].filter(Boolean).join(' ') || undefined)
</script>

<template>
  <div class="fa-st__row" :class="{ 'fa-st__row--output': !isInput, 'fa-st__row--input': isInput, 'fa-st__row--key': row.key }" :data-cell="row.cell">
    <div class="fa-st__label">
      <span class="fa-st__label-line">
        <label v-if="isInput && !isRadio" :id="`${id}-label`" class="fa-st__label-text" :for="id">{{ label }}<span v-if="row.type === 'percent' && !row.label.includes('%')" class="fa-sr-only">{{ ` ${t('percentSuffix')}` }}</span><span v-if="showOptional" class="fa-st__optional">{{ ` ${t('optionalSuffix')}` }}</span></label>
        <span v-else :id="`${id}-label`" class="fa-st__label-text">{{ label }}<span v-if="isInput && showOptional" class="fa-st__optional">{{ ` ${t('optionalSuffix')}` }}</span></span>
        <button
          v-if="hasInfo"
          type="button"
          class="fa-st__info"
          :aria-expanded="open ? 'true' : 'false'"
          :aria-controls="`${id}-hint`"
          :aria-label="t('fieldInfo', { label: row.label })"
          data-info
          @click="open = !open"
        >
          <span aria-hidden="true">i</span>
        </button>
      </span>
      <span v-if="hasInfo" :id="`${id}-hint`" :hidden="!open" class="fa-st__info-body" data-info-body>
        <span v-if="row.formula" class="fa-st__formula">{{ row.formula }}</span>
        <span v-if="row.hint" class="fa-st__hint">{{ row.hint }}</span>
      </span>
      <span v-if="row.web && !hideWeb" class="fa-st__hint"><FaBadge class="fa-st__tag" :label="t('webHint')" /></span>
      <span v-if="row.interpretation" class="fa-st__hint"><FaBadge class="fa-st__tag" tone="accent" :label="t('interpretation')" /> {{ row.interpretation }}</span>
    </div>
    <div class="fa-st__control">
      <CellControl :id="id" :row="row" :cell="row" :t="t" :radio="isRadio" :labelled-by="`${id}-label`" :described-by="helpIds" @update="(cell, value) => $emit('update', cell, value)" />
      <div v-if="isInput && hasHelp" :id="`${id}-help`" class="fa-st__help" data-help>
        <span v-if="row.defaultText" data-default>
          {{ t('defaultValue', { value: row.defaultText }) }}<FaBadge v-if="row.isDefault" class="fa-st__tag fa-st__default-tag" :label="t('defaultTag')" />
        </span>
        <span v-if="row.link" data-link>{{ linkText }}</span>
        <span v-if="row.subsample">{{ t('subsampleTarget') }}</span>
      </div>
      <span v-else-if="row.link" class="fa-st__hint" data-link>{{ linkText }}</span>
    </div>
  </div>
</template>
