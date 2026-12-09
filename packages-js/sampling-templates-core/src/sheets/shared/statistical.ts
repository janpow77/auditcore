/**
 * Formeln, die in den statistischen Blättern 03–12 wortgleich vorkommen
 * (nur die Zellbezüge unterscheiden sich): Prüfhinweise zu Konfidenzniveau,
 * Signifikanzschwelle und TE > AE, rechnerischer und anzuwendender
 * Stichprobenumfang, begrenzter Umfang, untere Fehlergrenze und Würdigung.
 * Jedes Blatt ruft sie mit seinen Zellen auf; so stehen die Texte der Vorlage
 * genau einmal im Quelltext.
 */
import { eq, ge, gt, guard, isNumber, le, minus, n, ne, required, roundUp, sameNumber, sameText } from '../../excel/index'
import { unfounded } from '../../model/policy'
import type { CellValue, SheetContext } from '../../model/types'
import { SIZE_NOT_APPLICABLE } from './periods'

/** Mittlere Zuverlässigkeit, Konfidenzniveau mindestens 90 %: Es erfüllt auch die Anforderung bei geringer Zuverlässigkeit. */
export const AVERAGE_AT_LEAST_90 = '✔ mittel: mind. 90 % – erfüllt auch die Anforderung bei geringer Zuverlässigkeit'
/** Mittlere Zuverlässigkeit, Konfidenzniveau höchstens 60 %: das Niveau bei hoher Zuverlässigkeit. */
export const AVERAGE_AT_MOST_60 = '⚠ mittel: höchstens 60 % – unter dem Niveau für mittlere Zuverlässigkeit, begründen'

/**
 * Prüfung Konfidenzniveau gegen Systembewertung (Anh. I Nr. 2). Bei „mittel“
 * legt Anh. I nur die Eckwerte fest (60 % bei hoher, 90 % bei geringer
 * Zuverlässigkeit). Die Vorlage verlangt eine Begründung auch bei 90 % und
 * mehr; ein solches Niveau erfüllt aber sogar die Anforderung bei geringer
 * Zuverlässigkeit (✔). Zu begründen ist nur ein Niveau von 60 % oder weniger:
 * Es liegt unter dem Niveau für mittlere Zuverlässigkeit (`docs/abweichungen.md`).
 */
export function checkConfidence(reliability: CellValue | undefined, confidence: CellValue | undefined): CellValue {
  if (typeof reliability !== 'string' || reliability === '' || !isNumber(confidence)) return null
  if (sameText(reliability, 'gering')) return ge(confidence, 0.9) ? '✔ mind. 90 % eingehalten' : '✖ gering: mind. 90 % erforderlich'
  if (sameText(reliability, 'hoch')) return ge(confidence, 0.6) ? '✔ mind. 60 % eingehalten' : '✖ hoch: mind. 60 % erforderlich'
  if (ge(confidence, 0.9)) return AVERAGE_AT_LEAST_90
  return gt(confidence, 0.6) ? '✔ mittel: Wert zwischen den Eckwerten' : AVERAGE_AT_MOST_60
}

/** Höchste zulässige Signifikanzschwelle (2 %). */
export const MAX_MATERIALITY = 0.02

/** Prüfung Signifikanzschwelle (höchstens 2 %). */
export function checkMateriality(materiality: CellValue | undefined): CellValue {
  if (!isNumber(materiality)) return null
  return le(materiality, MAX_MATERIALITY) ? '✔ ≤ 2 %' : '✖ unzulässig: höchstens 2 %'
}

/**
 * Schwelle, gegen die gewürdigt wird: die eingegebene, höchstens aber 2 %. Die
 * Vorlage würdigt gegen die eingegebene Schwelle, auch wenn sie unzulässig ist
 * (dann „✔“ bei einer Gesamtfehlerquote von etwa 4 % gegen 5 %).
 */
export function assessedMateriality(materiality: CellValue | undefined): number {
  return isNumber(materiality) && gt(materiality, MAX_MATERIALITY) ? MAX_MATERIALITY : n(materiality)
}

/** Zusatz der Würdigung, wenn die eingegebene Schwelle über 2 % liegt. */
export const CAPPED_MATERIALITY = ' – gewürdigt gegen 2 % (eingegebene Signifikanzschwelle unzulässig)'

/** Würdigung mit dem Zusatz bei unzulässiger Schwelle. */
export function withCappedNote(verdict: CellValue, materiality: CellValue | undefined): CellValue {
  return typeof verdict === 'string' && isNumber(materiality) && gt(materiality, MAX_MATERIALITY) ? `${verdict}${CAPPED_MATERIALITY}` : verdict
}

