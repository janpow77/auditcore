/**
 * Schrittnamen statt Blattnummern: Die Oberfläche nennt die Arbeitsschritte
 * (Grundgesamtheit, Verfahren, Unterstichproben, Gesamtfehlerquote, Bericht),
 * nicht die Blätter der Excel-Vorlage. Blattnummern und Zellbezüge stehen nur im
 * Excel-Export.
 */
import { WORKFLOW_STEPS, type WorkflowStep } from '../catalog/catalog'
import type { MessageKey, Translate } from '../i18n/messages'
import type { SheetId } from '../model/types'

const STEP_KEYS: Readonly<Record<WorkflowStep['id'], MessageKey>> = {
  population: 'stepPopulation',
  method: 'stepMethod',
  subsamples: 'stepSubsamples',
  totalErrorRate: 'stepTotalErrorRate',
  report: 'stepReport',
}

/** Name des Arbeitsschritts eines Blatts; Methodenblätter gehören zum Schritt „Verfahren“. */
export function stepName(sheet: SheetId, t: Translate): string {
  const step = WORKFLOW_STEPS.find((entry) => entry.sheet === sheet)
  return t(STEP_KEYS[step?.id ?? 'method'])
}
