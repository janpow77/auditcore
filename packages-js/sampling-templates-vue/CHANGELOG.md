# Changelog @auditcore/sampling-templates-vue

## 0.1.20 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung; neue Version, weil sich Paketinhalte geändert haben.

- Exakte Bindungen angehoben: `@auditcore/common@0.1.2`,
  `@auditcore/sampling-templates-core@0.1.17`.
- Bereiche auf `@auditcore/ui` `>=0.4.0 <0.10.0` und `@auditcore/ui-core`
  `>=0.3.0 <0.9.0` erweitert (ui 0.9.0 und ui-core 0.8.0 ergänzen nur die
  Standardbewegungen, die dieses Paket nicht nutzt).

## 0.1.19 – 2026-12-09

Exakt an `@auditcore/sampling-templates-core` 0.1.16 gebunden. Rechtefrage
(§ 43 UrhG) geklärt, Veröffentlichung am 09.12.2026 freigegeben.

- README: Versionsangaben nachgezogen, Abschnitt „Lizenz und
  Herkunftsnachweis“ mit der Freigabe.

## 0.1.18 – 2026-12-09

Exakt an `@auditcore/sampling-templates-core` 0.1.15 gebunden. Rechtefrage
geklärt, Veröffentlichung am 09.12.2026 freigegeben; die Release-Sperre in
`scripts/npm_publish.py` ist aufgehoben.

- Die Sperrmeldung bei offenen ungültigen Eingaben steht außerhalb der
  Schrittschaltfläche und damit auf jeder Seite, auch im Bericht.
- „Verfahren ändern“ geht über den Schrittwächter: Ein ungültig getippter Wert
  geht nicht mehr still verloren (Meldung und Fokus im Feld).

## 0.1.17 – 2026-12-09

Exakt an `@auditcore/sampling-templates-core` 0.1.15 gebunden (noch nicht
veröffentlicht; Release-Sperre in `scripts/npm_publish.py`).

- Ergebnis: Der Prüfstatus jedes Hinweises steht sichtbar als Wort („erfüllt“,
  „nicht erfüllt“, „fachlich zu würdigen“), nicht nur als Farbe (WCAG 1.4.1).
- „Weiter“ und die Schrittleiste wechseln den Schritt nicht, solange ungültige
  Eingaben offen sind: Meldung (`role="alert"`) und Fokus im ersten
  betroffenen Feld (`useStepGuard`); sonst gingen die Eingaben still verloren.
- Feldfehler in einer eigenen höflichen Live-Region am Feld; die
  Sammelansage wiederholt „Bitte prüfen“ nicht mehr (keine Doppelansage).
- Freiwillige Optionsfelder: Auswahl „keine Angabe“ setzt das Feld wieder
  auf leer.

## 0.1.16 – 2026-12-09

Exakt an `@auditcore/sampling-templates-core` 0.1.14 gebunden (noch nicht
veröffentlicht; nur lokal gepackt). Formularführung nach dem Muster
behördlicher Formulare; Rechenlogik unverändert.

- Je Schritt ein Einleitungssatz und genau eine Hauptschaltfläche „Weiter zu
  „…““; „Beispiel laden“ sichtbar im Kopf statt im Menü „Arbeitsstand“.
- Eingaben gestapelt: Bezeichnung über dem Feld, darunter in gedämpfter Farbe
  Vorgabe der Vorlage (mit Kennzeichen „Vorgabe“, solange unverändert),
  Vorbelegung und Übernahme; freiwillige Angaben mit „(freiwillig)“, Hinweis
  zu den Pflichtangaben am Formular.
- € und % als Zusatz im Feld, Feldbreite nach Inhalt, Zahlen rechtsbündig mit
  tabular-nums; nach dem Verlassen im deutschen Format.
- Fehlermeldungen erst nach dem Verlassen, unter dem Feld, über
  `aria-describedby` verbunden, `aria-invalid`; Prozentwerte über 100 %
  werden abgelehnt.
- Auswahl mit bis zu drei Möglichkeiten als Optionsfelder (`radiogroup`).
- Fehlerfälle im Bericht: befüllte Zeilen und „Fehlerfall hinzufügen“;
  Unterstichproben und Fehlerfälle auf schmalen Bildschirmen als Karten.
- Formel und Fundstelle hinter dem Info-Symbol; Berichtsseite ohne
  Eingabezeilen, Prüfsumme im zugeklappten „Technischen Nachweis“.

