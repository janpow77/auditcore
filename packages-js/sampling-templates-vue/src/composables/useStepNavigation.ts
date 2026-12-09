import { WORKFLOW_STEPS, findAvailableSheet, type MessageKey, type SheetModule, type WorkflowStep } from '@auditcore/sampling-templates-core'
import { computed, type ComputedRef } from 'vue'

type StepId = WorkflowStep['id']

/** Name und Einleitung je Schritt (ein Satz unter der Schrittleiste). */
export const STEP_TEXTS: Readonly<Record<StepId, { name: MessageKey; intro: MessageKey }>> = {
  population: { name: 'stepPopulation', intro: 'stepIntroPopulation' },
  method: { name: 'stepMethod', intro: 'stepIntroMethod' },
  subsamples: { name: 'stepSubsamples', intro: 'stepIntroSubsamples' },
  totalErrorRate: { name: 'stepTotalErrorRate', intro: 'stepIntroTotalErrorRate' },
  report: { name: 'stepReport', intro: 'stepIntroReport' },
}

/**
 * Nächster bedienbarer Schritt nach dem aktuellen; im Bericht keiner. Wie in der
 * Schrittleiste ist „Verfahren“ immer bedienbar, die übrigen Schritte nur mit Rechenkern.
 */
export function useNextStep(step: () => StepId, sheets: () => readonly SheetModule[]): ComputedRef<WorkflowStep | null> {
  return computed(() => {
    const index = WORKFLOW_STEPS.findIndex((entry) => entry.id === step())
    return WORKFLOW_STEPS.slice(index + 1).find((entry) => entry.id === 'method' || (entry.sheet !== undefined && findAvailableSheet(entry.sheet, sheets()) !== undefined)) ?? null
  })
}
