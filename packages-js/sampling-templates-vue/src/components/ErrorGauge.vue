<script setup lang="ts">
import type { GaugeView, Translate } from '@auditcore/sampling-templates-core'
import { computed } from 'vue'

/**
 * Skala: Gesamtfehlerquote und obere Fehlergrenze gegen die Signifikanzschwelle,
 * mit Ampel. Maßgeblich ist die obere Fehlergrenze, ohne sie die Quote; liegt sie
 * unter der Schwelle, ist die Ampel grün, sonst rot. Die Positionen liefert der Kern.
 */
const props = defineProps<{ gauge: GaugeView; t: Translate }>()

const LEFT = 8
const WIDTH = 284
const Y = 15
const x = (position: number): number => LEFT + position * WIDTH
const rate = computed(() => x(props.gauge.rate))
const upper = computed(() => (props.gauge.upper === null ? null : x(props.gauge.upper)))
const threshold = computed(() => x(props.gauge.threshold))
const below = computed(() => (props.gauge.upper ?? props.gauge.rate) < props.gauge.threshold)
</script>

<template>
  <div class="fa-st__gauge-wrap" :data-ampel="below ? 'green' : 'red'">
    <p class="fa-st__ampel" :class="below ? 'fa-st__ampel--ok' : 'fa-st__ampel--over'" data-gauge-ampel>{{ t(below ? 'kpiBelow' : 'kpiAbove') }}</p>
    <svg class="fa-st__gauge" :class="below ? 'fa-st__gauge--ok' : 'fa-st__gauge--over'" viewBox="0 0 300 30" role="img" :aria-label="gauge.description">
      <rect class="fa-st__gauge-track" :x="LEFT" :y="Y - 3" :width="WIDTH" height="6" rx="3" />
      <rect class="fa-st__gauge-safe" :x="LEFT" :y="Y - 3" :width="threshold - LEFT" height="6" rx="3" />
      <rect v-if="upper !== null" class="fa-st__gauge-range" :x="rate" :y="Y - 3" :width="Math.max(0, upper - rate)" height="6" />
      <rect class="fa-st__gauge-rate" :x="LEFT" :y="Y - 3" :width="rate - LEFT" height="6" rx="3" />
      <line class="fa-st__gauge-threshold" :x1="threshold" :x2="threshold" :y1="Y - 11" :y2="Y + 11" />
      <circle class="fa-st__gauge-rate" :cx="rate" :cy="Y" r="4.5" />
      <circle v-if="upper !== null" class="fa-st__gauge-upper" :cx="upper" :cy="Y" r="3.5" />
    </svg>
    <!-- Beschriftung als Text in der Grundschrift (mindestens 12 px), nicht im SVG mitskaliert. -->
    <div class="fa-st__gauge-scale" aria-hidden="true">
      <span class="fa-st__gauge-text--threshold" :style="{ left: `${(threshold / 300) * 100}%` }">{{ gauge.thresholdLabel }}</span>
      <span class="fa-st__gauge-max">{{ gauge.maxLabel }}</span>
    </div>
    <p class="fa-st__gauge-legend" aria-hidden="true">
      <span><span class="fa-st__gauge-key fa-st__gauge-key--rate"></span>{{ gauge.rateLabel }}</span>
      <span v-if="gauge.upperLabel"><span class="fa-st__gauge-key fa-st__gauge-key--upper"></span>{{ gauge.upperLabel }}</span>
    </p>
  </div>
</template>