## 0.1.15 – 2026-11-29

Bereiche der Abhängigkeiten erweitert: `@auditcore/ui` `>=0.4.0 <0.9.0`, `@auditcore/ui-core` `>=0.3.0 <0.8.0` (0.8.0 und 0.7.0 ergänzen die Eigenschaft `sanitize` in „PDF schwärzen“, die dieses Paket nicht nutzt); keine Änderung am Paket selbst.

## 0.1.14 – 2026-11-26

Bereiche der Abhängigkeiten erweitert: `@auditcore/ui` `>=0.4.0 <0.8.0`, `@auditcore/ui-core` `>=0.3.0 <0.7.0` (0.7.0 und 0.6.0 ergänzen den Prüfpunkt-Baum des Datenschutz-Assistenten und Vorgaben für „PDF schwärzen“, die dieses Paket nicht nutzt); keine Änderung am Paket selbst.

## 0.1.13 – 2026-11-25

Bereiche der Abhängigkeiten erweitert: `@auditcore/ui` `>=0.4.0 <0.7.0`, `@auditcore/ui-core` `>=0.3.0 <0.6.0` (0.6.0 und 0.5.0 ergänzen „PDF schwärzen“ und ändern Kennungsprüfung und RER-Anzeige, die dieses Paket nicht nutzt); keine Änderung am Paket selbst.

## 0.1.13-lokal – 2026-11-23 (nur lokal gepackt für ECOHESION)

Exakt an `@auditcore/sampling-templates-core` 0.1.13 gebunden (Befunde der
Prüfung vom 23.11.2026: Plausibilität der Eingaben, Würdigung gegen höchstens
2 %, Würdigung ohne obere Fehlergrenze, Konfidenzniveau bei mittlerer
Zuverlässigkeit). Unplausible Eingaben erscheinen in Ergebnisspalte und
Kennzahlenleiste als „Eingabe ungültig“ mit der verletzten Regel.

## 0.1.12 – 2026-10-18

Exakt an `@auditcore/sampling-templates-core` 0.1.12 gebunden. Ergebnisspalte,
Kennzahlenleiste und die `aria-live`-Ansage nennen eine ungültige Eingabe, die
eine Kennzahl offen lässt („Eingabe ungültig. Ungültige Eingabe: …“), statt
nur „—“ zu zeigen.

## 0.1.11 – 2026-10-18

Exakt an `@auditcore/sampling-templates-core` 0.1.11 gebunden.

- Jedes Feld mit nicht lesbarer Eingabe geht als ungültig in die Rechnung
  (vorher nur vorbelegte Felder): Ergebnisspalte und Kennzahlenleiste melden
  „Eingabe ungültig“ in allen abhängigen Größen, statt still mit 0 oder „keine“
  zu rechnen. Ohne obere Fehlergrenze keine Ampel.

## 0.1.10 – 2026-10-17

Exakt an `@auditcore/sampling-templates-core` 0.1.10 gebunden (Auflagen der
Nachprüfung: Erkennung der umfassenden Schicht, Plausibilität von Abschnitt F,
neue Prüfzelle C39, Hinweise). Ohne eigene Änderung an der Komponente.

## 0.1.9 – 2026-10-17

Exakt an `@auditcore/sampling-templates-core` 0.1.9 gebunden. Der Kern rechnet
nach den Vorgaben der KOM (DelVO und KOM-Leitfaden EGESIF_16-0014-01): Umfang
bei AE > TE mit |TE − AE|, bei AE = TE nicht anwendbar; Blatt 18 mit dem neuen
freiwilligen Abschnitt F (Lage der berührten Einheiten). Die Komponente zeigt
das ohne eigene Änderung; die Ergebnisspalte nennt bei AE = TE „nicht
bestimmbar (TE = AE, Division durch null)“.

## 0.1.8 – 2026-10-17

Exakt an `@auditcore/sampling-templates-core` 0.1.8 gebunden. Der Kern rechnet
nach Entscheidung des Inhabers vom 17.10.2026 an zwei Stellen nach der DelVO
(Genauigkeit bei Ersetzung in Tabelle 2, globale Neuberechnung bei AE ≥ TE);
die Komponente zeigt das ohne eigene Änderung mit den neuen Hinweisen.

## 0.1.7 – 2026-10-17

Exakt an `@auditcore/sampling-templates-core` 0.1.7 gebunden (DelVO-Abgleich).