/** Prüfhinweis bei AE > TE (KOM-Leitfaden EGESIF_16-0014-01, 7.1); die Vorlage zeigt hier „✖ TE ≤ AE: Stichprobenumfang nicht bestimmbar“. */
export const ANTICIPATED_ABOVE_TOLERABLE = '⚠ AE > TE: Umfang mit der geplanten Genauigkeit |TE − AE| (KOM-Leitfaden EGESIF_16-0014-01 [Leitfaden 2014–2020, für 2021–2027 entsprechend angewandt], 7.1)'
/** Prüfhinweis bei AE = TE. */
export const TOLERABLE_EQUALS_ANTICIPATED = '✖ TE = AE: Stichprobenumfang nicht bestimmbar (Division durch null)'

/**
 * Prüfung TE > AE; `rate` ist die Eingabe der voraussichtlichen Fehlerquote.
 * Nach KOM-Leitfaden EGESIF_16-0014-01 (7.1, S. 183) plant die Prüfbehörde
 * auch bei AE > TE, mit der Genauigkeit |TE − AE|; nicht bestimmbar ist der
 * Umfang nur bei AE = TE. Die Vorlage zeigt für beides „✖ TE ≤ AE“.
 */
export function checkTolerableError(tolerable: CellValue | undefined, anticipated: CellValue | undefined, rate: CellValue | undefined): CellValue {
  if (eq(n(tolerable), 0) || !isNumber(rate)) return null
  if (gt(n(tolerable), n(anticipated))) return '✔ TE > AE'
  return eq(n(tolerable), n(anticipated)) ? TOLERABLE_EQUALS_ANTICIPATED : ANTICIPATED_ABOVE_TOLERABLE
}

/** Größen der Formel n = (z · BV · σ / (TE − AE))². */
export interface SizeTerms {
  z: CellValue | undefined
  bookValue: CellValue | undefined
  deviation: CellValue | undefined
  tolerable: CellValue | undefined
  anticipated: CellValue | undefined
}

/**
 * Rechnerischer Stichprobenumfang, aufgerundet. Bei AE > TE nach KOM-Leitfaden
 * EGESIF_16-0014-01 (7.1) mit |TE − AE| (die quadrierte Formel liefert das); die
 * Vorlage zeigt dort „TE ≤ AE“ und keinen Umfang. Bei AE = TE nicht anwendbar
 * (Division durch null).
 */
export function computedSampleSize(terms: SizeTerms): CellValue {
  if (eq(n(terms.tolerable), 0) || !isNumber(terms.anticipated)) return null
  if (eq(n(terms.tolerable), terms.anticipated)) return SIZE_NOT_APPLICABLE
  return guard(() => roundUp(((required(terms.z) * required(terms.bookValue) * required(terms.deviation)) / minus(n(terms.tolerable), n(terms.anticipated))) ** 2))
}

/**
 * Der rechnerische Umfang ist offen, weil eine Angabe fehlt, mit der die
 * Vorlage als 0 weiterrechnen würde (voraussichtliche Fehlerquote,
 * Standardabweichung): TE und z liegen vor, der Umfang nicht.
 */
export function isSizePending(computed: CellValue | undefined, tolerable: CellValue | undefined, z: CellValue | undefined): boolean {
  return (computed ?? null) === null && ne(n(tolerable), 0) && isNumber(z)
}

/** Zulässigkeit und Höhe des begrenzten Stichprobenumfangs (Art. 5 Abs. 7; Art. 83 VO (EU) 2021/1060). */
export function limitedSampleSize(apply: CellValue | undefined, article83: CellValue | undefined, category: CellValue | undefined): [check: string, size: number | null] {
  if (!sameText(apply, 'Ja')) return ['Nicht angewandt – Anh. I und II gelten', null]
  if (sameText(article83, 'Ja')) return ['✔ 30 Einheiten (Art. 83 VO (EU) 2021/1060)', 30]
  if (sameNumber(category, 1) || sameNumber(category, 2)) return ['✔ 50 Einheiten zulässig (Art. 5 Abs. 7)', 50]
  return ['✖ unzulässig: nur Kategorie 1 oder 2', null]
}

/**
 * Anzuwendender Stichprobenumfang: mindestens 30, gegebenenfalls begrenzt.
 * `pending` (siehe `isSizePending`) lässt ihn offen statt auf 30 bzw. den
 * begrenzten Umfang zu fallen.
 */
export function appliedSampleSize(computed: CellValue | undefined, limit: number | null, pending: boolean): CellValue {
  if (pending) return null
  const atLeast30 = isNumber(computed) ? Math.max(computed, 30) : null
  if (limit === null) return atLeast30
  return atLeast30 === null ? limit : Math.min(atLeast30, limit)
}

/** Mindestens drei Einheiten in der Zufallsschicht (Art. 5 Abs. 5), ungeschichtete Blätter. */
export function checkMinimumUnits(units: CellValue | undefined): CellValue {
  if (!isNumber(units)) return null
  return ge(units, 3) ? '✔ ≥ 3 Einheiten' : '✖ < 3 Einheiten (Art. 5 Abs. 5)'
}

