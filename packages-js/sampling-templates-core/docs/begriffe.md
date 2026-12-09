# Begriffsverzeichnis

Stand: Fassung 0.1.14 (Dezember 2026).

Dieses Verzeichnis legt fest, welche Begriffe der Stichprobenrechner und die
Fehlerhochrechnung verwenden und worauf sie sich stützen. Maßgeblich ist der
amtliche deutsche Wortlaut der Delegierten Verordnung (EU) 2023/67 (im
Folgenden DelVO, ABl. L 7 vom 10.1.2023) und der Verordnung (EU) 2021/1060
(im Folgenden Dachverordnung). Wo die Dachverordnung oder die Vorlage einen
anderen Ausdruck verwendet, nennt die Spalte „Abweichende Ausdrücke“ ihn mit
Fundstelle. Bei einem Widerspruch gilt die DelVO als die für die
Stichprobenmethoden speziellere Regelung; der Unterschied ist jeweils benannt.

Die Begriffe gelten für Bezeichnungen, Hinweise, Prüfhinweise, den Bericht
(Druckfassung für die Kommission), den Arbeitsstand als Datei und den
Excel-Export. Die englische Arbeitsübersetzung folgt der englischen Fassung
der DelVO (siehe `test/translations.spec.ts`, Tabelle `OLD_VARIANTS`).

Abkürzungen: Art. = Artikel, Abs. = Absatz, UAbs. = Unterabsatz, Nr. =
Nummer, Anh. = Anhang.

## Grundgesamtheit und Stichprobe

| Begriff in der Webfassung | Fundstelle | Abweichende Ausdrücke |
| --- | --- | --- |
| zu prüfende Grundgesamtheit (kurz: Grundgesamtheit) | Art. 2 Nr. 16, Art. 3 DelVO | „Prüfpopulation“ hat keine Fundstelle und wird nicht verwendet. Dachverordnung: „zu prüfende Grundgesamtheit“ (Art. 2 Nr. 35). |
| negative Grundgesamtheit | Art. 2 Nr. 15 DelVO | – |
| Buchwert der Grundgesamtheit (BV) | Anh. II DelVO, Symbolverzeichnis („insgesamt geltend gemachte Ausgaben“) | – |
| Stichprobeneinheit | Art. 3 Abs. 4, Art. 5 Abs. 5 DelVO | Dachverordnung Anh. XX Nr. 5.3: „Stichprobeneinheit“ (gleich). |
| Stichprobenumfang | Art. 5 Abs. 4 bis 7 DelVO | Dachverordnung Anh. XX Nr. 5.3: „Stichprobengröße“. Die Webfassung folgt der DelVO. |
| Mindestumfang (30 Einheiten, je Zufallsschicht drei) | Art. 5 Abs. 5 DelVO | – |
| begrenzter Stichprobenumfang (50 Einheiten) | Art. 5 Abs. 7 DelVO i. V. m. Art. 83 und Anh. XI Tabelle 2 Dachverordnung | Englisch „capped sample size“. |
| Stichprobenzeitraum, Stichprobenverfahren für mehrere Zeiträume | Art. 2 Nr. 14 DelVO | – |
| Neuberechnung des Stichprobenumfangs (Standard, global) | Art. 5 Abs. 6 DelVO | – |
| Zufallsschicht | Art. 2 Nr. 10 DelVO | DelVO nennt gleichrangig „Stichprobenschicht“. |
| umfassende Schicht | Art. 2 Nr. 11 DelVO | – |
| hochwertige / niedrigwertige Einheiten | Art. 4 Abs. 3, Art. 5 Abs. 2 UAbs. 2 DelVO | – |
| Auswahlintervall (SI) | Art. 5 Abs. 2 UAbs. 2 DelVO, Art. 2 Nr. 9 DelVO (systematische Auswahl bei PPS) | Dachverordnung Anh. XX Nr. 5.3: „Stichprobenintervall“. Die Webfassung folgt der DelVO. |
| Schichtung | Art. 4 Abs. 2 DelVO | – |
| Unterstichprobenverfahren, Unterstichprobeneinheit | Art. 2 Nr. 12 und 13, Art. 7 DelVO | Die Schrittbezeichnung lautet kurz „Unterstichproben“. |

## Verfahren