- Amtlicher Begriff „Signifikanzschwelle“ auch in Kennzahlenleiste, Skala und
  Ampel („unter/über der Signifikanzschwelle“).
- Neue Hinweise zu Abweichungen der Vorlage von der DelVO und die neu
  gekennzeichneten Auslegungen erscheinen ohne Änderung an der Komponente in
  Ergebnisspalte, Bericht und Export.

## 0.1.6 – 2026-10-17

Exakt an `@auditcore/sampling-templates-core` 0.1.6 gebunden (Rechensemantik
und Sollwerte nach Microsoft Excel).

- Vorbelegte Felder (z. B. BV und N aus Blatt 02): Eine nicht lesbare Eingabe
  („abc“) rechnet nicht mehr still mit dem Wert aus Blatt 02 weiter. Das Feld
  ist ungültig, abhängige Größen zeigen „—“, Ergebnisspalte und
  Kennzahlenleiste „Eingabe ungültig“; erst ein geleertes Feld übernimmt
  wieder die Vorbelegung. Hängt kein Ergebnis am Feld (N in Blatt 03), ist nur
  das Feld markiert.
- Summen in 04, 06, 16 bei leerem Formular, unverändert und jetzt genau
  beschrieben: Die Summen der freiwilligen Gruppen (n_eh, BV_eh, ΣE_eh,
  Iterationseinheiten) zeigen 0 wie die Vorlage; die Summe der Fehlerquoten
  der Zufallsschicht (Σ E/BV) ist keine freiwillige Gruppe und zeigt „—“
  (Angabe fehlt), die Vorlage dort 0.
- Fußzeile: geprüft gegen die Neuberechnung der Vorlage in Microsoft Excel.

## 0.1.5 – 2026-10-17

Zusammenführung des Arbeitsassistenten (0.1.3/0.1.4 vom 14.10.2026) mit den
Regeln für freiwillige Eingaben; exakt an `@auditcore/sampling-templates-core`
0.1.5 gebunden.

- Eine nicht lesbare Eingabe („abc“) meldet auch in den abhängigen Werten, in
  der Kennzahlenspalte und in der Kennzahlenleiste „Eingabe ungültig“ statt
  „Angabe fehlt“.
- Kernpaket 0.1.5: freiwillige Eingaben nach der Vorlage und nach Entscheidung
  des Inhabers vom 17.10.2026.

## 0.1.4 – 2026-10-14

Hinweise der Abnahme des Einbaus (noch nicht veröffentlicht); keine Änderung
am Rechenkern.

- Prop `workspaceMenu` (Standard `true`): Die Anwendung kann das Menü
  „Arbeitsstand“ selbst führen; dafür neue Methoden `runAction(aktion)` und
  `openFile(datei)` mit derselben Rückfrage bei ungesicherten Änderungen.
- Kompakte, klebende Kennzahlenleiste in schmalen Behältern (Hauptgröße,
  Gesamtfehlerquote, obere Fehlergrenze, Ampel); Abstand über
  `--fa-st-sticky-top`. Im Druck ausgeblendet.
- Beispielwerte: Das Feld „Stand“ des Berichts (Blatt 20) trägt das heutige
  Datum statt des festen Datums der Beispielwerte.

## 0.1.3 – 2026-10-14

Oberfläche als Arbeitsassistent statt Blattansicht (noch nicht veröffentlicht);
keine Änderung am Rechenkern.

- Verfahrensauswahl als Filter: Methode, Zahl der Zeiträume und Schichtung
  führen auf genau ein Verfahren, das mit „Verfahren verwenden“ übernommen
  wird. Die Blattkacheln und die Tabelle Zeiträume × Schichtung entfallen; nur
  die Altvorlagen erscheinen weiter als Liste.
- Kurzerklärungen zu MUS, PPS, einfacher Zufallsstichprobe und Startwert.
- Nummerierte Schrittleiste mit Teilschritt „Verfahren wählen › Parameter und
  Ergebnis“; Blattnummern stehen nicht mehr in Kopfzeile und Kapsel.
- Kennzahlenspalte: Hauptgröße, hervorgehobene Kennzahlen als Karten, Skala mit
  Ampel gegen die Wesentlichkeitsschwelle, übrige Kennzahlen kompakt.
- Menü „Arbeitsstand“: „Als JSON sichern“, „Datei einlesen …“, „Zurücksetzen“.
- Tests auf die neue Auswahl umgestellt (Hilfen `pickVariant` bzw. `e2e/pick.ts`).

