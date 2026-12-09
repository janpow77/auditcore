import type { Translate, WorkflowStep } from '@auditcore/sampling-templates-core'
import { nextTick, ref, watch, type Ref } from 'vue'
import type { InvalidInputs } from './invalidInputs'

type StepId = WorkflowStep['id']

/**
 * Schrittwechsel mit Schutz für ungültige Eingaben. Ein nicht lesbarer Wert
 * („200“ im Prozentfeld, „abc“) zählt in der Rechnung als leer; beim Verlassen
 * des Schritts würde das Feld abgebaut und der getippte Text ginge still
 * verloren. Solange solche Felder offen sind, bleibt der Schritt stehen: Die
 * Meldung `blocked` nennt die Anzahl, der Fokus springt in das erste Feld.
 */
export function useStepGuard(options: { invalid: InvalidInputs; setStep: (step: StepId) => void; root: Ref<HTMLElement | null>; t: Translate }): { blocked: Ref<string>; go: (step: StepId) => boolean } {
  const blocked = ref('')
  watch(
    () => options.invalid.size,
    (size) => {
      if (size === 0) blocked.value = ''
    },
  )
  function go(step: StepId): boolean {
    if (options.invalid.size > 0) {
      blocked.value = options.t('stepBlocked', { count: options.invalid.size })
      const first = [...options.invalid][0]
      void nextTick(() => options.root.value?.querySelector<HTMLElement>(`[data-input-cell="${first}"]`)?.focus())
      return false
    }
    blocked.value = ''
    options.setStep(step)
    return true
  }
  return { blocked, go }
}