| Begriff in der Webfassung | Fundstelle | Abweichende Ausdrücke |
| --- | --- | --- |
| Stichprobenverfahren, Stichprobenmethode | Art. 2 Nr. 1 und 4 DelVO | – |
| statistisches / nichtstatistisches Stichprobenverfahren | Art. 2 Nr. 2 und 3, Art. 5 und 6 DelVO | – |
| MUS-Standardansatz | Art. 2 Nr. 5, Art. 5 Abs. 1 Buchst. a und Abs. 2 DelVO | – |
| einfaches Zufallsstichprobenverfahren (SRS) | Art. 2 Nr. 6, Art. 5 Abs. 1 Buchst. b und Abs. 3 DelVO | – |
| Wahrscheinlichkeit proportional zur Größe (PPS), gleiche Wahrscheinlichkeit | Art. 2 Nr. 8 und 9 DelVO | – |
| zweiseitiger / einseitiger Test (Testart) | Art. 2 Nr. 17 und 18, Anh. I Nr. 3 DelVO | – |

## Parameter

| Begriff in der Webfassung | Fundstelle | Abweichende Ausdrücke |
| --- | --- | --- |
| Signifikanzschwelle (höchstens 2 %) | Anh. I Nr. 1 DelVO i. V. m. Anh. XX Nr. 5.9 Dachverordnung | Die Vorlage sagt „Wesentlichkeitsschwelle“; der Ausdruck kommt weder in der DelVO noch in der Dachverordnung vor. Der Hinweis des ersten Felds je Blatt nennt ihn („In der Vorlage: Wesentlichkeitsschwelle.“), siehe `src/model/terms.ts`. |
| zulässiger Fehler (TE) | Anh. II DelVO, Symbolverzeichnis („höchstens 2 % der gesamten Ausgaben“) | Betrag in den Formeln zum Stichprobenumfang; die Signifikanzschwelle ist die zugehörige Quote. „Tolerierbarer Fehler“ hat keine Fundstelle und wird nicht verwendet. |
| Konfidenzniveau | Art. 2 Nr. 23, Anh. I Nr. 2 DelVO | – |
| Konfidenzintervall | Art. 2 Nr. 24 DelVO | – |
| Zuverlässigkeit des Verwaltungs- und Kontrollsystems (hoch / mittel / gering) | Anh. I Nr. 2 Satz 1 DelVO | Anh. I Nr. 2 Satz 3 DelVO sagt „niedrige Zuverlässigkeit“. Die Webfassung verwendet die Stufen aus Satz 1. Englisch „average“ statt „medium“. |
| Parameter z (z-Wert, z'-Wert) | Anh. I Nr. 3 DelVO | – |
| voraussichtlicher Fehler (AE), voraussichtliche Fehlerquote | Anh. I Nr. 4, Anh. II Symbolverzeichnis DelVO | Dachverordnung Anh. XX Nr. 5.3: „erwartete Fehlerquote“. Die Webfassung folgt der DelVO. |
| voraussichtliche Standardabweichung der Fehler oder Fehlerquoten (σ) | Anh. I Nr. 4 DelVO; Symbole σ_r, σ_e in Anh. II | Dachverordnung Anh. XX Nr. 5.3: „Standardabweichung“. |

## Ergebnisse

| Begriff in der Webfassung | Fundstelle | Abweichende Ausdrücke |
| --- | --- | --- |
| extrapolierter Fehler (EE) | Art. 2 Nr. 19, Art. 8 Abs. 2 DelVO | DelVO nennt gleichrangig „prognostizierter Fehler“ und beschreibt das Verfahren als „Extrapolation oder Hochrechnung“. Dachverordnung Art. 2 Nr. 34: „hochgerechnete Zufallsfehler“. Die Webfassung sagt „extrapolierter Fehler“; „Hochrechnung“ bleibt der Name des Werkzeugs und des Vorgangs. |
| Genauigkeit der Stichprobe (SE, kurz: Genauigkeit) | Art. 2 Nr. 22 DelVO | „Präzision“ hat keine Fundstelle im deutschen Wortlaut und wird nicht verwendet. |
| obere Fehlergrenze | Art. 2 Nr. 20 DelVO | „Fehlerobergrenze“ hat keine Fundstelle und wird nicht verwendet. |
| untere Fehlergrenze | Art. 2 Nr. 21 DelVO | – |
| abgegrenzte systembedingte Fehler | Art. 2 Nr. 20 und 21, Art. 8 Abs. 1 DelVO | Dachverordnung Art. 2 Nr. 34: „eingegrenzte systembedingte Fehler“; Art. 2 Nr. 33 definiert die „systembedingte Unregelmäßigkeit“. „Systemische Fehler“ hat keine Fundstelle im deutschen Wortlaut und wird nicht verwendet. |
| nicht berichtigte anomale Fehler | Art. 2 Nr. 20 und 21, Art. 8 Abs. 1 DelVO | Dachverordnung Art. 2 Nr. 34: „nicht korrigierte anomale Fehler“. |
| Gesamtfehler | Art. 2 Nr. 34 Dachverordnung | Die DelVO definiert den Ausdruck nicht; Art. 8 Abs. 1 DelVO beschreibt dieselbe Summe. |
| Gesamtfehlerquote | Art. 8 Abs. 1 DelVO, Art. 2 Nr. 35 Dachverordnung | Anh. XX Dachverordnung (Tabelle zu Abschnitt 9.2) sagt in Spalte „Gesamtfehlerquote“ gleich. |
| Restfehlerquote | Art. 2 Nr. 36, Art. 98 Abs. 5 Dachverordnung | Die DelVO kennt den Ausdruck nicht. Anh. XX Dachverordnung (Tabelle) sagt „Verbleibende Gesamtfehlerquote“ bzw. „Gesamtrestfehlerquote“. |
| Beträge nach Artikel 98 Absatz 6 | Art. 98 Abs. 6 Dachverordnung | – |
| Finanzkorrekturen | Art. 2 Nr. 36, Art. 103 Dachverordnung | – |
| Hochgerechnete Finanzkorrektur bis zur Signifikanzschwelle von 2 % | keine eigene Begriffsbestimmung | Rechenhilfe der Vorlage (Blatt 18). Grundlage ist das Ziel aus Art. 98 Abs. 5 Dachverordnung (Restfehlerquote höchstens 2 %). Offener Punkt, siehe unten. |
| Gesamtfehlerquote bei fehlenden Belegen oder nicht prüfbaren Vorhaben | Art. 8 Abs. 4, Anh. III DelVO | – |

## Schritte der Webfassung

Die Webfassung benennt die Arbeitsschritte statt der Blattnummern der Vorlage:
„Grundgesamtheit“ (Blatt 02), „Verfahren“ (Blätter 03 bis 16), „Unterstichproben“
(Blatt 17), „Gesamtfehlerquote“ (Blatt 18) und „Bericht“ (Blatt 20). Die
Blattnummern und Zellbezüge stehen nur noch im Excel-Export und im Abgleich
(`docs/abgleich.md`), weil sie dort der Zuordnung zur Vorlage dienen.

## Offene Punkte

Diese Punkte entscheidet die Prüfbehörde; die Webfassung hält bis dahin am
Wortlaut der DelVO fest.

1. Dachverordnung und DelVO beschreiben dieselben Größen mit verschiedenen
   Wörtern: „hochgerechnet / eingegrenzt / nicht korrigiert“ (Art. 2 Nr. 34
   Dachverordnung) gegenüber „extrapoliert / abgegrenzt / nicht berichtigt“
   (Art. 2 Nr. 20, Art. 8 Abs. 1 DelVO). Die Webfassung folgt der DelVO.
2. „Erwartete Fehlerquote“ und „Stichprobenintervall“ (Anh. XX Nr. 5.3
   Dachverordnung) gegenüber „voraussichtlicher Fehler“ (Anh. I Nr. 4 DelVO)
   und „Auswahlintervall“ (Art. 5 Abs. 2 DelVO). Für den jährlichen
   Kontrollbericht kann es sinnvoll sein, beide Ausdrücke zu nennen.
3. „Hochgerechnete Finanzkorrektur bis zur Signifikanzschwelle von 2 %“ hat
   keine Begriffsbestimmung. Der Ausdruck stammt aus der Vorlage.
4. Die Zuverlässigkeitsstufe heißt in Anh. I Nr. 2 DelVO einmal „gering“ und
   einmal „niedrig“.
5. Die KOM-Leitlinie zu Stichprobenverfahren liegt für den Abgleich nur in der
   englischen Fassung EGESIF_16-0014-00 vor. Die Fassung -01 ist nicht
   abgeglichen; die Begriffe dieses Verzeichnisses stützen sich deshalb nur
   auf DelVO und Dachverordnung.