## 0.1.2 – 2026-10-14

Befunde der Abnahme des Einbaus (noch nicht veröffentlicht).

- Bericht: Tabellen in eigenem Rollrahmen (`role="region"`, per Tastatur
  erreichbar); Druck auf einer A4-Seite für leeres Formular und Beispielwerte,
  auch in Google Chrome (Browsertest mit `page.pdf()` und Seitenzahl).
- Nach der Wahl eines Blatts liegt der Fokus auf dem Blatt.
- Die bloße Wahl eines anderen Blatts gilt nicht als Änderung, solange der
  Arbeitsstand nicht aus einer Datei stammt.
- Der Excel-Export zählt als Sicherung: Er trägt den vollständigen
  Arbeitsstand und lässt sich wieder öffnen; der Stand ist danach „gespeichert“.

## 0.1.1 – 2026-10-13

Auflagen der unabhängigen Gesamtabnahme (noch nicht veröffentlicht).

- Ungesicherte Änderungen für den Routenwächter der Anwendung: Ereignis
  `dirty`, Methode `isDirty()` und der reaktive Wert `dirty` (über `ref`).
- Bericht mit Vorlage, Rechtsstand, Fassung des Rechenkerns und Prüfsumme der
  Eingaben, am Bildschirm und im Druck; der Druck verwendet die benannte Seite
  `fa-st-report`.
- Hinweise in Warnfarbe aus dem Verfahren stehen auch in Blatt 18 und im
  Bericht; eine bestandene Würdigung ist dann nicht uneingeschränkt grün.
- Importvorschau: Hinweise zur Mappe, echte Unterschiede getrennt von
  begründet offenen Zellen, „leer“ für Zellen ohne Wert in der Mappe.
- „Letzte Schicht entfernen“ fragt nach, wenn die Schicht Eingaben trägt.
- Zwischenstand in drei Stufen (`draft`: `off`, `session`, `device`), Slot und
  Ereignis `draft`.
- Fußzeile nennt die Prüfgrundlage (LibreOffice 24.2; Gegenprobe mit Microsoft
  Excel steht aus).

## 0.1.0 – 2026-10-13

Erste Fassung (noch nicht veröffentlicht).

- `SamplingCalculator`: Verfahrensauswahl (Familienliste und Variantentabelle,
  per Tastatur bedienbar, Wegweiser mit dem Wortlaut der Vorlage),
  Arbeitsschritte Grundgesamtheit, Verfahren, Unterstichproben,
  Gesamtfehlerquote und Bericht, Rechenblatt aus der Methodendefinition,
  mitlaufende Ergebnisspalte mit Prüfhinweisen als Text und Farbe, Menü
  „Arbeitsstand“ (Öffnen, Speichern, Neu, Beispielwerte), Excel-Export, Status
  geändert/gespeichert, Schutz beim Verlassen der Seite, Ziehen und Ablegen.
- Alle Verfahren der Vorlage sind wählbar; die Nachschlagetabelle X1a öffnet
  sich als Datentabelle aus der Auswahl und aus dem Verfahren X1.
- Schichttabelle mit eigenem Rollbereich (bis 20 Schichten, Schichtspalten je
  Blatt), Liste der Unterstichproben mit Einfügen aus der Zwischenablage und
  Übernahme der Summen je Schicht und Zeitraum, Vorschau vor der Übernahme
  einer ausgefüllten Vorlage.
- Bericht (Blatt 20) als A4-Seite mit „Drucken / als PDF sichern“; im Druck
  nur die Berichtsseite, einschließlich der Hinweise „Keine Angabe, daher mit
  0 berechnet“ und der Einordnung der Webfassung.
- Verknüpfungen aus Blatt 02 als vorbelegte, überschreibbare Werte;
  überschriebene Werte sind markiert.
- Fehlende Angaben werden benannt; mit 0 berechnete Werte sind als Hinweis der
  Webfassung gekennzeichnet; das leere Formular zeigt „noch keine Angaben“.
  Dateiaktionen melden Fehler sichtbar.
- Einbindung: Props `locale` (de, en), `draft` (`off`, `session`, `device`;
  Standard `off`) mit Slot und Ereignis `draft`, `filePrefix`, `dataMark` und
  Slot `mark`; Methode `loadSample(blatt?)`; Hinweis des Fachrahmens und Stand
  der Vorlage in der Fußzeile.
- Bausteine und Composables einzeln exportiert.
