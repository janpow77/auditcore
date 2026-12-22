# Standardbewegungen

Zwanzig kleine Bewegungen für alle FlowAudit-Oberflächen, unabhängig von Vue und React.
Stile: `@auditcore/ui-core/styles/motion.css` (auch in `style.css` enthalten).
Helfer: `animateMove`, `bindGlide`, `holdToConfirm`, `shake`, `spotlight`, `motionSpeed` aus `@auditcore/ui-core`.

| Nr. | Bewegung | Einsatz | Baustein |
|---|---|---|---|
| 1 | Schalter gibt nach | Einstellungen an/aus | `.fa-switch` mit `role="switch"` und `aria-checked` |
| 2 | Knopf wird zum Fortschritt | Hochladen, Ausführen, Export | `.fa-progress-button`, `data-state`, `--fa-progress`; ohne echten Prozentwert `data-indeterminate` |
| 3 | Gleitende Markierung | Tabs, Umschalter | `.fa-glide` und `bindGlide` |
| 4 | Haken zeichnet sich | Gespeichert | `.fa-check[data-on]` |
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

## Regeln

- Bewegung beantwortet eine Frage: Hat der Klick gewirkt, wo ist es hin, ist es fertig?
- Zustandswechsel dauern 120, 200 oder 320 ms (`--fa-motion-fast|base|slow`). Eingaben sind nie blockiert.
- Reduzierte Bewegung ist eingebaut. `--fa-motion-speed` an `:root` skaliert alle Dauern, `0` schaltet ab.
- Nie einen Prozentwert erfinden. Zustand nie allein durch Bewegung oder Farbe zeigen.
- Ohne Bewegung bleiben: Seitenwechsel, Text beim Öffnen, Hintergründe, hochzählende Zahlen.
- Dialog, Menü, Blatt und Hinweis sind nur Bewegung. Fokusführung, Escape und `role` liefert die Komponente
  (zum Beispiel `FaDialog`).