/**
 * Mindestens drei Einheiten je Zufallsschicht (Art. 5 Abs. 5), Schichtzeile:
 * `IF(n_h>=3;"✔ ≥ 3";"✖ < 3")`. Gibt es keinen Umfang je Schicht (`""`, etwa bei
 * „TE ≤ AE“), vergleicht die Vorlage eine leere Textzelle mit 3; ein Text ist im
 * Größenvergleich größer als jede Zahl, sie zeigt dann „✔ ≥ 3“. Das ist ein
 * Prüfhinweis ohne Grundlage (`unfounded`): Die Webfassung zeigt ihn nach der
 * geltenden Richtlinie nicht. `open`: Der Umfang fehlt nur, weil eine Angabe fehlt.
 */
export function checkStratumUnits(units: CellValue | undefined, open: boolean, context: Pick<SheetContext, 'policy'> | undefined): CellValue {
  if (isNumber(units)) return ge(units, 3) ? '✔ ≥ 3' : '✖ < 3'
  return open ? null : unfounded(context, '✔ ≥ 3')
}

/** Prüfung Iteration: Einheiten der Zufallsschicht mit BV über dem Auswahlintervall. */
export function checkIteration(units: CellValue | undefined): CellValue {
  if (!isNumber(units)) return null
  return eq(units, 0) ? '✔ keine weitere Iteration' : '⚠ Einheiten umgliedern und Intervall neu berechnen'
}

/** Untere Fehlergrenze: nur beim zweiseitigen Test. */
export function lowerErrorLimit(testType: CellValue | undefined, projected: CellValue | undefined, precision: CellValue | undefined, systemic: CellValue | undefined, anomalous: CellValue | undefined): CellValue {
  if (sameText(testType, 'einseitig')) return 'n. a. (einseitiger Test)'
  return guard(() => required(projected) - required(precision) + n(systemic) + n(anomalous))
}

/** Würdigung ohne obere Fehlergrenze (keine Zahl): Die Vorlage meldet sie dann als „über der Schwelle“. */
export const UPPER_LIMIT_UNDETERMINED = '⚠ GFQ unter der Schwelle, obere Fehlergrenze nicht bestimmbar – weitere Würdigung'

/**
 * Würdigung gegen die Signifikanzschwelle, höchstens 2 % (`assessedMateriality`).
 * Die Vorlage vergleicht eine leere Zelle der oberen Fehlergrenze als Text, der
 * größer ist als jede Zahl, und meldet „obere Fehlergrenze über der Schwelle“,
 * obwohl es keine gibt; die Webfassung sagt „nicht bestimmbar“.
 */
export function assessment(totalErrorRate: CellValue | undefined, upperLimitRate: CellValue | undefined, materiality: CellValue | undefined): CellValue {
  if (!isNumber(totalErrorRate)) return null
  const threshold = assessedMateriality(materiality)
  const verdict = (): string => {
    if (gt(totalErrorRate, threshold)) return '✖ Gesamtfehlerquote über der Signifikanzschwelle'
    if (!isNumber(upperLimitRate)) return UPPER_LIMIT_UNDETERMINED
    return gt(upperLimitRate, threshold) ? '⚠ GFQ unter, obere Fehlergrenze über der Schwelle – weitere Würdigung' : '✔ GFQ und obere Fehlergrenze unter der Schwelle'
  }
  return withCappedNote(verdict(), materiality)
}

/** Englischer Zusatz zu `CAPPED_MATERIALITY`. */
export const CAPPED_MATERIALITY_EN = ' – assessed against 2 % (materiality threshold entered is not permitted)'

/** Übersetzungen der Würdigung samt der Fassung mit Zusatz bei unzulässiger Schwelle. */
export function assessmentTextsEn(verdicts: Readonly<Record<string, string>>): Record<string, string> {
  return Object.fromEntries(Object.entries(verdicts).flatMap(([de, en]) => [[de, en], [`${de}${CAPPED_MATERIALITY}`, `${en}${CAPPED_MATERIALITY_EN}`]]))
}

/** Englische Fassung der Würdigung (Blätter 03–12). */
export const ASSESSMENT_EN: Readonly<Record<string, string>> = assessmentTextsEn({
  '✖ Gesamtfehlerquote über der Signifikanzschwelle': '✖ total error rate above the materiality threshold',
  '⚠ GFQ unter, obere Fehlergrenze über der Schwelle – weitere Würdigung': '⚠ total error rate below, upper error limit above the threshold – further assessment',
  '✔ GFQ und obere Fehlergrenze unter der Schwelle': '✔ total error rate and upper error limit below the threshold',
  [UPPER_LIMIT_UNDETERMINED]: '⚠ total error rate below the threshold, upper error limit cannot be determined – further assessment',
})

/** Englische Fassung der Prüfung des Konfidenzniveaus bei mittlerer Zuverlässigkeit (neue Texte der Webfassung). */
export const CONFIDENCE_EN: Readonly<Record<string, string>> = {
  [AVERAGE_AT_LEAST_90]: '✔ average: at least 90 % – also meets the requirement for low reliability',
  [AVERAGE_AT_MOST_60]: '⚠ average: 60 % or less – below the level for average reliability, justify',
}
