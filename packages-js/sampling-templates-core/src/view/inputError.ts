/**
 * Kurze Fehlermeldung zu einer nicht lesbaren Eingabe, nach der Art des Felds
 * („Bitte eine Zahl zwischen 0 und 100 eingeben.“) – ohne Zellbezug und ohne
 * Wiederholung der Bezeichnung, die über dem Feld steht.
 */
import { MAX_DECIMALS, parseFieldInput, type InputFailure } from '../format/numbers'
import type { MessageKey, Translate } from '../i18n/messages'
import type { ValueType } from '../model/definition'
import type { CellValue } from '../model/types'

const BY_REASON: Partial<Record<InputFailure, MessageKey>> = {
  ambiguous: 'inputErrorAmbiguous',
  negative: 'inputErrorNegative',
  integer: 'inputErrorInteger',
  cents: 'inputErrorCents',
}

const BY_TYPE: Partial<Record<ValueType, MessageKey>> = { percent: 'inputErrorPercent', amount: 'inputErrorAmount', integer: 'inputErrorInteger' }

export function inputErrorText(field: { type: ValueType }, reason: InputFailure, t: Translate): string {
  if (reason === 'decimals') return t('inputErrorDecimals', { max: MAX_DECIMALS })
  return t(BY_REASON[reason] ?? BY_TYPE[field.type] ?? 'inputErrorNumber')
}

/** Ergebnis der Prüfung am Feld: Wert für den Rechenkern oder kurze Meldung für die Anzeige unter dem Feld. */
export type FieldCheck = { ok: true; value: CellValue } | { ok: false; message: string }

/**
 * Prüfung einer Eingabe am Feld, wie die Oberfläche sie zeigt: lesbar nach
 * `parseFieldInput` und bei Prozentfeldern zwischen 0 und 100 %. Prozentwerte
 * über 100 % (Quoten, Schwellen, Konfidenzniveau) sind in den Vorlagen sinnlos;
 * die Rechenkerne selbst bleiben unverändert und rechnen, was sie erhalten.
 */
export function checkFieldInput(field: { type: ValueType }, text: string, t: Translate): FieldCheck {
  const result = parseFieldInput(field, text)
  if (!result.ok) return { ok: false, message: inputErrorText(field, result.reason, t) }
  if (field.type === 'percent' && typeof result.value === 'number' && (result.value < 0 || result.value > 1)) return { ok: false, message: t('inputErrorPercent') }
  return result
}
