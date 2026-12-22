# Standardbewegungen

Zwanzig kleine Bewegungen für alle FlowAudit-Oberflächen, unabhängig von Vue und React.
Stile: `@auditcore/ui-core/styles/motion.css` (auch in `style.css` enthalten).
Helfer: `animateMove`, `bindGlide`, `holdToConfirm`, `shake`, `spotlight`, `motionSpeed` aus `@auditcore/ui-core`.

| Nr. | Bewegung | Einsatz | Baustein |
|---|---|---|---|
| 1 | Schalter gibt nach | Einstellungen an/aus | `.fa-switch` mit `role="switch"` und `aria-checked` |
| 2 | Knopf wird zum Fortschritt | Hochladen, Ausführen, Export | `.fa-progress-button`, `data-state`, `--fa-progress`; ohne echten Prozentwert `data-indeterminate` |
| 3 | Gleitende Markierung | Tabs, Umschalter | `.fa-glide` und `bindGlide` |
| 4 | Haken zeichnet sich | Gespeichert | `.fa-draw-check[data-on]` |
| 5 | Klappt weg | Zelle ausblenden, Eintrag löschen | `.fa-fold[data-open]` |
| 6 | Suche klappt auf | Kopfzeile auf Handy und Tablet | `.fa-search-expand[data-open]` |
| 7 | Abschnitt klappt auf | Gliederung, Akkordeon | `.fa-chevron` und `.fa-fold` |
| 8 | Dialog kommt nach vorn | Eingabefenster | `.fa-pop[data-open]` |
| 9 | Rutscht an seinen Platz | Kanban, Umsortieren | `animateMove` |
| 10 | Kopfschütteln | ungültige Eingabe | `shake`, immer mit Meldung in Worten |
| 11 | Hinweis mit Rückgängig | nach Ausblenden, Verschieben | `.fa-toast[data-open]` |
| 12 | Platzhalter atmet | Laden ab etwa 300 ms | `.fa-skeleton` |
| 13 | Menü wächst aus dem Knopf | Kontextmenüs | `.fa-pop.fa-pop--menu` |
| 14 | Symbol wechselt | Kopieren, Anheften | `.fa-swap[data-swapped]` |
| 15 | Halten zum Bestätigen | endgültiges Löschen | `.fa-hold` und `holdToConfirm`; kurzer Klick öffnet eine Rückfrage |
| 16 | Blatt von unten | Mobilmenü „Mehr“ | `.fa-sheet[data-open]` |
| 17 | Fundstelle leuchtet auf | Suchtreffer, neue Zelle | `spotlight` |
| 18 | Karte hebt sich | Ziehen und Ablegen | `.fa-lift[data-dragging]`, `.fa-drop-line[data-on]` |
| 19 | Prüfpunkt abhaken | Checklisten | `<input type="checkbox" class="fa-tick">` |
| 20 | Fortschrittsring | Stand einer Checkliste | `.fa-ring`, `.fa-ring__value`, `--fa-progress` |

## Aufbau

- Schalter: `.fa-switch > .fa-switch__track > .fa-switch__thumb`, daneben der Text.
- Fortschritt und Halten: `.fa-progress-button__bar` oder `.fa-hold__bar` als erstes Kind; beim Fortschritt der Text in `.fa-progress-button__label` und während der Arbeit `aria-busy="true"`.
- Gleitende Markierung: `.fa-glide__pill` als direktes Kind; Einträge dürfen verschachtelt sein. Nach dem Hinzufügen von Einträgen erst `destroy()`, dann `bindGlide` neu aufrufen; `destroy()` auch beim Entfernen der Komponente.
- Klappen: genau ein Kind ohne eigenen Innenabstand, Abstände gehören eine Ebene tiefer.
- Haken und Ring: `pathLength="1"` am `path` oder `circle`, Ring mit Textwert daneben.
- Symbolwechsel: beide Symbole mit `aria-hidden="true"`, den Zustand als Text angeben.
- Fundstelle: `spotlight` zeigt bei reduzierter Bewegung nichts. Die Fundstelle braucht zusätzlich Fokus oder eine bleibende Markierung.
- Halten: gesperrte (`disabled`, `aria-disabled`) und entfernte Knöpfe lösen nichts aus.

## Regeln

- Bewegung beantwortet eine Frage: Hat der Klick gewirkt, wo ist es hin, ist es fertig?
- Zustandswechsel dauern 120, 200 oder 320 ms (`--fa-motion-fast|base|slow`). Eingaben sind nie blockiert.
- Reduzierte Bewegung ist eingebaut. `--fa-motion-speed` an `:root` skaliert alle Dauern, `0` schaltet ab.
- Nie einen Prozentwert erfinden. Zustand nie allein durch Bewegung oder Farbe zeigen.
- Ohne Bewegung bleiben: Seitenwechsel, Text beim Öffnen, Hintergründe, hochzählende Zahlen.
- Dialog, Menü, Blatt und Hinweis sind nur Bewegung. Fokusführung, Escape und `role` liefert die Komponente
  (zum Beispiel `FaDialog`).
