/**
 * Amtliche Begriffe statt der Begriffe der Vorlage (Entscheidung des Inhabers
 * vom 17.10.2026, DelVO-Abgleich Abschnitt 7). Die Vorlage sagt
 * „Wesentlichkeitsschwelle“; amtlich ist „Signifikanzschwelle“ (Anhang I Nr. 1
 * DelVO (EU) 2023/67, Anhang XX Nr. 5.9 VO (EU) 2021/1060). Die Webfassung
 * verwendet den amtlichen Begriff in Bezeichnungen, Texten, Hinweisen, Bericht
 * und Export. Beim ersten Vorkommen je Blatt nennt der Hinweis des Felds den
 * Begriff der Vorlage („In der Vorlage: Wesentlichkeitsschwelle.“); die
 * Bezeichnung selbst bleibt kurz (seit 0.1.14, vorher in Klammern an der
 * Bezeichnung). Beim Lesen einer Arbeitsmappe gelten beide Begriffe als gleich.
 * Englisch bleibt „materiality threshold“ wie in der englischen DelVO.
 */
import type { MethodDefinition } from './definition'
import type { CellValue } from './types'

/** Amtlicher Begriff (DelVO, deutsche Fassung). */
export const OFFICIAL_THRESHOLD_TERM = 'Signifikanzschwelle'

/** Begriff der Vorlage. */
export const TEMPLATE_THRESHOLD_TERM = 'Wesentlichkeitsschwelle'

/** Erstes Vorkommen je Blatt: Hinweis auf den Begriff der Vorlage, vor dem übrigen Hinweis des Felds. */
export const THRESHOLD_TERM_FIRST = `In der Vorlage: ${TEMPLATE_THRESHOLD_TERM}.`

/** Text mit dem amtlichen Begriff statt des Begriffs der Vorlage; andere Werte bleiben. */
export function officialWording<T extends CellValue | boolean>(value: T): T {
  return (typeof value === 'string' ? value.replaceAll(TEMPLATE_THRESHOLD_TERM, OFFICIAL_THRESHOLD_TERM) : value) as T
}

/**
 * Definition mit dem Begriff der Vorlage im Hinweis des ersten Felds des Blatts,
 * dessen Bezeichnung den amtlichen Begriff trägt (Reihenfolge der Abschnitte und Felder).
 */
export function withTemplateTerm(definition: MethodDefinition): MethodDefinition {
  let done = false
  const sections = definition.sections.map((section) => ({
    ...section,
    fields: section.fields.map((field) => {
      if (done || !field.label.includes(OFFICIAL_THRESHOLD_TERM)) return field
      done = true
      return { ...field, hint: field.hint ? `${THRESHOLD_TERM_FIRST} ${field.hint}` : THRESHOLD_TERM_FIRST }
    }),
  }))
  return done ? { ...definition, sections } : definition
}
